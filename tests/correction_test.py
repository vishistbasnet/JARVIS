from core.correction import CorrectionHandler
from core.intent import ConversationIntent


def test_correction_preserves_original_message() -> None:
    handler = CorrectionHandler()

    result = handler.handle(
        corrected_message="No, I meant YouTube",
        original_message="Open Gmail",
        intent=ConversationIntent.CORRECTION,
    )

    assert result.intent == ConversationIntent.CORRECTION
    assert result.original_message == "Open Gmail"
    assert result.corrected_message == "No, I meant YouTube"


def test_normal_message_is_not_changed() -> None:
    handler = CorrectionHandler()

    result = handler.handle(
        corrected_message="Open YouTube",
        original_message="Open Gmail",
        intent=ConversationIntent.NORMAL,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.original_message == "Open Gmail"
    assert result.corrected_message == "Open YouTube"


def test_correction_without_original_becomes_normal() -> None:
    handler = CorrectionHandler()

    result = handler.handle(
        corrected_message="I meant YouTube",
        original_message=None,
        intent=ConversationIntent.CORRECTION,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.original_message is None
    assert result.corrected_message == "I meant YouTube"


def test_empty_original_message_becomes_normal() -> None:
    handler = CorrectionHandler()

    result = handler.handle(
        corrected_message="I meant YouTube",
        original_message="   ",
        intent=ConversationIntent.CORRECTION,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.original_message is None
    assert result.corrected_message == "I meant YouTube"


def test_empty_corrected_message_is_rejected() -> None:
    handler = CorrectionHandler()

    try:
        handler.handle(
            corrected_message="   ",
            original_message="Open Gmail",
            intent=ConversationIntent.CORRECTION,
        )
    except ValueError as exc:
        assert str(exc) == "Corrected message cannot be empty."
    else:
        raise AssertionError(
            "Expected ValueError for empty corrected message"
        )