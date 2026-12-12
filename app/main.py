import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from openai import AsyncOpenAI, APIError
from pydantic import BaseModel, Field

from app.extraction import extract_attributes
from app.prompts import FEW_SHOT_PROMPT
from app.repositories.session import get_or_create_session
from app.schemas import ProductAttributes, HealthResponse, ChatResponse, ChatRequest, UserContext
from app.services.agent import run_agent
import asyncpg
from pgvector.asyncpg import register_vector
from redis.asyncio import Redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = Redis.from_url(
        os.environ["REDIS_URL"],
        decode_responses=True,
    )

    try:
        await app.state.redis.ping()

        async with asyncpg.create_pool(
            dsn=os.environ["DATABASE_URL"],
            min_size=1,
            max_size=5,
            init=register_vector,
        ) as pool:

            app.state.db_pool = pool

            async with AsyncOpenAI(
                timeout=30.0,
                max_retries=2,
            ) as client:
                app.state.llm_client = client
                yield

    finally:
        await app.state.redis.aclose()

app = FastAPI(
    title="Marketplace AI Assistant",
    lifespan=lifespan,
)


class ExtractionRequest(BaseModel):
    description: str = Field(
        min_length=1,
        max_length=5000,
    )


@app.post(
    "/extract",
    response_model=ProductAttributes,
)
async def extract(
        payload: ExtractionRequest,
        request: Request,
):
    try:
        return await extract_attributes(
            payload.description,
            request.app.state.llm_client,
            prompt=FEW_SHOT_PROMPT
        )
    except (APIError, RuntimeError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Ошибка получения ответа модели",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Некорректные данные товара",
        ) from exc


@app.get(
    path="/health",
    response_model=HealthResponse
)
async def health():
    return HealthResponse(status="OK")


@app.post(
    path="/chat",
    response_model=ChatResponse,
)
async def chat(request: ChatRequest):
    context = UserContext(
        customer_id="C001",
        session_id=request.session_id,
    )
    try:
        async with asyncio.timeout(45):
            answer = await run_agent(
                client=app.state.llm_client,
                message=request.message,
                context=context,
                redis=app.state.redis,
                pool=app.state.db_pool,
            )
    except TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Agent timeout",
        )
    except APIError as exc:
        raise HTTPException(
            status_code=502,
            detail="Ошибка получения ответа модели",
        ) from exc

    state = await get_or_create_session(app.state.redis, context)

    return ChatResponse(
        session_id=request.session_id,
        answer=answer,
        status=state.status,
    )
