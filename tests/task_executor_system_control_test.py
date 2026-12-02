from unittest.mock import Mock, patch

import pytest

from ai.system_control import SystemControlTool
from ai.tool_registry import ToolRegistry
from core.router import ToolRouter
from core.task import Task, TaskStep
from core.task_errors import TaskExecutionError
from core.task_executor import TaskExecutor


def build(callback):
    registry = ToolRegistry()
    registry.register(SystemControlTool())
    return TaskExecutor(ToolRouter(registry), confirmation_callback=callback)


def plan(arguments):
    return Task(goal="demo", steps=[TaskStep(action="system_control", arguments=arguments)])


@pytest.mark.parametrize("action", ["shutdown", "restart"])
def test_plan_asks_for_confirmation_for_system_control(action):
    callback = Mock(return_value=False)
    with patch.object(SystemControlTool, "_shutdown") as sd, \
         patch.object(SystemControlTool, "_restart") as rs:
        with pytest.raises(TaskExecutionError, match="cancelled"):
            build(callback).execute(plan({"action": action}))
    callback.assert_called_once_with(action)
    sd.assert_not_called()
    rs.assert_not_called()


def test_planner_supplied_confirm_true_is_ignored():
    callback = Mock(return_value=False)  # the user says NO
    with patch.object(SystemControlTool, "_shutdown") as sd:
        with pytest.raises(TaskExecutionError):
            build(callback).execute(plan({"action": "shutdown", "confirm": True}))
    callback.assert_called_once_with("shutdown")
    sd.assert_not_called()


def test_shutdown_runs_once_after_real_confirmation():
    callback = Mock(return_value=True)
    with patch.object(SystemControlTool, "_shutdown") as sd:
        build(callback).execute(plan({"action": "shutdown"}))
    sd.assert_called_once()


def test_error_result_is_a_failed_step_not_success():
    router = Mock()
    router.execute.return_value = {"status": "error", "message": "boom"}
    task = Task(goal="x", steps=[TaskStep(action="web_search")])
    with pytest.raises(TaskExecutionError, match="boom"):
        TaskExecutor(router).execute(task)