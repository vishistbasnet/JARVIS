from unittest.mock import Mock

import pytest

from core.assistant import Assistant
from core.confirmation import ConfirmationManager
from speech.listener import SpeechResult


@pytest.mark.parametrize(
    "heard, action", [("Restart my computer.", "restart"), ("Shut down my PC", "shutdown")]
)
def test_power_command_asks_for_confirmation_without_asking_gemini(heard, action):
    from ai.system_control import SystemControlTool
    from unittest.mock import patch

    assistant = Assistant.__new__(Assistant)
    assistant.listener = Mock()
    assistant.listener.listen.side_effect = [
        SpeechResult(heard, 5.0),
        SpeechResult("no", 5.0),  # answer to the confirmation question
    ]
    assistant.confirmation = ConfirmationManager()
    assistant.context = Mock()
    assistant.context.get_messages.return_value = []
    assistant._speak_safely = Mock()

    tool = SystemControlTool()
    caller = Mock()
    caller.execute_tool_call.side_effect = lambda call: tool.execute(**call.args)
    assistant.tool_caller = caller

    with patch("ai.system_control.subprocess.run") as run:
        assistant.process_once()

    caller.request_tool_call.assert_not_called()
    run.assert_not_called()
    spoken = " ".join(str(c.args[0]) for c in assistant._speak_safely.call_args_list)
    assert "confirmation" in spoken.lower()
    assert "cancelled" in spoken.lower()