"""
Optional wake-word gating for JARVIS.

When enabled, JARVIS stays idle until it hears its name ("Hey Jarvis,
open YouTube"). Everything runs locally: audio is checked on this
computer, and nothing is sent to the LLM until the wake word is heard.

How it works (no extra dependencies):
  1. Record a short window of audio.
  2. If it is silent, stop. Whisper is never run on silence.
  3. Otherwise transcribe it and look for the wake word at the START
     of what was said.
  4. After a wake, stay "awake" for a while so follow-up commands do
     not need the wake word again.

WakeWordMatcher / WakeWordGate are small and self-contained, so a
dedicated engine (for example openWakeWord) can replace the
transcribe-and-match step later without touching the Assistant.
"""

from __future__ import annotations

import difflib
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from speech.listener import SpeechListener, SpeechResult
from utils.logger import get_logger

logger = get_logger(__name__)

_SAMPLE_RATE = SpeechListener.SAMPLE_RATE
_FRAME_SIZE = int(_SAMPLE_RATE * 0.03)  # 30 ms frames

_TOKEN = re.compile(r"[A-Za-z'\u2019]+")
_FILLERS = {"hey", "hi", "hello", "okay", "ok", "yo", "so", "um", "uh", "oh"}

# Common Whisper mishearings of "Jarvis".
DEFAULT_ALIASES = frozenset(
    {"jarvas", "jarvus", "jervis", "jarves", "garvis", "charvis", "jarvice"}
)


