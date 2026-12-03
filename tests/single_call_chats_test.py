from types import SimpleNamespace
from unittest.mock import patch

from tests.assistant_conversation_integration_test import (
    create_test_assistant,
    speech_result,
)


def run(text_answer, memory_context=""):
    assistant = create_test_assistant()
    assistant.listener.listen.return_value = speech_result("What is the capital of France?")
    assistant.memory.build_context.return_value = memory_context
    assistant.tool_caller.request_tool_call.return_value = (
        SimpleNamespace(text=text_answer),
        None,
    )
    assistant.llm.chat.return_value = "from second call"

    return assistant, assistant.process_once()


def test_plain_chat_uses_the_first_reply_and_skips_second_call():
    assistant, response = run("Paris.")

    assert response == "Paris."
    assistant.llm.chat.assert_not_called()


def test_tool_check_receives_conversation_history():
    assistant, _ = run("Paris.")

    assert "history" in assistant.tool_caller.request_tool_call.call_args.kwargs


def test_memory_turns_still_use_the_chat_call():
    assistant, response = run("Paris.", memory_context="User likes France.")

    assert response == "from second call"
    assistant.llm.chat.assert_called_once()


def test_empty_first_reply_falls_back_to_chat_call():
    assistant, response = run("   ")

    assert response == "from second call"


def test_setting_can_turn_the_shortcut_off():
    with patch("core.assistant.settings.single_call_chat", False):
        assistant, response = run("Paris.")

    assert response == "from second call"