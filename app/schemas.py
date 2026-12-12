from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class ToolArgs(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        strict=True,
    )

class ProductAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal[
        "smartphone",
        "laptop",
        "headphones",
        "clothing",
        "other",
    ]

    brand: str | None
    model: str | None
    storage_gb: int | None
    color: str | None
    condition: Literal["new", "used"] | None
    price_rub: int | None


class OrderAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    customer_id: str
    status: Literal["processing", "shipped", "ready_for_pickup", "delivered", "cancelled"]
    created_at: date
    items: list[dict[str, str | int]] = Field(min_length=1)


class HealthResponse(BaseModel):
    status: str


class Ticket(BaseModel):
    ticket_id: str
    status: Literal[
        "waiting_for_operator",
        "in_progress",
        "resolved",
    ]
    session_id: str
    customer_id: str
    description: str


class SearchProductsArgs(ToolArgs):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1)
    max_price: int | None = Field(default=None, gt=0)
    limit: int = Field(default=5, ge=1, le=20)


class GetProductDetailsArgs(ToolArgs):
    product_id: str = Field(min_length=1)


class GetOrderStatusArgs(ToolArgs):
    model_config = ConfigDict(extra="forbid")
    order_id: str = Field(min_length=1)

class SearchKnowledgeBaseArgs(ToolArgs):
    query: str = Field(min_length=1)
    limit: int = Field(default=5, le=20, ge=1)


class TransferToOperatorArgs(ToolArgs):
    reason: str = Field(min_length=1)

class UserContext(ToolArgs):
    customer_id: str
    session_id: str

class AgentState(BaseModel):
    session_id: str
    customer_id: str
    previous_response_id: str | None = None
    status: Literal[
        "active",
        "handed_off",
    ] = "active"

class ChatRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    session_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=5000)


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    status: Literal["active", "handed_off"]

class DocumentChunk(BaseModel):
    document_id: str
    chunk_index: int
    content: str
    metadata: dict