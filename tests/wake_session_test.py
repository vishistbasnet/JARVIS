from unittest.mock import Mock

import pytest

from speech.listener import SpeechResult
from speech.wake_word import SleepMatcher, WakeWordGate, WakeWordMatcher

wake = WakeWordMatcher("jarvis")
sleeper = SleepMatcher(wake)


@pytest.mark.parametrize(
    "text",
    ["go to sleep", "Go to sleep.", "Jarvis, go to sleep", "go to sleep now",
     "stop listening", "That's all", "goodnight", "good night Jarvis",
     "go on sleep mode", "Jarvis, please go on sleep mode now",
     "go into sleep mode", "switch to sleep mode", "enter sleep mode",
     "put yourself to sleep", "go to sleep jarvis", "go on standby mode"],
)
def test_sleep_phrases_match(text):
    assert sleeper.matches(text)


@pytest.mark.parametrize(
    "text",
    ["put the computer to sleep", "put my pc in sleep mode", "sleep",
     "put the system into sleep mode", "open youtube",
     "tell me when to go to sleep tonight", "what is sleep mode",
     "how do I go to standby", "", "Jarvis"],
)
def test_normal_commands_do_not_match(text):
    assert not sleeper.matches(text)


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def make(texts, session=300.0):
    listener = Mock()
    listener.listen.side_effect = [SpeechResult(t, 10.0) for t in texts]
    clock = Clock()
    on_sleep = Mock()
    gate = WakeWordGate(
        listener, wake, session_seconds=session, clock=clock,
        sleep_matcher=sleeper, on_sleep=on_sleep,
    )
    gate._stay_awake()  # as if the wake word was just heard
    return gate, clock, on_sleep


def test_stays_awake_for_many_commands_without_wake_word():
    gate, clock, _ = make(["open notepad", "what time is it", "lock the pc"])

    for expected in ("open notepad", "what time is it", "lock the pc"):
        clock.now += 60
        assert gate.listen().text == expected
        assert gate.is_awake


def test_sleep_phrase_puts_jarvis_to_sleep_and_is_not_a_command():
    gate, _, on_sleep = make(["go to sleep"])

    assert gate.listen().text == ""
    assert not gate.is_awake
    on_sleep.assert_called_once()


def test_idle_timeout_puts_jarvis_to_sleep():
    gate, clock, _ = make([])

    clock.now += 299
    assert gate.is_awake
    clock.now += 2
    assert not gate.is_awake


def test_silence_does_not_extend_the_session():
    gate, clock, _ = make([""])
    clock.now += 200

    gate.listen()
    clock.now += 101

    assert not gate.is_awake