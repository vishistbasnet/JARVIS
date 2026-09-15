"""
Correction handling for JARVIS.

This module represents a user's correction to a previous request.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.intent import ConversationIntent


@dataclass(frozen=True)
class CorrectionResult:
    """Result of processing a possible correction."""

    intent: ConversationIntent
    original_message: str | None
    corrected_message: str


class CorrectionHandler:
    """Handle corrections to a previous user request."""

    def handle(
        self,
        corrected_message: str,
        original_message: str | None = None,
        intent: ConversationIntent = ConversationIntent.NORMAL,
    ) -> CorrectionResult:
        """
        Process a corrected user request.

        The original request is preserved when available.
        """

        corrected_message = corrected_message.strip()

        if not corrected_message:
            raise ValueError("Corrected message cannot be empty.")

        if intent != ConversationIntent.CORRECTION:
            return CorrectionResult(
                intent=intent,
                original_message=original_message,
                corrected_message=corrected_message,
            )

        if not original_message:
            return CorrectionResult(
                intent=ConversationIntent.NORMAL,
                original_message=None,
                corrected_message=corrected_message,
            )

        original_message = original_message.strip()

        if not original_message:
            return CorrectionResult(
                intent=ConversationIntent.NORMAL,
                original_message=None,
                corrected_message=corrected_message,
            )

        return CorrectionResult(
            intent=ConversationIntent.CORRECTION,
            original_message=original_message,
            corrected_message=corrected_message,
        )