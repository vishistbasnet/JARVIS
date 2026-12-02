from unittest.mock import Mock

import pytest

from core.assistant import Assistant
from core.confirmation import ConfirmationManager
from core.safety import SafetyManager
from speech.listener import SpeechResult


def make_assistant(replies):
    assistant = Assistant.__new__(Assistant)
    assistant.listener = Mock()
    assistant.listener.listen.side_effect = [SpeechResult(r, 5.0) for r in replies]
    assistant.confirmation = ConfirmationManager()
    assistant.context = Mock()
    assistant._speak_safely = Mock()
    assistant._execute_confirmed_action = Mock(return_value="done")
    return assistant


def call(assistant, action="shutdown"):
    return assistant._handle_confirmation(
        function_call=Mock(args={"action": action}), duration=5.0
    )


@pytest.mark.parametrize("action", ["shutdown", "restart"])
def test_missed_answer_is_retried_once_then_confirmed(action):
    assistant = make_assistant(["", "yes please"])

    assert call(assistant, action) == "done"
    assert assistant.listener.listen.call_count == 2
    assistant._execute_confirmed_action.assert_called_once_with(action=action)


def test_only_one_retry_then_nothing_runs():
    assistant = make_assistant(["mumble", "mumble"])

    call(assistant)

    assert assistant.listener.listen.call_count == 2
    assistant._execute_confirmed_action.assert_not_called()


def test_cancel_runs_nothing():
    assistant = make_assistant(["no, don't do it"])

    call(assistant)

    assistant._execute_confirmed_action.assert_not_called()


@pytest.mark.parametrize("text", ["okay", "OK", "proceed", "go for it"])
def test_more_natural_yes_words(text):
    assert SafetyManager.is_confirmation(text)


@pytest.mark.parametrize("text", ["never mind", "okay stop", "wait", "abort"])
def test_cancel_words_win(text):
    assert not SafetyManager.is_confirmation(text)
    assert SafetyManager.is_cancellation(text)