"""
Tests for automatic memory extraction.
"""

from unittest.mock import MagicMock

from core.errors import LLMError
from core.memory_extractor import MemoryExtractor


def test_extracts_new_memory_from_llm_response():
    llm = MagicMock()

    llm.chat.return_value = """
{
    "operation": "new",
    "content": "The user prefers concise answers.",
    "category": "preference"
}
"""

    extractor = MemoryExtractor(llm)

    result = extractor.extract("I prefer concise answers.")

    assert result.operation == "new"
    assert result.memory is not None
    assert result.memory.content == ("The user prefers concise answers.")
    assert result.memory.category == "preference"


def test_extracts_update_operation_from_llm_response():
    llm = MagicMock()

    llm.chat.return_value = """
{
    "operation": "update",
    "content": "The user prefers Python.",
    "category": "preference"
}
"""

    extractor = MemoryExtractor(llm)

    result = extractor.extract("I actually prefer Python now.")

    assert result.operation == "update"
    assert result.memory is not None
    assert result.memory.content == "The user prefers Python."
    assert result.memory.category == "preference"


def test_returns_none_operation_when_llm_says_not_to_remember():
    llm = MagicMock()

    llm.chat.return_value = """
{
    "operation": "none",
    "content": "",
    "category": "general"
}
"""

    extractor = MemoryExtractor(llm)

    result = extractor.extract("What is the capital of France?")

    assert result.operation == "none"
    assert result.memory is None


def test_returns_none_operation_for_invalid_json():
    llm = MagicMock()

    llm.chat.return_value = "This is not valid JSON."

    extractor = MemoryExtractor(llm)

    result = extractor.extract("I like Python.")

    assert result.operation == "none"
    assert result.memory is None


def test_returns_none_operation_for_empty_message():
    llm = MagicMock()

    extractor = MemoryExtractor(llm)

    result = extractor.extract("   ")

    assert result.operation == "none"
    assert result.memory is None

    llm.chat.assert_not_called()


def test_invalid_category_falls_back_to_general():
    llm = MagicMock()

    llm.chat.return_value = """
{
    "operation": "new",
    "content": "The user likes Python.",
    "category": "unknown"
}
"""

    extractor = MemoryExtractor(llm)

    result = extractor.extract("I really like Python.")

    assert result.operation == "new"
    assert result.memory is not None
    assert result.memory.content == "The user likes Python."
    assert result.memory.category == "general"


def test_invalid_operation_falls_back_to_none():
    llm = MagicMock()

    llm.chat.return_value = """
{
    "operation": "replace_everything",
    "content": "The user prefers Python.",
    "category": "preference"
}
"""

    extractor = MemoryExtractor(llm)

    result = extractor.extract("Change my preference.")

    assert result.operation == "none"
    assert result.memory is None


def test_extracts_all_supported_memory_categories():
    from core.memory import MemoryCategory

    for category in MemoryCategory:
        llm = MagicMock()

        llm.chat.return_value = (
            '{"operation": "new", '
            f'"content": "The user has a useful {category.value} memory.", '
            f'"category": "{category.value}"}}'
        )

        extractor = MemoryExtractor(llm)

        result = extractor.extract("Remember this stable information.")

        assert result.operation == "new"
        assert result.memory is not None
        assert result.memory.category == category.value


def test_returns_none_for_json_array():
    llm = MagicMock()
    llm.chat.return_value = "[]"

    extractor = MemoryExtractor(llm)
    result = extractor.extract("I prefer concise answers.")

    assert result.operation == "none"
    assert result.memory is None


def test_returns_none_for_json_string():
    llm = MagicMock()
    llm.chat.return_value = '"hello"'

    extractor = MemoryExtractor(llm)
    result = extractor.extract("I prefer concise answers.")

    assert result.operation == "none"
    assert result.memory is None


def test_returns_none_for_json_number():
    llm = MagicMock()
    llm.chat.return_value = "42"

    extractor = MemoryExtractor(llm)
    result = extractor.extract("I prefer concise answers.")

    assert result.operation == "none"
    assert result.memory is None


def test_returns_none_when_llm_raises_an_exception():
    llm = MagicMock()
    llm.chat.side_effect = LLMError("LLM provider unavailable")

    extractor = MemoryExtractor(llm)

    result = extractor.extract("I prefer concise answers.")

    assert result.operation == "none"
    assert result.memory is None
