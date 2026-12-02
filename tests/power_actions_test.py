import subprocess
from unittest.mock import Mock, patch

import pytest

from ai.system_control import SystemControlTool


def test_sleep_calls_suspend_directly_without_rundll32():
    fake_ctypes = Mock()
    suspend = fake_ctypes.windll.powrprof.SetSuspendState
    suspend.return_value = 1

    with patch("ai.system_control.ctypes", fake_ctypes), patch(
        "ai.system_control.subprocess.run"
    ) as run:
        result = SystemControlTool().execute("sleep")

    assert result["status"] == "success"
    suspend.assert_called_once_with(0, 1, 0)  # sleep, never hibernate
    run.assert_not_called()


def make_refusing_ctypes():
    fake = Mock()
    fake.windll.powrprof.SetSuspendState.return_value = 0
    fake.windll.user32.LockWorkStation.return_value = 1
    return fake


def test_refused_sleep_with_hibernation_on_never_runs_rundll32():
    fake = make_refusing_ctypes()

    with patch("ai.system_control.ctypes", fake), patch.object(
        SystemControlTool, "_hibernation_enabled", return_value=True
    ), patch("ai.system_control.subprocess.run") as run:
        result = SystemControlTool().execute("sleep")

    run.assert_not_called()  # rundll32 would hibernate (power off)
    fake.windll.user32.LockWorkStation.assert_called_once()
    assert "locked" in result["message"]


def test_refused_sleep_uses_rundll32_when_hibernation_is_off():
    fake = make_refusing_ctypes()

    with patch("ai.system_control.ctypes", fake), patch.object(
        SystemControlTool, "_hibernation_enabled", return_value=False
    ), patch("ai.system_control.subprocess.run") as run, patch(
        "ai.system_control.time.monotonic", side_effect=[0.0, 25.0]
    ):
        result = SystemControlTool().execute("sleep")

    run.assert_called_once()
    fake.windll.user32.LockWorkStation.assert_not_called()
    assert result["message"] == "Computer entering sleep mode."


def test_rundll32_that_returns_instantly_falls_back_to_lock():
    fake = make_refusing_ctypes()

    with patch("ai.system_control.ctypes", fake), patch.object(
        SystemControlTool, "_hibernation_enabled", return_value=False
    ), patch("ai.system_control.subprocess.run"), patch(
        "ai.system_control.time.monotonic", side_effect=[0.0, 0.1]
    ):
        result = SystemControlTool().execute("sleep")

    fake.windll.user32.LockWorkStation.assert_called_once()
    assert "locked" in result["message"]


@pytest.mark.parametrize(
    "action, flag", [("shutdown", "/s"), ("restart", "/r")]
)
def test_confirmed_power_actions_run_windows_command(action, flag):
    with patch("ai.system_control.subprocess.run") as run:
        result = SystemControlTool().execute(action, confirm=True)

    command = run.call_args.args[0]
    assert result["status"] == "success"
    assert command[0].lower().endswith("shutdown.exe")
    assert command[1:] == [flag, "/t", "0"]


def test_unconfirmed_power_actions_never_run_anything():
    with patch("ai.system_control.subprocess.run") as run:
        for action in ("shutdown", "restart"):
            result = SystemControlTool().execute(action)
            assert result["status"] == "confirmation_required"

    run.assert_not_called()


def test_windows_refusal_includes_the_reason():
    error = subprocess.CalledProcessError(
        5, "shutdown", stderr="Access is denied.(5)"
    )

    with patch("ai.system_control.subprocess.run", side_effect=error):
        with pytest.raises(RuntimeError, match="Access is denied"):
            SystemControlTool().execute("shutdown", confirm=True)