"""
Follow-up conversation handling for JARVIS.

This module determines whether a message should be interpreted
in relation to the previous user message and builds a contextual
request when appropriate.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.intent import ConversationIntent


@dataclass(frozen=True)
class FollowUpResult:
    """Result of processing a possible follow-up message."""

    intent: ConversationIntent
    message: str
    previous_message: str | None = None


class FollowUpHandler:
    """Handle basic follow-up relationships between user messages."""

    def handle(
        self,
        message: str,
        previous_message: str | None = None,
        intent: ConversationIntent = ConversationIntent.NORMAL,
    ) -> FollowUpResult:
        """
        Process a message using the previous user message when needed.

        A follow-up is only given additional context when the caller
        has already identified it as a FOLLOW_UP intent.
        """

        message = message.strip()

        if not message:
            raise ValueError("Message cannot be empty.")

        if intent != ConversationIntent.FOLLOW_UP:
            return FollowUpResult(
                intent=intent,
                message=message,
                previous_message=previous_message,
            )

        if not previous_message:
            return FollowUpResult(
                intent=ConversationIntent.NORMAL,
                message=message,
                previous_message=None,
            )

        previous_message = previous_message.strip()

        if not previous_message:
            return FollowUpResult(
                intent=ConversationIntent.NORMAL,
                message=message,
                previous_message=None,
            )

        contextual_message = (
            f"Previous user request:\n{previous_message}\n\n"
            f"Follow-up user request:\n{message}"
        )

        return FollowUpResult(
            intent=ConversationIntent.FOLLOW_UP,
            message=contextual_message,
            previous_message=previous_message,
        )