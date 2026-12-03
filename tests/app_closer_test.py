from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ai.app_closer import AppCloserTool
from ai.app_launcher import AppLauncherTool
from core.app_intent import detect_close_app


def done(code=0, out="", err=""):
    return SimpleNamespace(returncode=code, stdout=out, stderr=err)


def test_close_is_graceful_by_default():
    with patch("ai.app_closer.subprocess.run", return_value=done()) as run:
        result = AppCloserTool().execute("Notepad")

    command = run.call_args.args[0]
    assert command[1:] == ["/IM", "notepad.exe"]  # no /F: apps can ask to save
    assert result["message"] == "Closing notepad."


def test_calculator_is_force_closed():
    with patch("ai.app_closer.subprocess.run", return_value=done()) as run:
        AppCloserTool().execute("calculator")

    assert run.call_args.args[0][1:] == ["/IM", "CalculatorApp.exe", "/F"]


def test_app_that_is_not_running_is_reported_not_an_error():
    missing = done(128, err='ERROR: The process "notepad.exe" not found.')

    with patch("ai.app_closer.subprocess.run", return_value=missing):
        result = AppCloserTool().execute("notepad")

    assert result["status"] == "success"
    assert "isn't running" in result["message"]


def test_failure_includes_windows_reason():
    denied = done(1, err="ERROR: Access is denied.")

    with patch("ai.app_closer.subprocess.run", return_value=denied):
        with pytest.raises(RuntimeError, match="Access is denied"):
            AppCloserTool().execute("notepad")


@pytest.mark.parametrize(
    "app", ["powershell", "command prompt", "cmd", "explorer", "file explorer", "python", "unknown app"]
)
def test_shells_explorer_and_unknown_apps_cannot_be_closed(app):
    with patch("ai.app_closer.subprocess.run") as run:
        with pytest.raises(ValueError):
            AppCloserTool().execute(app)

    run.assert_not_called()


def test_custom_apps_can_be_opened_and_closed():
    fake = SimpleNamespace(custom_apps={"vs code": r"C:\Apps\Code.exe"})

    with patch("ai.app_launcher.settings", fake), patch(
        "ai.app_closer.subprocess.run", return_value=done()
    ) as run, patch("ai.app_launcher.os.startfile", create=True) as start:
        AppLauncherTool().execute("vs code")
        AppCloserTool().execute("vs code")

    start.assert_called_once_with(r"C:\Apps\Code.exe")
    assert run.call_args.args[0][1:] == ["/IM", "Code.exe"]


def test_custom_app_cannot_register_a_shell_or_system_process():
    fake = SimpleNamespace(
        custom_apps={"terminal": r"C:\Windows\System32\cmd.exe"}
    )

    with patch("ai.app_launcher.settings", fake):
        assert "terminal" not in AppLauncherTool.closable_processes()


@pytest.mark.parametrize(
    "text, app",
    [
        ("Close Notepad.", "notepad"),
        ("close the calculator", "calculator"),
        ("Please quit Google Chrome", "google chrome"),
        ("can you close my spotify app", "spotify"),
        ("Jarvis, exit Microsoft Edge", "microsoft edge"),
        ("shut down word", "word"),
    ],
)
def test_close_commands_are_detected(text, app):
    assert detect_close_app(text) == app


@pytest.mark.parametrize(
    "text",
    ["close the door", "close powershell", "shut down my computer",
     "open notepad", "how do I close chrome", "close", ""],
)
def test_other_sentences_are_ignored(text):
    assert detect_close_app(text) is None