# --------------------------------------------------------------------------
# Audio helpers
# --------------------------------------------------------------------------
def _frame_rms(audio: np.ndarray) -> np.ndarray:
    usable = (audio.size // _FRAME_SIZE) * _FRAME_SIZE
    if usable == 0:
        return np.zeros(0, dtype=np.float32)

    frames = audio[:usable].reshape(-1, _FRAME_SIZE)
    return np.sqrt(np.mean(np.square(frames), axis=1))


def has_speech(
    audio: np.ndarray,
    threshold: float,
    min_frames: int = 5,
) -> bool:
    """True if enough 30 ms frames are louder than the threshold."""

    return int(np.count_nonzero(_frame_rms(audio) >= threshold)) >= min_frames


def tail_is_quiet(
    audio: np.ndarray,
    threshold: float,
    tail_seconds: float = 0.4,
) -> bool:
    """True if the end of the clip is quiet, i.e. the speaker finished."""

    tail = audio[-int(_SAMPLE_RATE * tail_seconds):]
    rms = _frame_rms(tail)
    return rms.size == 0 or float(rms.max()) < threshold


# --------------------------------------------------------------------------
# Text matching
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class WakeMatch:
    """A wake word was heard; `remainder` is what followed it."""

    remainder: str


class WakeWordMatcher:
    """
    Finds the wake word at the start of a transcript.

    The wake word must be the first word, or follow up to two filler
    words ("hey", "okay"...). So "Hey Jarvis, open YouTube" matches but
    "I told Jarvis to open it" and "Hey Travis" do not.
    """

    MAX_FILLERS = 2

    def __init__(
        self,
        wake_word: str = "jarvis",
        aliases: Iterable[str] = (),
        threshold: float = 0.8,
    ) -> None:
        self.wake_word = wake_word.strip().lower()
        self.threshold = threshold
        self.aliases = DEFAULT_ALIASES | {
            alias.strip().lower() for alias in aliases if alias.strip()
        }

    def _is_wake_token(self, token: str) -> bool:
        if token == self.wake_word or token in self.aliases:
            return True

        ratio = difflib.SequenceMatcher(None, token, self.wake_word).ratio()
        return ratio >= self.threshold

    def match(self, text: str) -> WakeMatch | None:
        fillers_seen = 0

        for found in _TOKEN.finditer(text):
            token = found.group().lower().replace("\u2019", "'").strip("'")

            if token.endswith("'s"):
                token = token[:-2]

            if self._is_wake_token(token):
                remainder = text[found.end():].lstrip(" ,.:;!?-\u2014").strip()
                return WakeMatch(remainder=remainder)

            if token not in _FILLERS:
                return None

            fillers_seen += 1
            if fillers_seen > self.MAX_FILLERS:
                return None

        return None


# --------------------------------------------------------------------------
# Sleep phrases
# --------------------------------------------------------------------------
DEFAULT_SLEEP_PHRASES = frozenset(
    {
        "go to sleep",
        "go to standby",
        "go on standby",
        "sleep mode",
        "standby mode",
        "stop listening",
        "that's all",
        "that is all",
        "goodbye",
        "good bye",
        "good night",
        "goodnight",
        "go quiet",
    }
)


class SleepMatcher:
    """
    Recognises phrases that put JARVIS itself back on standby, such as
    "go to sleep", "go on sleep mode" or "stop listening".

    Short sentences about the assistant match. Anything that names the
    computer ("put the computer to sleep", "put my PC in sleep mode")
    or asks a question ("when should I go to sleep?") is left alone, so
    it still reaches the system_control tool.
    """

    TRAILING = {"now", "please", "thanks", "thank", "you"}

    MAX_WORDS = 8

    # Words that mean the sentence is about something else.
    NOT_FOR_ME = frozenset(
        {
            "computer", "pc", "laptop", "system", "windows", "machine",
            "device", "screen", "monitor", "display",
            "when", "what", "how", "why", "tell", "remind", "should",
            "tonight", "alarm", "timer", "tomorrow", "bed",
        }
    )

    PATTERNS = tuple(
        re.compile(p)
        for p in (
            r"\b(?:go|going|get|switch|turn|put|stay|be|enter|goto)\b"
            r".{0,14}\b(?:sleep|standby|quiet|silent|rest)\b",
            r"\bsleep mode\b",
            r"\bstand ?by\b",
            r"\bstop listening\b",
            r"\bthat(?:'s| is) all\b",
            r"\bgood ?(?:bye|night)\b",
        )
    )

    def __init__(
        self,
        wake_matcher: WakeWordMatcher,
        extra_phrases: Iterable[str] = (),
    ) -> None:
        self._wake = wake_matcher
        extras = {p.strip().lower() for p in extra_phrases if p.strip()}
        self.phrases = {
            self._words(phrase) for phrase in DEFAULT_SLEEP_PHRASES | extras
        }

    def _words(self, text: str) -> str:
        tokens = [
            found.group().lower().replace("\u2019", "'")
            for found in _TOKEN.finditer(text)
        ]
        tokens = [
            t
            for t in tokens
            if t not in _FILLERS and not self._wake._is_wake_token(t.strip("'"))
        ]

        while tokens and tokens[-1] in self.TRAILING:
            tokens.pop()

        return " ".join(tokens)

    def matches(self, text: str) -> bool:
        words = self._words(text)

        if not words:
            return False

        if words in self.phrases:
            return True

        tokens = words.split()

        if len(tokens) > self.MAX_WORDS or self.NOT_FOR_ME.intersection(tokens):
            return False

        return any(pattern.search(words) for pattern in self.PATTERNS)


# --------------------------------------------------------------------------
# Feedback sound
# --------------------------------------------------------------------------
def play_wake_sound() -> None:
    """Short beep so the user knows JARVIS heard its name (Windows)."""

    try:
        import winsound

        winsound.Beep(880, 120)
    except Exception:
        pass  # not Windows, or no sound device: silently skip


# --------------------------------------------------------------------------
# The gate used by the Assistant
# --------------------------------------------------------------------------
class WakeWordGate:
    """
    Drop-in replacement for `listener.listen()` that only returns speech
    once the wake word has been heard (or while the session is awake).

    Returns a SpeechResult with empty text when there is nothing to
    process, exactly like the listener does for silence.
    """

    def __init__(
        self,
        listener: SpeechListener,
        matcher: WakeWordMatcher,
        window_seconds: float = 3.0,
        session_seconds: float = 20.0,
        energy_threshold: float = 0.01,
        on_wake: Callable[[], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_matcher: SleepMatcher | None = None,
        on_sleep: Callable[[], None] | None = None,
    ) -> None:
        self._sleep_matcher = sleep_matcher
        self._on_sleep = on_sleep
        self._listener = listener
        self._matcher = matcher
        self._window = window_seconds
        self._session = session_seconds
        self._threshold = energy_threshold
        self._on_wake = on_wake
        self._clock = clock
        self._awake_until = 0.0

    @property
    def is_awake(self) -> bool:
        return self._clock() < self._awake_until

    def sleep(self) -> None:
        """Require the wake word again."""
        self._awake_until = 0.0

    def _stay_awake(self) -> None:
        self._awake_until = self._clock() + self._session

    def listen(self, duration: float = 5.0) -> SpeechResult:
        if self.is_awake:
            result = self._listener.listen(duration=duration)
            heard = result.text.strip()

            if heard and self._sleep_matcher and self._sleep_matcher.matches(heard):
                logger.info("Sleep phrase heard. Going back to standby.")
                self.sleep()

                if self._on_sleep is not None:
                    try:
                        self._on_sleep()
                    except Exception:
                        logger.exception("Sleep notice failed.")

                return SpeechResult(text="", duration=result.duration)

            if heard:
                self._stay_awake()

            return result

        return self._listen_for_wake_word(duration)

    def _listen_for_wake_word(self, duration: float) -> SpeechResult:
        nothing = SpeechResult(text="", duration=self._window)

        audio = self._listener.record(self._window, quiet=True)

        if not has_speech(audio, self._threshold):
            return nothing

        # Idle checks must never write overheard conversation to the log.
        text = self._listener.transcribe(audio, log_text=False)
        match = self._matcher.match(text)

        if match is None:
            return nothing

        logger.info("Wake word detected.")
        self._stay_awake()

        if self._on_wake is not None:
            try:
                self._on_wake()
            except Exception:
                logger.exception("Wake sound failed.")

        command = match.remainder

        if not command:
            # Only the name was said; the command comes next.
            return self._listener.listen(duration=duration)

        if not tail_is_quiet(audio, self._threshold):
            # The clip ended while the user was still talking.
            rest = self._listener.listen(duration=duration)
            command = f"{command} {rest.text}".strip()

        return SpeechResult(text=command, duration=self._window)