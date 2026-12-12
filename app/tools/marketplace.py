import json
from pathlib import Path
from uuid import uuid4

import asyncpg
from openai import AsyncOpenAI

from app.rag.retrieval import retrieve
from app.schemas import Ticket

fixtures_path = Path(__file__).resolve().parents[1] / "data" / "marketplace_fixtures.json"
with fixtures_path.open(encoding='utf-8') as file:
    market_document = json.load(file)
    products = market_document["products"]
    orders = market_document['orders']
    rules = market_document['marketplace_rules']

tickets: dict[tuple[str, str], Ticket] = {}


async def search_products(query: str, max_price: int | None = None, limit: int = 5) -> list[dict]:
    result = []
    query = query.strip()
    if not query:
        return result
    for product in products:
        if (query.lower() in product['name'].lower() or query.lower() in product['category'].lower() or query.lower() in
            product['description'].lower()) and product['stock'] > 0:
            if not limit:
                return result
            if max_price is None or product["price_rub"] <= max_price:
                result.append(product)
                limit -= 1
    return result


async def get_product_details(product_id: str) -> dict | None:
    for product in products:
        if product['id'] == product_id:
            return product
    return None


async def get_order_status(order_id: str, customer_id: str) -> str | None:
    for order in orders:
        if order['id'] == order_id and customer_id == order['customer_id']:
            return order["status"]
    return None


async def search_knowledge_base(
    query: str,
    client: AsyncOpenAI,
    pool: asyncpg.Pool,
    limit: int = 5,
) -> list[dict]:

    return await retrieve(
        client=client,
        pool=pool,
        query=query,
        top_k=limit,
    )


async def transfer_to_operator(
    reason: str,
    session_id: str,
    customer_id: str,
) -> Ticket:
    key = (customer_id, session_id)

    if key not in tickets or tickets[key].status == "resolved":
        tickets[key] = Ticket(
            status="waiting_for_operator",
            ticket_id=str(uuid4()),
            description=reason,
            session_id=session_id,
            customer_id=customer_id,
        )
    return tickets[key]
