"""
Conversational intent detection for JARVIS.

This module provides lightweight detection of common conversational
follow-up intents. It does not use an LLM yet.
"""

from __future__ import annotations

from core.intent import ConversationIntent


class IntentDetector:
    """Detect basic conversational intent from user text."""

    def detect(self, text: str) -> ConversationIntent:
        """
        Detect the most likely conversational intent.

        The current implementation uses simple phrase matching.
        More advanced context-aware detection will be added later.
        """

        normalized = text.strip().lower()

        if not normalized:
            return ConversationIntent.NORMAL

        if self._is_cancellation(normalized):
            return ConversationIntent.CANCELLATION

        if self._is_correction(normalized):
            return ConversationIntent.CORRECTION

        if self._is_confirmation(normalized):
            return ConversationIntent.CONFIRMATION

        if self._is_repeat(normalized):
            return ConversationIntent.REPEAT

        if self._is_follow_up(normalized):
            return ConversationIntent.FOLLOW_UP

        return ConversationIntent.NORMAL

    @staticmethod
    def _is_cancellation(text: str) -> bool:
        phrases = (
            "cancel",
            "cancel that",
            "never mind",
            "nevermind",
            "stop",
            "forget it",
        )
        return any(phrase in text for phrase in phrases)

    @staticmethod
    def _is_correction(text: str) -> bool:
        phrases = (
            "i meant",
            "actually",
            "correction",
            "that's wrong",
            "that is wrong",
            "not that",
        )
        return any(phrase in text for phrase in phrases)

    @staticmethod
    def _is_confirmation(text: str) -> bool:
        phrases = (
            "yes",
            "yeah",
            "yep",
            "sure",
            "okay",
            "ok",
            "do it",
            "go ahead",
        )
        return text in phrases

    @staticmethod
    def _is_repeat(text: str) -> bool:
        phrases = (
            "repeat",
            "say that again",
            "say it again",
            "what did you say",
            "repeat that",
        )
        return any(phrase in text for phrase in phrases)

    @staticmethod
    def _is_follow_up(text: str) -> bool:
        phrases = (
            "also",
            "and",
            "then",
            "what about",
            "how about",
            "what else",
        )
        return any(text.startswith(phrase) for phrase in phrases)