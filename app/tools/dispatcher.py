from pydantic import ValidationError
from fastapi.encoders import jsonable_encoder
from app.schemas import UserContext
from app.tools.registry import TOOL_REGISTRY

import logging

logger = logging.getLogger(__name__)


async def dispatch(
    tool_name: str,
    arguments: dict,
    context: UserContext,
    resources: dict | None = None,
) -> dict:
    if tool_name not in TOOL_REGISTRY:
        return {"status": "error", "error_code": "unknown_tool"}
    tool = TOOL_REGISTRY[tool_name]
    try:
        validated = tool["schema"].model_validate(arguments)
    except ValidationError:
        return {"status": "error", "error_code": "invalid_arguments"}
    try:
        kwargs = validated.model_dump()
        for field in tool["context_fields"]:
            kwargs[field] = getattr(context, field)

        for field in tool.get("resource_fields", []):
            kwargs[field] = (resources or {})[field]

        result = await tool['handler'](**kwargs)
        if result is None:
            return {
                "status": "error",
                "error_code": "not_found"
            }
        return {
            "status": "success",
            "data": jsonable_encoder(result),
        }

    except Exception:
        logger.exception("Tool failed: %s", tool_name)

        return {
            "status": "error",
            "error_code": "execution_error",
        }
