"""
Local detection of "close <app>" commands.

Matches only apps JARVIS can actually close, so ordinary sentences
("close the door") are never mistaken for commands, and Gemini cannot
talk itself out of using the tool.
"""

from __future__ import annotations

import re

from ai.app_launcher import AppLauncherTool

_CLOSE = re.compile(
    r"^(?:hey )?(?:jarvis )?(?:please )?"
    r"(?:(?:can|could|would|will) you )?(?:please )?"
    r"(?:close|quit|exit|terminate|kill|shut)(?: down)?"
    r"(?: the| my)? (?P<name>.+?)"
    r"(?: app| application| program| window)?(?: please)?$"
)


def detect_close_app(text: str) -> str | None:
    """Return the app alias to close, or None."""

    cleaned = re.sub(r"[^a-z' ]", " ", text.lower().replace("\u2019", "'"))
    cleaned = " ".join(cleaned.split())

    found = _CLOSE.match(cleaned)

    if not found:
        return None

    name = found.group("name").strip()

    return name if name in AppLauncherTool.closable_processes() else None