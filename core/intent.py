"""
Conversational intent definitions for JARVIS.

This module represents the high-level intent of a user's message.
It does not perform intent detection yet.
"""

from __future__ import annotations

from enum import Enum


class ConversationIntent(str, Enum):
    """Supported conversational intents for JARVIS."""

    NORMAL = "normal"
    FOLLOW_UP = "follow_up"
    CORRECTION = "correction"
    CONFIRMATION = "confirmation"
    CANCELLATION = "cancellation"
    REPEAT = "repeat"