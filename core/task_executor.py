"""
Executor for JARVIS multi-step tasks.
"""

from __future__ import annotations

from collections.abc import Callable

from core.safety import SafetyManager
from core.task import Task, TaskStatus
from core.task_errors import TaskExecutionError

# A tool can return normally and still not have done its job.
_UNSUCCESSFUL_STATUSES = {"error", "confirmation_required"}


class TaskExecutor:
    """Execute task steps sequentially with safety checks."""

    def __init__(
        self,
        tool_router,
        confirmation_manager=None,
        confirmation_callback: Callable[[str], bool] | None = None,
    ):
        self.tool_router = tool_router
        self.confirmation_manager = confirmation_manager
        self.confirmation_callback = confirmation_callback

    def execute(self, task: Task) -> Task:
        task.status = TaskStatus.RUNNING

        for step in task.steps:
            step.status = TaskStatus.RUNNING

            try:
                arguments = dict(step.arguments)

                # A plan is written by an LLM. It must never be able to
                # pre-authorise itself, so any "confirm" it supplies is
                # discarded. Only a real user confirmation sets it below.
                arguments.pop("confirm", None)

                sensitive_action = SafetyManager.sensitive_action_for(
                    step.action,
                    arguments,
                )

                if sensitive_action is not None:
                    if self.confirmation_callback is None:
                        raise TaskExecutionError(
                            f"Confirmation required for action: "
                            f"{sensitive_action}"
                        )

                    confirmed = self.confirmation_callback(sensitive_action)

                    if not confirmed:
                        raise TaskExecutionError(
                            f"Action cancelled: {sensitive_action}"
                        )

                    arguments["confirm"] = True

                result = self.tool_router.execute(
                    step.action,
                    arguments,
                )

                self._raise_if_unsuccessful(step, result)

                step.result = str(result)
                step.status = TaskStatus.COMPLETED

            except TaskExecutionError as exc:
                step.status = TaskStatus.FAILED
                step.error = step.error or str(exc)
                task.status = TaskStatus.FAILED
                raise

            except Exception as exc:
                step.error = str(exc)
                step.status = TaskStatus.FAILED
                task.status = TaskStatus.FAILED

                raise TaskExecutionError(
                    f"Task step '{step.action}' failed: {exc}"
                ) from exc

        task.status = TaskStatus.COMPLETED
        return task

    @staticmethod
    def _requires_confirmation(action: str) -> bool:
        return SafetyManager.requires_confirmation(action)

    @staticmethod
    def _raise_if_unsuccessful(step, result) -> None:
        """Treat error / blocked tool results as failed steps."""

        if isinstance(result, dict) and result.get("status") in _UNSUCCESSFUL_STATUSES:
            message = result.get("message") or result.get("status")
            raise TaskExecutionError(
                f"Task step '{step.action}' did not complete: {message}"
            )