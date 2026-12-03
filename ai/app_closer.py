"""
Close applications that JARVIS knows how to open.

Only apps in the launcher's catalog can be closed (never shells,
File Explorer or system processes). Closing is graceful, like
clicking the X, so apps can still ask you to save your work.
"""

from __future__ import annotations

import os
import subprocess
from typing import Any

from ai.app_launcher import AppLauncherTool
from ai.tools import Tool

# UWP apps ignore a polite close request and hold no user documents.
_FORCE_OK = {"calculatorapp.exe"}


class AppCloserTool(Tool):
    """Close an approved Windows application."""

    name = "app_closer"

    description = (
        "Close a Windows application that JARVIS can open. "
        "Use this when the user asks to close, quit, or exit an application."
    )

    def execute(self, application: str, **kwargs: Any) -> dict[str, str]:
        application = application.strip().lower()

        if not application:
            raise ValueError("Application name cannot be empty.")

        process = AppLauncherTool.closable_processes().get(application)

        if process is None:
            raise ValueError(
                f"I can't close that application: {application}"
            )

        exe = os.path.join(
            os.environ.get("SystemRoot", r"C:\Windows"),
            "System32",
            "taskkill.exe",
        )

        command = [exe, "/IM", process]

        if process.lower() in _FORCE_OK:
            command.append("/F")

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )

        if completed.returncode == 0:
            return {
                "status": "success",
                "application": application,
                "message": f"Closing {application}.",
            }

        detail = (completed.stderr or completed.stdout or "").strip()

        # taskkill exits with 128 when no such process is running.
        if completed.returncode == 128 or "not found" in detail.lower():
            return {
                "status": "success",
                "application": application,
                "message": f"{application.title()} isn't running.",
            }

        raise RuntimeError(
            f"Windows could not close {application}: "
            f"{detail or f'exit code {completed.returncode}'}"
        )