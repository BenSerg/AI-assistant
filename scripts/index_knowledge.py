import asyncio
import json
import os
from pathlib import Path

import asyncpg
from dotenv import load_dotenv
from openai import AsyncOpenAI
from pgvector.asyncpg import register_vector

from app.rag.chunking import split_text
from app.rag.embeddings import get_embeddings
from app.rag.ingestion import save_chunks
from app.schemas import DocumentChunk

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = ROOT / "app" / "data" / "documents"


def load_chunks() -> list[DocumentChunk]:
    manifest = json.loads((DOCUMENTS / "manifest.json").read_text(encoding="utf-8"))
    chunks: list[DocumentChunk] = []
    for entry in manifest:
        if entry["access_level"] != "public" or not entry["is_active"]:
            continue

        text = (DOCUMENTS / entry["source"]).read_text(encoding="utf-8")
        for index, content in enumerate(split_text(text)):
            chunks.append(
                DocumentChunk(
                    document_id=entry["document_id"],
                    chunk_index=index,
                    content=content,
                    metadata=entry,
                )
            )
    return chunks


async def main() -> None:
    load_dotenv(ROOT / ".env")
    chunks = load_chunks()
    async with AsyncOpenAI(timeout=30.0) as client:
        embeddings = await get_embeddings(client, [chunk.content for chunk in chunks])

    async with asyncpg.create_pool(
        dsn=os.environ["DATABASE_URL"],
        min_size=1,
        max_size=1,
        init=register_vector,
    ) as pool:
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute("LOCK TABLE knowledge_chunks IN SHARE ROW EXCLUSIVE MODE")
            await conn.execute("DELETE FROM knowledge_chunks")
            await save_chunks(conn, chunks, embeddings)

    print(f"Проиндексировано фрагментов: {len(chunks)}")


if __name__ == "__main__":
    asyncio.run(main())
