from core.cancellation import CancellationHandler
from core.intent import ConversationIntent


def test_cancellation_is_detected() -> None:
    handler = CancellationHandler()

    result = handler.handle(
        message="cancel that",
        intent=ConversationIntent.CANCELLATION,
    )

    assert result.intent == ConversationIntent.CANCELLATION
    assert result.cancelled is True
    assert result.message == "The current request has been cancelled."


def test_normal_message_is_not_cancelled() -> None:
    handler = CancellationHandler()

    result = handler.handle(
        message="open YouTube",
        intent=ConversationIntent.NORMAL,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.cancelled is False
    assert result.message == "open YouTube"


def test_other_intent_is_not_cancelled() -> None:
    handler = CancellationHandler()

    result = handler.handle(
        message="yes",
        intent=ConversationIntent.CONFIRMATION,
    )

    assert result.intent == ConversationIntent.CONFIRMATION
    assert result.cancelled is False
    assert result.message == "yes"


def test_cancellation_does_not_execute_system_action() -> None:
    handler = CancellationHandler()

    result = handler.handle(
        message="cancel shutdown",
        intent=ConversationIntent.CANCELLATION,
    )

    assert result.cancelled is True
    assert "shutdown" not in result.message.lower()


def test_empty_message_is_rejected() -> None:
    handler = CancellationHandler()

    try:
        handler.handle(
            message="   ",
            intent=ConversationIntent.CANCELLATION,
        )
    except ValueError as exc:
        assert str(exc) == "Message cannot be empty."
    else:
        raise AssertionError(
            "Expected ValueError for empty message"
        )