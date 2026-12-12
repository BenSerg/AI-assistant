from app.tools.marketplace import search_products, get_product_details, get_order_status, search_knowledge_base, \
    transfer_to_operator
from app.schemas import SearchProductsArgs, GetProductDetailsArgs, GetOrderStatusArgs, SearchKnowledgeBaseArgs, \
    TransferToOperatorArgs

TOOL_REGISTRY = {
    "search_products": {
        "description": "Поиск доступных товаров",
        "schema": SearchProductsArgs,
        "handler": search_products,
        "context_fields": [],
    },
    "get_product_details": {
        "description": "Получение информации по id товара",
        "schema": GetProductDetailsArgs,
        "handler": get_product_details,
        "context_fields": [],
    },
    "get_order_status": {
        "description": "Получение статуса по заказу",
        "schema": GetOrderStatusArgs,
        "handler": get_order_status,
        "context_fields": ["customer_id"],
    },
    "search_knowledge_base": {
        "description": "Семантический поиск по базе знаний",
        "schema": SearchKnowledgeBaseArgs,
        "handler": search_knowledge_base,
        "context_fields": [],
        "resource_fields": ["client", "pool"],
    },
    "transfer_to_operator": {
        "description": "Функция вызова оператора",
        "schema": TransferToOperatorArgs,
        "handler": transfer_to_operator,
        "context_fields": ["customer_id", "session_id"],
    }
}


def get_tools() -> list[dict]:
    result = []

    for name, tool in TOOL_REGISTRY.items():
        result.append({'type': 'function', 'name': name, 'description': tool['description'],
                       'parameters': tool['schema'].model_json_schema(), 'strict': False})
    return result


get_tools()
