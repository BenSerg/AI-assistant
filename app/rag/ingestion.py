import json
from uuid import uuid5, NAMESPACE_URL

import asyncpg
from pgvector import Vector

from app.schemas import DocumentChunk


async def save_chunks(
    conn: asyncpg.Connection,
    chunks: list[DocumentChunk],
    embeddings: list[list[float]],
) -> None:

    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings count mismatch")

    query = """
        INSERT INTO knowledge_chunks (
            id,
            document_id,
            chunk_index,
            content,
            embedding,
            metadata
        )
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (document_id, chunk_index)
        DO UPDATE SET
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding,
            metadata = EXCLUDED.metadata
    """

    rows = [
        (
            uuid5(
                NAMESPACE_URL,
                f"{chunk.document_id}:{chunk.chunk_index}",
            ),
            chunk.document_id,
            chunk.chunk_index,
            chunk.content,
            Vector(embedding),
            json.dumps(chunk.metadata, ensure_ascii=False),
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]

    await conn.executemany(query, rows)