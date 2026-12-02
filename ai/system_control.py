"""
System control tool for JARVIS.

Provides controlled Windows system actions.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import time
from typing import Any, ClassVar

from ai.tools import Tool
from core.safety import SafetyManager


class SystemControlTool(Tool):
    """Perform controlled Windows system actions."""

    name = "system_control"

    description = (
        "Control the Windows computer with actions such as locking, "
        "sleeping, shutting down, or restarting the system."
    )

    ACTIONS:ClassVar[set[str]] = {
        "lock",
        "sleep",
        "shutdown",
        "restart",
    }

    def execute(
        self,
        action: str,
        confirm: bool = False,
        **kwargs: Any,
    ) -> dict[str, str]:
        """
        Execute a Windows system control action.

        Dangerous actions require explicit confirmation.
        """

        action = action.strip().lower()

        if not action:
            raise ValueError("System action cannot be empty.")

        if action not in self.ACTIONS:
            raise ValueError(
                f"Unsupported system action: {action}"
            )

        safety_result = SafetyManager.check_action(
            action=action,
            confirm=confirm,
        )

        if safety_result["status"] == "confirmation_required":
            return {
                "status": "confirmation_required",
                "action": action,
                "message": safety_result["message"],
            }

        if action == "lock":
            self._lock()

            return {
                "status": "success",
                "action": "lock",
                "message": "Computer locked successfully.",
            }

        if action == "sleep":
            outcome = self._sleep()

            if outcome == "lock_screen_off":
                message = (
                    "Windows would not enter sleep on this PC, so I locked "
                    "it and turned the screen off."
                )
            else:
                message = "Computer entering sleep mode."

            return {
                "status": "success",
                "action": "sleep",
                "message": message,
            }

        if action == "shutdown":
            self._shutdown()

            return {
                "status": "success",
                "action": "shutdown",
                "message": "System shutdown initiated.",
            }

        if action == "restart":
            self._restart()

            return {
                "status": "success",
                "action": "restart",
                "message": "System restart initiated.",
            }

        raise RuntimeError("Unexpected system action.")

    @staticmethod
    def _lock() -> None:
        """Lock the Windows workstation."""

        result = ctypes.windll.user32.LockWorkStation()

        if result == 0:
            raise RuntimeError(
                "Failed to lock the computer."
            )

    @staticmethod
    def _hibernation_enabled() -> bool:
        """
        Whether Windows hibernation is on.

        Unknown counts as on: the rundll32 fallback below hibernates
        (powers off) when hibernation is enabled, so it must not run.
        """

        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\Power",
            ) as key:
                return bool(winreg.QueryValueEx(key, "HibernateEnabled")[0])
        except Exception:
            return True

    @staticmethod
    def _lock_and_screen_off() -> None:
        """Last resort when Windows refuses to sleep."""

        user32 = ctypes.windll.user32

        if user32.LockWorkStation() == 0:
            raise RuntimeError("Failed to lock the computer.")

        # WM_SYSCOMMAND / SC_MONITORPOWER / 2 = screen off
        user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)

    @classmethod
    def _sleep(cls) -> str:
        """
        Put Windows to sleep. Returns "sleep" or "lock_screen_off".

        1. Call SetSuspendState directly (sleep, never hibernate).
        2. If Windows refuses (common with Modern Standby), try the
           rundll32 form, but ONLY when hibernation is off, because
           otherwise rundll32 hibernates and the PC powers off. A real
           sleep blocks until you wake the PC, so returning within a
           couple of seconds means it did nothing.
        3. Otherwise lock the PC and turn the screen off.
        """

        suspend = ctypes.windll.powrprof.SetSuspendState
        suspend.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
        suspend.restype = ctypes.c_ubyte

        # (hibernate=False, force=True, disable_wake_events=False)
        if suspend(0, 1, 0) != 0:
            return "sleep"

        if not cls._hibernation_enabled():
            started = time.monotonic()

            subprocess.run(
                ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
                check=False,
            )

            if time.monotonic() - started >= 2.0:
                return "sleep"

        cls._lock_and_screen_off()

        return "lock_screen_off"

    @staticmethod
    def _power_command(flag: str, label: str) -> None:
        """Run `shutdown.exe` and report why it failed, if it does."""

        exe = os.path.join(
            os.environ.get("SystemRoot", r"C:\Windows"),
            "System32",
            "shutdown.exe",
        )

        try:
            subprocess.run(
                [exe, flag, "/t", "0"],
                check=True,
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"Could not find the Windows shutdown program at {exe}."
            ) from exc
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or "").strip()
            detail = detail or f"exit code {exc.returncode}"
            raise RuntimeError(f"Windows refused to {label}: {detail}") from exc

    @classmethod
    def _shutdown(cls) -> None:
        """Shut down Windows."""

        cls._power_command("/s", "shut down")

    @classmethod
    def _restart(cls) -> None:
        """Restart Windows."""

        cls._power_command("/r", "restart")