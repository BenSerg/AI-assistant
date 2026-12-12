import os

from openai import AsyncOpenAI


async def get_embeddings(
    client: AsyncOpenAI,
    texts: list[str],
) -> list[list[float]]:

    if not texts:
        return []

    response = await client.embeddings.create(
        model=os.environ["EMBEDDING_MODEL"],
        input=texts,
        encoding_format="float",
    )

    return [
        item.embedding
        for item in sorted(
            response.data,
            key=lambda item: item.index,
        )
    ]