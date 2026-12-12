from openai import AsyncOpenAI
import asyncpg

from app.rag.embeddings import get_embeddings
from app.repositories.knowledge import search_chunks


async def retrieve(
        client: AsyncOpenAI,
        pool: asyncpg.Pool,
        query: str,
        top_k: int = 5,
) -> list[dict]:
    query = query.strip()

    if not query:
        return []

    embeddings = await get_embeddings(client, [query])
    async with pool.acquire() as conn:
        return await search_chunks(conn, embeddings[0], top_k)
