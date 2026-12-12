import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.schemas import ProductAttributes

load_dotenv()


async def extract_attributes(
    description: str,
    client: AsyncOpenAI,
    prompt: str
) -> ProductAttributes:

    response = await client.responses.parse(
        model=os.environ["OPENAI_MODEL"],
        input=[
            {
                "role": "developer",
                "content": prompt,
            },
            {
                "role": "user",
                "content": description,
            },
        ],
        text_format=ProductAttributes,
        max_output_tokens=1000,
        store=False,
    )

    if response.status != "completed":
        raise RuntimeError("Незавершённый ответ модели")

    if response.output_parsed is None:
        raise RuntimeError(
            "Модель не вернула структурированный результат"
        )

    result = response.output_parsed

    if result.price_rub is not None:
        if result.price_rub <= 0:
            raise ValueError("Некорректная цена")

    if result.storage_gb is not None:
        if result.storage_gb <= 0:
            raise ValueError("Некорректный объём памяти")

    return result