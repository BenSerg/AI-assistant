import asyncio
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.rag.embeddings import get_embeddings

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


async def main():
    async with AsyncOpenAI() as client:
        embeddings = await get_embeddings(
            client,
            [
                "Условия возврата товара",
                "Правила доставки заказа",
            ],
        )

        print("Количество векторов:", len(embeddings))
        print("Размерность:", len(embeddings[0]))
        print("Первые 5 значений:", embeddings[0][:5])


if __name__ == "__main__":
    asyncio.run(main())