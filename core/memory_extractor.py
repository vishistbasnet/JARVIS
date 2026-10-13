"""
Automatic memory extraction for JARVIS.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from ai.llm import LLMProvider
from core.errors import LLMError
from core.memory import Memory, MemoryCategory


@dataclass(slots=True)
class MemoryExtraction:
    """Result of analyzing a user message for memory changes."""

    operation: str
    memory: Memory | None = None


MEMORY_EXTRACTION_PROMPT = """
You are a memory extraction component for a personal AI assistant.

Analyze the user's message and determine whether it contains information
that is useful to remember for future conversations.

Determine one operation:

- "new"    -> the user provides a new stable fact or preference
- "update" -> the user changes, corrects, or replaces previously stated
              information
- "none"   -> nothing should be remembered

Only extract stable, user-specific information such as:
- preferences
- projects
- goals
- personal facts
- important recurring information

Do NOT extract:
- temporary requests
- questions
- commands
- greetings
- general knowledge
- information about other people
- sensitive information
- information that is only relevant to the current conversation

Return ONLY valid JSON in exactly this format:

{
  "operation": "new",
  "content": "short memory statement",
  "category": "preference"
}

For an update:

{
  "operation": "update",
  "content": "short updated memory statement",
  "category": "preference"
}

If nothing should be remembered:

{
  "operation": "none",
  "content": "",
  "category": "general"
}

Allowed categories:
- preference
- project
- goal
- personal
- general

Allowed operations:
- new
- update
- none

User message:
""".strip()


class MemoryExtractor:
    """Extract potentially useful memory changes from user messages."""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    def extract(self, user_message: str) -> MemoryExtraction:
        """Extract a memory operation from a user message."""

        if not user_message.strip():
            return MemoryExtraction(operation="none")

        prompt = f"{MEMORY_EXTRACTION_PROMPT}\n\n{user_message.strip()}"

        try:
            response = self.llm.chat(prompt)
        except LLMError:
            return MemoryExtraction(operation="none")

        try:
            data = json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return MemoryExtraction(operation="none")

        if not isinstance(data, dict):
            return MemoryExtraction(operation="none")

        operation = str(data.get("operation", "none")).strip().lower()

        if operation not in {"new", "update", "none"}:
            operation = "none"

        if operation == "none":
            return MemoryExtraction(operation="none")

        content = str(data.get("content", "")).strip()

        if not content:
            return MemoryExtraction(operation="none")

        category = str(data.get("category", "general")).strip().lower()

        allowed_categories = {category.value for category in MemoryCategory}

        if category not in allowed_categories:
            category = MemoryCategory.GENERAL

        return MemoryExtraction(
            operation=operation,
            memory=Memory(
                content=content,
                category=category,
            ),
        )
