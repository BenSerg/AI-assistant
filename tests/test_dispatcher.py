"""Test the marketplace dispatcher with local fixtures and mocked services."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.schemas import UserContext
from app.tools.dispatcher import dispatch
from app.tools.registry import TOOL_REGISTRY

pytestmark = pytest.mark.asyncio


@pytest.fixture
def context():
    return UserContext(customer_id="C001", session_id="S001")


@pytest.fixture(autouse=True)
def isolate_tickets(monkeypatch):
    """Keep the shared in-memory store isolated between tests."""
    monkeypatch.setattr("app.tools.marketplace.tickets", {})


@pytest.fixture
def knowledge_resources(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding-model")
    embeddings = SimpleNamespace(
        create=AsyncMock(
            return_value=SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[0.1, 0.2])]),
        ),
    )
    pool = MagicMock()
    pool.acquire.return_value.__aenter__.return_value = SimpleNamespace(
        fetch=AsyncMock(return_value=[]),
    )
    return {"client": SimpleNamespace(embeddings=embeddings), "pool": pool}


async def test_search_products(context):
    result = await dispatch("search_products", {"query": " НАУШНИКИ "}, context)
    assert result["status"] == "success"
    assert [p["id"] for p in result["data"]] == ["P001"]
    assert all(p["stock"] > 0 for p in result["data"])


async def test_search_by_price(context):
    result = await dispatch(
        "search_products", {"query": "электроника", "max_price": 2290}, context
    )
    assert result["status"] == "success"
    assert {p["id"] for p in result["data"]} == {"P004", "P005"}
    assert all(p["price_rub"] <= 2290 for p in result["data"])


@pytest.mark.parametrize("args", [{"query": "наушники"}, {"query": "наушники", "max_price": None}])
async def test_search_without_price(context, args):
    result = await dispatch("search_products", args, context)
    assert result["status"] == "success"
    assert [p["id"] for p in result["data"]] == ["P001"]


async def test_search_by_description(context):
    result = await dispatch("search_products", {"query": "BLUETOOTH"}, context)
    assert result["status"] == "success"
    assert [p["id"] for p in result["data"]] == ["P001"]


async def test_search_limit(context):
    result = await dispatch("search_products", {"query": "электроника", "limit": 2}, context)
    assert result["status"] == "success"
    assert len(result["data"]) == 2
    assert all(p["stock"] > 0 for p in result["data"])


async def test_empty_search_result(context):
    result = await dispatch("search_products", {"query": "несуществующий товар"}, context)
    assert result == {"status": "success", "data": []}


async def test_get_product_details(context):
    result = await dispatch("get_product_details", {"product_id": "P001"}, context)
    assert result["status"] == "success"
    assert result["data"]["id"] == "P001"
    assert result["data"]["price_rub"] == 3490


async def test_product_not_found(context):
    result = await dispatch("get_product_details", {"product_id": "P999"}, context)
    assert result["status"] == "error"
    assert result["error_code"] == "not_found"


async def test_get_own_order(context):
    result = await dispatch("get_order_status", {"order_id": "O001"}, context)
    assert result == {"status": "success", "data": "delivered"}


async def test_get_foreign_order(context):
    result = await dispatch("get_order_status", {"order_id": "O002"}, context)
    missing = await dispatch("get_order_status", {"order_id": "O999"}, context)
    assert result == missing
    assert result["status"] == "error"
    assert result["error_code"] == "not_found"


async def test_search_knowledge_base(context, knowledge_resources):
    doc_id = UUID("00000000-0000-0000-0000-000000000001")
    metadata = {"access_level": "public", "is_active": True}
    row = {
        "id": doc_id,
        "document_id": "returns",
        "chunk_index": 0,
        "content": "Срок возврата составляет 14 календарных дней.",
        "metadata": json.dumps(metadata),
        "distance": 0.2,
    }
    pool = knowledge_resources["pool"]
    fetch = pool.acquire.return_value.__aenter__.return_value.fetch
    fetch.return_value = [row]

    result = await dispatch(
        "search_knowledge_base",
        {"query": "срок возврата", "limit": 3},
        context,
        knowledge_resources,
    )

    assert result["status"] == "success"
    assert result["data"] == [{**row, "id": str(doc_id), "metadata": metadata}]
    knowledge_resources["client"].embeddings.create.assert_awaited_once_with(
        model="test-embedding-model",
        input=["срок возврата"],
        encoding_format="float",
    )
    pool.acquire.assert_called_once_with()
    fetch.assert_awaited_once()
    _, vector, limit = fetch.await_args.args
    assert vector.to_list() == pytest.approx([0.1, 0.2])
    assert limit == 3


async def test_knowledge_base_without_rows(context, knowledge_resources):
    result = await dispatch(
        "search_knowledge_base", {"query": "срок возврата"}, context, knowledge_resources,
    )
    assert result == {"status": "success", "data": []}


async def test_operator_idempotency(context):
    args = {"reason": "Задержка доставки"}
    first = await dispatch("transfer_to_operator", args, context)
    second = await dispatch("transfer_to_operator", args, context)
    assert first["status"] == second["status"] == "success"
    ticket = first["data"]
    assert ticket["ticket_id"] == second["data"]["ticket_id"]
    assert ticket["status"] == "waiting_for_operator"
    assert ticket["customer_id"] == context.customer_id
    assert ticket["session_id"] == context.session_id
    assert ticket["description"] == args["reason"]
    assert json.loads(json.dumps(first, ensure_ascii=False)) == first


async def test_operator_isolation(context):
    args = {"reason": "Нужна помощь"}
    first = await dispatch("transfer_to_operator", args, context)
    other = UserContext(customer_id="C002", session_id=context.session_id)
    second = await dispatch("transfer_to_operator", args, other)
    assert first["status"] == second["status"] == "success"
    assert first["data"]["ticket_id"] != second["data"]["ticket_id"]
    assert second["data"]["customer_id"] == "C002"


async def test_unknown_tool(context):
    result = await dispatch("unknown_function", {}, context)
    assert result == {"status": "error", "error_code": "unknown_tool"}


@pytest.mark.parametrize("args", [
    {},
    {"query": 123},
    {"query": "   "},
    {"query": "наушники", "max_price": -1},
    {"query": "наушники", "limit": 0},
    {"query": "наушники", "limit": 21},
    {"query": "наушники", "limit": "5"},
    {"query": "наушники", "unexpected": True},
])
async def test_invalid_arguments(context, args):
    result = await dispatch("search_products", args, context)
    assert result == {"status": "error", "error_code": "invalid_arguments"}


async def test_customer_id_override(context):
    result = await dispatch(
        "get_order_status", {"order_id": "O002", "customer_id": "C002"}, context
    )
    assert result == {"status": "error", "error_code": "invalid_arguments"}


async def test_session_id_override(context):
    result = await dispatch(
        "transfer_to_operator", {"reason": "Помощь", "session_id": "OTHER"}, context
    )
    assert result == {"status": "error", "error_code": "invalid_arguments"}


async def test_execution_error(context, monkeypatch):
    handler = AsyncMock(side_effect=RuntimeError("Internal failure"))
    monkeypatch.setitem(TOOL_REGISTRY["search_products"], "handler", handler)
    result = await dispatch("search_products", {"query": "наушники"}, context)
    handler.assert_awaited_once()
    assert result == {"status": "error", "error_code": "execution_error"}
