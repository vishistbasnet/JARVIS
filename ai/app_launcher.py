"""
Application launcher tool for JARVIS.

Provides safe launching of known Windows applications.
"""

from __future__ import annotations

import os
from pathlib import PureWindowsPath
from typing import Any, ClassVar

from ai.tools import Tool
from config import settings


class AppLauncherTool(Tool):
    """Launch approved Windows applications."""

    name = "app_launcher"

    description = (
        "Open a Windows application installed on the computer. "
        "Use this when the user asks to open, launch, or start an application."
    )

    # Common Windows applications.
    # These are aliases mapped to their executable paths/commands.
    APPLICATIONS: ClassVar[dict[str, str]] = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "file explorer": "explorer.exe",
        "explorer": "explorer.exe",
        "command prompt": "cmd.exe",
        "cmd": "cmd.exe",
        "powershell": "powershell.exe",
        "paint": "mspaint.exe",
        "task manager": "taskmgr.exe",
        "settings": "ms-settings:",
        "chrome": "chrome.exe",
        "google chrome": "chrome.exe",
        "edge": "msedge.exe",
        "microsoft edge": "msedge.exe",
        "firefox": "firefox.exe",
        "spotify": "spotify:",
        "word": "winword.exe",
        "excel": "excel.exe",
        "powerpoint": "powerpnt.exe",
    }

    # Apps JARVIS may CLOSE, with the process to close. Shells, File
    # Explorer and system processes are deliberately absent: closing
    # them would kill the terminal JARVIS runs in or the taskbar.
    PROCESSES: ClassVar[dict[str, str]] = {
        "notepad": "notepad.exe",
        "calculator": "CalculatorApp.exe",
        "calc": "CalculatorApp.exe",
        "paint": "mspaint.exe",
        "task manager": "Taskmgr.exe",
        "chrome": "chrome.exe",
        "google chrome": "chrome.exe",
        "edge": "msedge.exe",
        "microsoft edge": "msedge.exe",
        "firefox": "firefox.exe",
        "spotify": "Spotify.exe",
        "word": "WINWORD.EXE",
        "excel": "EXCEL.EXE",
        "powerpoint": "POWERPNT.EXE",
    }

    # Never closable, even if added through CUSTOM_APPS.
    NEVER_CLOSE: ClassVar[frozenset[str]] = frozenset(
        {
            "explorer.exe", "cmd.exe", "powershell.exe", "pwsh.exe",
            "python.exe", "pythonw.exe", "py.exe", "windowsterminal.exe",
            "wt.exe", "conhost.exe", "svchost.exe", "csrss.exe",
            "winlogon.exe", "lsass.exe", "services.exe", "wininit.exe",
            "dwm.exe", "msmpeng.exe",
        }
    )

    @staticmethod
    def _custom_apps() -> dict[str, str]:
        return {
            str(name).strip().lower(): str(path).strip()
            for name, path in (settings.custom_apps or {}).items()
            if str(name).strip() and str(path).strip()
        }

    @classmethod
    def targets(cls) -> dict[str, str]:
        """Everything JARVIS can open: built-in apps plus CUSTOM_APPS."""

        return {**cls.APPLICATIONS, **cls._custom_apps()}

    @classmethod
    def closable_processes(cls) -> dict[str, str]:
        """Everything JARVIS can close: alias -> process image name."""

        processes = dict(cls.PROCESSES)

        for name, path in cls._custom_apps().items():
            image = PureWindowsPath(path).name

            if (
                image.lower().endswith(".exe")
                and image.lower() not in cls.NEVER_CLOSE
            ):
                processes[name] = image

        return processes

    def execute(
        self,
        application: str,
        **kwargs: Any,
    ) -> dict[str, str]:
        """
        Launch an approved Windows application.

        Args:
            application: Application name or supported alias.

        Returns:
            A structured result describing the action.
        """

        application = application.strip().lower()

        if not application:
            raise ValueError("Application name cannot be empty.")

        executable = self.targets().get(application)

        if executable is None:
            raise ValueError(
                f"Application is not supported: {application}"
            )

        os.startfile(executable)

        return {
            "status": "success",
            "application": application,
            "message": f"Opening {application}.",
        }