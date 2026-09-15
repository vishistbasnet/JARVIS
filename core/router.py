"""
Tool routing for JARVIS.

The router provides a consistent result contract for all tools,
while allowing individual tools to return their natural Python values.
"""

from __future__ import annotations

from typing import Any

from ai.tool_registry import ToolRegistry
from utils.logger import get_logger


logger = get_logger(__name__)


class ToolRouter:
    """Route tool calls through the registered tool collection."""

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

    def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute a registered tool and normalize its result.

        Every tool result returned to the assistant follows a common
       dictionary-based contract.
        Tool execution failures are converted into structured error

        results so that one bad tool request does not terminate JARVIS.
        """

        if not tool_name.strip():
            raise ValueError("Tool name cannot be empty.")

        arguments = arguments or {}

        logger.info("Routing tool request: %s", tool_name)

        tool = self.registry.get(tool_name)

        try:
            result = tool.execute(**arguments)

        except Exception as exc:
            logger.exception(
                "Tool '%s' execution failed.",
                tool_name,
            )

            return {
                "status": "error",
                "message": str(exc),
                "tool": tool_name,
            }

        normalized_result = self._normalize_result(result)

        logger.info(
            "Tool '%s' executed successfully.",
            tool_name,
        )

        return normalized_result


    @staticmethod
    def _normalize_result(result: Any) -> dict[str, Any]:
        """
        Convert any tool return value into the common result contract.
        """

        if isinstance(result, dict):
            return result

        return {
            "status": "success",
            "data": result,
        }
