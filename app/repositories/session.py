import os

from redis.asyncio import Redis

from app.schemas import AgentState, UserContext

def get_session_key(
        customer_id: str,
        session_id: str,
) -> str:
    return f"agent:session:{customer_id}:{session_id}"


async def get_or_create_session(
    redis: Redis,
    context: UserContext,
) -> AgentState:

    key = get_session_key(context.customer_id, context.session_id)

    result = await redis.get(key)

    if result is not None:
        return AgentState.model_validate_json(result)

    state = AgentState(
        session_id=context.session_id,
        customer_id=context.customer_id,
    )

    await save_session(redis, state)

    return state


async def save_session(redis: Redis, state: AgentState) -> None:
    key = get_session_key(state.customer_id, state.session_id)
    await redis.set(
        key,
        state.model_dump_json(),
        ex=int(os.environ["SESSION_TTL"]),
    )
