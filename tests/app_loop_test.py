from unittest.mock import Mock

import pytest

from app import run_assistant_loop


def test_loop_survives_a_failed_turn_and_keeps_listening():
    assistant = Mock()
    assistant.process_once.side_effect = [
        RuntimeError("no internet"),
        None,
        KeyboardInterrupt(),
    ]

    with pytest.raises(KeyboardInterrupt):
        run_assistant_loop(assistant)

    assert assistant.process_once.call_count == 3
    assistant._speak_safely.assert_called_once()


def test_loop_gives_up_after_repeated_failures():
    assistant = Mock()
    assistant.process_once.side_effect = RuntimeError("mic dead")

    with pytest.raises(RuntimeError, match="mic dead"):
        run_assistant_loop(assistant, max_consecutive_failures=3)

    assert assistant.process_once.call_count == 3


def test_failure_counter_resets_after_a_good_turn():
    assistant = Mock()
    assistant.process_once.side_effect = [
        RuntimeError("a"), RuntimeError("b"), None,
        RuntimeError("c"), RuntimeError("d"), KeyboardInterrupt(),
    ]

    with pytest.raises(KeyboardInterrupt):
        run_assistant_loop(assistant, max_consecutive_failures=3)

    assert assistant.process_once.call_count == 6


def test_a_broken_speaker_does_not_crash_the_loop():
    assistant = Mock()
    assistant.process_once.side_effect = [RuntimeError("x"), KeyboardInterrupt()]
    assistant._speak_safely.side_effect = RuntimeError("tts down")

    with pytest.raises(KeyboardInterrupt):
        run_assistant_loop(assistant)