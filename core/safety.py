"""
Safety manager for JARVIS.

Handles confirmation requirements for potentially dangerous actions.
"""

from __future__ import annotations

import re
from typing import Any, ClassVar


class SafetyManager:
    """Manage confirmation requirements for sensitive actions."""

    CONFIRMATION_REQUIRED_ACTIONS:ClassVar[set[str]] = {
        "shutdown",
        "restart",
    }

    CONFIRMATION_WORDS:ClassVar[set[str]] = {
        "yes",
        "yeah",
        "yep",
        "sure",
        "confirm",
        "confirmed",
        "do it",
        "go ahead",
        "okay",
        "ok",
        "proceed",
        "affirmative",
        "absolutely",
        "definitely",
        "go for it",
        "please do",
    }

    CANCELLATION_WORDS:ClassVar[set[str]] = {
        "no",
        "nope",
        "cancel",
        "stop",
        "don't",
        "do not",
        "no i don't",
        "never",
        "never mind",
        "nevermind",
        "nah",
        "abort",
        "negative",
        "wait",
        "hold on",
        "not now",
    }

    @classmethod
    def requires_confirmation(cls, action: str) -> bool:
        """Return whether an action requires confirmation."""

        action = action.strip().lower()

        return action in cls.CONFIRMATION_REQUIRED_ACTIONS

    @staticmethod
    def _normalise(text: str) -> str:
        """Lowercase and unify apostrophes so STT output matches."""

        return text.strip().lower().replace("\u2019", "'")

    @classmethod
    def _contains_phrase(cls, words: set[str], text: str) -> bool:
        """
        True if any phrase appears as whole words in the text.

        Whole-word matching stops "no" matching inside "know" or
        "now", and "yes" matching inside "yesterday".
        """

        text = cls._normalise(text)

        return any(
            re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text)
            for word in words
        )

    @classmethod
    def is_confirmation(cls, response: str) -> bool:
        """
        Return whether a response confirms the requested action.

        A response that also contains a cancellation phrase is never
        a confirmation ("no, don't do it" contains "do it").
        """

        if cls._contains_phrase(cls.CANCELLATION_WORDS, response):
            return False

        return cls._contains_phrase(cls.CONFIRMATION_WORDS, response)

    @classmethod
    def sensitive_action_for(
        cls,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> str | None:
        """Return the sensitive action a tool call would perform, or None."""
        tool = tool_name.strip().lower()

        if cls.requires_confirmation(tool):
            return tool

        if tool == "system_control":
            action = str((arguments or {}).get("action", "")).strip().lower()
            if cls.requires_confirmation(action):
                return action

        return None

    @classmethod
    def is_cancellation(cls, response: str) -> bool:
        """Return whether a response cancels the requested action."""

        return cls._contains_phrase(cls.CANCELLATION_WORDS, response)

    @classmethod
    def check_action(
        cls,
        action: str,
        confirm: bool = False,
    ) -> dict[str, Any]:
        """
        Determine whether an action can proceed.

        Dangerous actions require explicit confirmation.
        """

        action = action.strip().lower()

        if not action:
            raise ValueError("Action cannot be empty.")

        if not cls.requires_confirmation(action):
            return {
                "status": "allowed",
                "action": action,
                "requires_confirmation": False,
            }

        if confirm:
            return {
                "status": "allowed",
                "action": action,
                "requires_confirmation": True,
            }

        return {
            "status": "confirmation_required",
            "action": action,
            "requires_confirmation": True,
            "message": (
                f"Confirmation is required before {action}."
            ),
        }