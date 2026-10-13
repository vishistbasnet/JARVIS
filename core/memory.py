"""
Memory models for JARVIS.

Defines the structure used to represent persistent user memories.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class MemoryCategory(StrEnum):
    """Supported categories for persistent user memories."""

    PREFERENCE = "preference"
    PROJECT = "project"
    GOAL = "goal"
    PERSONAL = "personal"
    GENERAL = "general"


@dataclass(slots=True)
class Memory:
    """A single persistent memory belonging to the user."""

    content: str
    category: str = MemoryCategory.GENERAL
    created_at: datetime | None = None
    updated_at: datetime | None = None
    memory_id: int | None = None
