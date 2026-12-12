import json
import logging
import os

import asyncpg
from openai import AsyncOpenAI
from redis.asyncio import Redis

from app.prompts import SYSTEM_PROMPT
from app.repositories.session import get_or_create_session, save_session
from app.schemas import UserContext
from app.tools.dispatcher import dispatch
from app.tools.registry import get_tools

MAX_ITERATIONS = 5

logger = logging.getLogger(__name__)

async def run_agent(
    client: AsyncOpenAI,
    message: str,
    context: UserContext,
    redis: Redis,
    pool: asyncpg.Pool,
) -> str:
    state = await get_or_create_session(redis, context)
    if state.status == "handed_off":
        return "Ваш диалог уже передан оператору."

    current_input = message
    previous_response_id = state.previous_response_id

    for iteration in range(MAX_ITERATIONS):

        response = await client.responses.create(
            model=os.environ["OPENAI_MODEL"],
            instructions=SYSTEM_PROMPT,
            input=current_input,
            previous_response_id=previous_response_id,
            tools=get_tools(),
            tool_choice="auto",
        )

        if response.status != "completed":
            return "Не удалось получить полный ответ модели."

        function_calls = [
            item for item in response.output
            if item.type == "function_call"
        ]

        if not function_calls:
            state.previous_response_id = response.id
            await save_session(redis, state)
            return response.output_text

        if iteration == MAX_ITERATIONS - 1:
            break

        tool_outputs = []

        for item in function_calls:

            arguments = json.loads(item.arguments)

            result = await dispatch(
                tool_name=item.name,
                arguments=arguments,
                context=context,
                resources={
                    "client": client,
                    "pool": pool,
                },
            )
            logger.info(
                "Tool executed: %s, status: %s",
                item.name,
                result["status"],
            )
            if (
                    item.name == "transfer_to_operator"
                    and result["status"] == "success"
            ):
                state.status = "handed_off"
                await save_session(redis, state)
                return "Диалог передан оператору."

            tool_outputs.append({
                "type": "function_call_output",
                "call_id": item.call_id,
                "output": json.dumps(
                    result,
                    ensure_ascii=False,
                ),
            })

        current_input = tool_outputs
        previous_response_id = response.id

    return "Превышен лимит итераций агента."
