"""
Cancellation handling for JARVIS.

This module handles cancellation of the current conversational
request. It does not execute system-control actions such as
shutdown or restart.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.intent import ConversationIntent


@dataclass(frozen=True)
class CancellationResult:
    """Result of processing a cancellation request."""

    intent: ConversationIntent
    cancelled: bool
    message: str


class CancellationHandler:
    """Handle cancellation of the current conversational request."""

    def handle(
        self,
        message: str,
        intent: ConversationIntent = ConversationIntent.NORMAL,
    ) -> CancellationResult:
        """
        Process a possible cancellation.

        Cancellation only affects the current conversational flow.
        It does not execute or authorize any system-control action.
        """

        message = message.strip()

        if not message:
            raise ValueError("Message cannot be empty.")

        if intent != ConversationIntent.CANCELLATION:
            return CancellationResult(
                intent=intent,
                cancelled=False,
                message=message,
            )

        return CancellationResult(
            intent=ConversationIntent.CANCELLATION,
            cancelled=True,
            message="The current request has been cancelled.",
        )