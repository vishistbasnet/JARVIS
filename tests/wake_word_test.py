from unittest.mock import Mock

import numpy as np
import pytest

from speech.listener import SpeechResult
from speech.wake_word import (
    WakeWordGate,
    WakeWordMatcher,
    has_speech,
    tail_is_quiet,
)

RATE = 16_000


def loud(seconds=3.0):
    return np.full(int(RATE * seconds), 0.1, dtype=np.float32)


def silence(seconds=3.0):
    return np.zeros(int(RATE * seconds), dtype=np.float32)


def loud_then_quiet_tail(seconds=3.0):
    audio = loud(seconds)
    audio[-int(RATE * 0.6):] = 0.0
    return audio


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_gate(heard_text="", audio=None, **kwargs):
    listener = Mock()
    listener.record.return_value = loud() if audio is None else audio
    listener.transcribe.return_value = heard_text
    listener.listen.return_value = SpeechResult(text="", duration=5.0)
    clock = Clock()
    on_wake = Mock()
    gate = WakeWordGate(
        listener,
        WakeWordMatcher("jarvis"),
        on_wake=on_wake,
        clock=clock,
        **kwargs,
    )
    return gate, listener, clock, on_wake


# ---------------------------------------------------------------- matcher
@pytest.mark.parametrize(
    "text, remainder",
    [
        ("Jarvis", ""),
        ("Hey Jarvis", ""),
        ("Hey, Jarvis. Open YouTube.", "Open YouTube."),
        ("Okay Jarvis what's the weather", "what's the weather"),
        ("Jarvas open notepad", "open notepad"),   # misheard
        ("Jervis, what time is it", "what time is it"),
        ("Jarvis's open chrome", "open chrome"),
        ("hey hey jarvis do it", "do it"),
    ],
)
def test_wake_word_is_accepted(text, remainder):
    match = WakeWordMatcher("jarvis").match(text)
    assert match is not None
    assert match.remainder == remainder


@pytest.mark.parametrize(
    "text",
    [
        "Travis is coming over",
        "Hey Travis open the door",
        "Marvin what time is it",
        "I told Jarvis to open it",       # name not at the start
        "do you know jarvis",
        "open youtube",
        "",
        "hey hey hey jarvis",             # too many fillers
    ],
)
def test_other_speech_is_rejected(text):
    assert WakeWordMatcher("jarvis").match(text) is None


def test_custom_alias_is_accepted():
    matcher = WakeWordMatcher("jarvis", aliases=["service"])
    assert matcher.match("service open chrome").remainder == "open chrome"


# ------------------------------------------------------------ audio checks
def test_silence_is_not_speech_and_loud_audio_is():
    assert not has_speech(silence(), 0.01)
    assert has_speech(loud(), 0.01)


def test_tail_detection():
    assert tail_is_quiet(loud_then_quiet_tail(), 0.01)
    assert not tail_is_quiet(loud(), 0.01)


# -------------------------------------------------------------------- gate
def test_silence_never_reaches_whisper():
    gate, listener, _, _ = make_gate(audio=silence())

    result = gate.listen()

    assert result.text == ""
    listener.transcribe.assert_not_called()


def test_speech_without_wake_word_is_ignored_and_not_logged():
    gate, listener, _, on_wake = make_gate(heard_text="what a nice day")

    result = gate.listen()

    assert result.text == ""
    assert not gate.is_awake
    on_wake.assert_not_called()
    listener.transcribe.assert_called_once()
    assert listener.transcribe.call_args.kwargs["log_text"] is False


def test_wake_word_with_command_returns_command_directly():
    gate, listener, _, on_wake = make_gate(
        heard_text="Hey Jarvis open YouTube",
        audio=loud_then_quiet_tail(),
    )

    result = gate.listen()

    assert result.text == "open YouTube"
    assert gate.is_awake
    on_wake.assert_called_once()
    listener.listen.assert_not_called()


def test_wake_word_alone_then_listens_for_the_command():
    gate, listener, _, _ = make_gate(heard_text="Jarvis")
    listener.listen.return_value = SpeechResult(text="open chrome", duration=5.0)

    result = gate.listen()

    assert result.text == "open chrome"
    listener.listen.assert_called_once()


def test_command_cut_off_mid_sentence_is_continued():
    gate, listener, _, _ = make_gate(
        heard_text="Hey Jarvis open",
        audio=loud(),  # still loud at the end: user was mid-sentence
    )
    listener.listen.return_value = SpeechResult(text="youtube", duration=5.0)

    result = gate.listen()

    assert result.text == "open youtube"


def test_follow_up_needs_no_wake_word_until_session_expires():
    gate, listener, clock, _ = make_gate(
        heard_text="Hey Jarvis open YouTube",
        audio=loud_then_quiet_tail(),
        session_seconds=20.0,
    )
    gate.listen()  # wakes

    listener.listen.return_value = SpeechResult(text="and the weather", duration=5.0)
    clock.now += 10
    assert gate.listen().text == "and the weather"   # still awake, no wake word

    clock.now += 25                                   # session expired
    listener.record.reset_mock()
    gate.listen()
    listener.record.assert_called_once()              # back to wake-word mode


def test_sleep_requires_wake_word_again():
    gate, _, _, _ = make_gate(
        heard_text="Jarvis open chrome",
        audio=loud_then_quiet_tail(),
    )
    gate.listen()
    assert gate.is_awake

    gate.sleep()
    assert not gate.is_awake


def test_a_failing_wake_sound_does_not_break_the_gate():
    gate, _, _, on_wake = make_gate(
        heard_text="Jarvis open chrome",
        audio=loud_then_quiet_tail(),
    )
    on_wake.side_effect = RuntimeError("no sound device")

    assert gate.listen().text == "open chrome"
