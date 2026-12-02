"""
Local detection of "shut down / restart / sleep my computer" commands.

Gemini sometimes refuses to call the system_control tool for these
(it answers "I can't shut down your computer" instead), so the safety
and confirmation flow never runs. Detecting them locally makes them
reliable. Shutdown and restart STILL go through the normal spoken
confirmation; this only decides which action was asked for.

Common Whisper mishearings are included ("really start" for
"restart", "so down" for "shut down").
"""

from __future__ import annotations

import re

_TARGET = re.compile(r"\b(?:computer|pc|laptop|system|windows|machine)\b")

_SHUTDOWN = re.compile(
    r"\b(?:shut ?down|shut ?off|power (?:off|down)|turn off|switch off"
    r"|shot down|so down)\b"
)
_RESTART = re.compile(
    r"\b(?:re ?start|re ?boot|really start|rest art)\b"
)
_SLEEP = re.compile(r"\bsleep\b")

# Short bare commands that need no "computer" word.
_BARE_SHUTDOWN = {"shut down", "shutdown", "shut down now", "shutdown now", "power off"}
_BARE_RESTART = {"restart", "restart now", "reboot", "reboot now"}

_NEGATIONS = re.compile(
    r"\b(?:don't|dont|do not|never|cancel|stop|abort|without)\b"
)
_QUESTION_STARTS = {
    "how", "what", "why", "when", "where", "who", "which",
    "should", "is", "are", "does",
}
_MAX_WORDS = 10


def detect_power_action(text: str) -> str | None:
    """Return "shutdown", "restart", "sleep", or None."""

    cleaned = re.sub(r"[^a-z' ]", " ", text.lower().replace("\u2019", "'"))
    words = cleaned.split()

    if not words or len(words) > _MAX_WORDS:
        return None

    if words[0] in _QUESTION_STARTS or _NEGATIONS.search(cleaned):
        return None

    normalised = " ".join(words)

    if normalised in _BARE_SHUTDOWN:
        return "shutdown"

    if normalised in _BARE_RESTART:
        return "restart"

    if not _TARGET.search(normalised):
        return None

    found = []

    if _SHUTDOWN.search(normalised):
        found.append("shutdown")

    if _RESTART.search(normalised):
        found.append("restart")

    if _SLEEP.search(normalised):
        found.append("sleep")

    # Mixed or unclear ("restart or shut down") is left to the user to repeat.
    return found[0] if len(found) == 1 else None