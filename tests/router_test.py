"""
Tests for the JARVIS tool router.
"""

from __future__ import annotations

import pytest

from ai.tools import Tool
from ai.tool_registry import ToolRegistry

from core.router import ToolRouter


class TestTool(Tool):
    """Simple test tool."""

    name = "test_tool"
    description = "A test tool."

    def execute(
        self,
        message: str,
    ) -> str:
        return f"Executed: {message}"


class CalculatorTestTool(Tool):
    """Simple calculator-like test tool."""

    name = "calculator"
    description = "A test calculator."

    def execute(
        self,
        a: int,
        b: int,
    ) -> int:
        return a + b


@pytest.fixture
def router() -> ToolRouter:
    """Create a router with test tools."""

    registry = ToolRegistry()

    registry.register(TestTool())
    registry.register(CalculatorTestTool())

    return ToolRouter(registry)


def test_basic_tool_routing(router: ToolRouter) -> None:
    """Router should normalize a string result."""

    result = router.execute(
        "test_tool",
        {"message": "Hello JARVIS"},
    )

    assert result == {
        "status": "success",
        "data": "Executed: Hello JARVIS",
    }


def test_router_passes_arguments(router: ToolRouter) -> None:
    """Router should pass arguments and normalize the result."""

    result = router.execute(
        "calculator",
        {
            "a": 10,
            "b": 32,
        },
    )

    assert result == {
        "status": "success",
        "data": 42,
    }


def test_unknown_tool_is_rejected(router: ToolRouter) -> None:
    """Unknown tools should raise an error."""

    with pytest.raises(KeyError, match="Tool not found"):
        router.execute("unknown_tool")


def test_empty_tool_name_is_rejected(router: ToolRouter) -> None:
    """Empty tool names should be rejected."""

    with pytest.raises(ValueError):
        router.execute("")


def test_tool_execution_failure_returns_error_result(
    router: ToolRouter,
) -> None:
    """Tool execution failures should be returned as structured errors."""

    class FailingTool(Tool):
        name = "failing_tool"
        description = "A tool that intentionally fails."

        def execute(self) -> str:
            raise ValueError("Something went wrong.")

    router.registry.register(FailingTool())

    result = router.execute("failing_tool")

    assert result == {
        "status": "error",
        "message": "Something went wrong.",
        "tool": "failing_tool",
    }
