"""
High-level memory management for JARVIS.
"""

from __future__ import annotations

from core.memory import Memory
from core.memory_extractor import MemoryExtraction
from core.memory_quality import is_quality_memory
from core.memory_safety import is_safe_memory
from core.memory_store import MemoryStore

_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "user",
    "about",
    "am",
    "was",
    "were",
    "with",
    "you",
    "your",
}


def _tokenize(text: str) -> set[str]:
    """Normalize text into meaningful searchable tokens."""
    punctuation = ".,!?;:\"'()[]{}"

    return {
        word.lower().strip(punctuation)
        for word in text.split()
        if word.strip(punctuation)
        and word.lower().strip(punctuation) not in _STOP_WORDS
    }


class MemoryManager:
    """Provide a high-level interface for persistent memories."""

    def __init__(self, store: MemoryStore | None = None):
        self.store = store or MemoryStore()

    def remember(
        self,
        content: str,
        category: str = "general",
    ) -> Memory | None:
        """Create and persist a safe, non-duplicate memory."""

        content = content.strip()

        if not content:
            return None

        if not is_safe_memory(content):
            return None

        if not is_quality_memory(content):
            return None

        if self._is_duplicate(
            content=content,
            category=category,
        ):
            return None

        memory = Memory(
            content=content,
            category=category,
        )

        return self.store.add(memory)

    def recall(self, memory_id: int) -> Memory | None:
        """Retrieve a memory by ID."""

        return self.store.get(memory_id)

    def update(
        self,
        memory_id: int,
        content: str,
        category: str | None = None,
    ) -> Memory | None:
        """Update an existing memory after safety and quality checks."""

        content = content.strip()

        if not content:
            return None

        if not is_safe_memory(content):
            return None

        if not is_quality_memory(content):
            return None

        existing = self.store.get(memory_id)

        if existing is None:
            return None

        updated_category = (
            category.strip() if category is not None else existing.category
        )

        if not updated_category:
            return None

        normalized_content = content.strip().lower()

        for memory in self.store.get_all():
            if memory.memory_id == memory_id:
                continue

            if (
                memory.category == updated_category
                and memory.content.strip().lower() == normalized_content
            ):
                return None

        return self.store.update(
            memory_id=memory_id,
            content=content,
            category=updated_category,
        )

    def list_memories(self) -> list[Memory]:
        """Return all stored memories."""

        return self.store.get_all()

    def forget(self, memory_id: int) -> bool:
        """Delete a memory by ID."""

        return self.store.delete(memory_id)

    def search(
        self,
        query: str,
        limit: int = 5,
    ) -> list[Memory]:
        """Return memories ranked by meaningful token overlap."""

        if not query.strip() or limit <= 0:
            return []

        query_words = _tokenize(query)

        if not query_words:
            return []

        scored_memories: list[tuple[int, Memory]] = []

        for memory in self.store.get_all():
            memory_words = _tokenize(memory.content)
            score = len(query_words & memory_words)

            if score > 0:
                scored_memories.append((score, memory))

        scored_memories.sort(
            key=lambda item: (
                -item[0],
                item[1].memory_id or 0,
            )
        )

        return [memory for _, memory in scored_memories[:limit]]

    def find_related_memory(
        self,
        memory: Memory,
    ) -> Memory | None:
        """Find a unique, relevant existing memory for an update."""

        candidate_words = _tokenize(memory.content)

        if not candidate_words:
            return None

        scored_memories: list[tuple[int, Memory]] = []

        for candidate in self.store.get_all():
            if candidate.category != memory.category:
                continue

            if candidate.memory_id is None:
                continue

            existing_words = _tokenize(candidate.content)
            score = len(candidate_words & existing_words)

            if score >= 2:
                scored_memories.append((score, candidate))

        if not scored_memories:
            return None

        highest_score = max(score for score, _ in scored_memories)

        best_matches = [
            candidate
            for score, candidate in scored_memories
            if score == highest_score
        ]

        # Do not guess when multiple memories are equally relevant.
        if len(best_matches) != 1:
            return None

        return best_matches[0]

    def build_context(
        self,
        query: str,
        limit: int = 5,
    ) -> str:
        """Build a formatted context string from relevant memories."""

        memories = self.search(
            query=query,
            limit=limit,
        )

        if not memories:
            return ""

        lines = ["Relevant memories about the user:"]

        for memory in memories:
            lines.append(f"- [{memory.category}] {memory.content}")

        return "\n".join(lines)

    def remember_from_message(
        self,
        user_message: str,
        extractor,
    ) -> Memory | None:
        """Apply a memory change extracted from a user message."""

        extraction: MemoryExtraction = extractor.extract(user_message)

        if extraction.operation == "none":
            return None

        if extraction.memory is None:
            return None

        if extraction.operation == "new":
            return self.remember(
                content=extraction.memory.content,
                category=extraction.memory.category,
            )

        if extraction.operation == "update":
            related_memory = self.find_related_memory(extraction.memory)

            if related_memory is None or related_memory.memory_id is None:
                return None

            return self.update(
                memory_id=related_memory.memory_id,
                content=extraction.memory.content,
                category=extraction.memory.category,
            )

        return None

    def _is_duplicate(
        self,
        content: str,
        category: str,
    ) -> bool:
        """Return True when an equivalent memory already exists."""

        normalized_content = content.strip().lower()

        for memory in self.store.get_all():
            if (
                memory.category == category
                and memory.content.strip().lower() == normalized_content
            ):
                return True

        return False
