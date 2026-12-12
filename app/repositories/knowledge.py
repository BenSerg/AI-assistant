import asyncpg
from pgvector import Vector
import json

async def search_chunks(
        conn: asyncpg.Connection,
        embedding: list[float],
        top_k: int = 5,
) -> list[dict]:
    query = """
        SELECT
            id,
            document_id,
            chunk_index,
            content,
            metadata,
            embedding <=> $1 AS distance
        FROM knowledge_chunks
        WHERE metadata->>'access_level' = 'public'
          AND metadata->>'is_active' = 'true'
        ORDER BY distance ASC
        LIMIT $2;        
    """
    rows = await conn.fetch(
        query,
        Vector(embedding),
        top_k,
    )

    results = []

    for row in rows:
        result = dict(row)
        result["id"] = str(result["id"])

        if isinstance(result["metadata"], str):
            result["metadata"] = json.loads(result["metadata"])

        results.append(result)

    return results
