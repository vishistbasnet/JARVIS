from core.follow_up import FollowUpHandler
from core.intent import ConversationIntent


def test_follow_up_combines_previous_message() -> None:
    handler = FollowUpHandler()

    result = handler.handle(
        message="also open Gmail",
        previous_message="open YouTube",
        intent=ConversationIntent.FOLLOW_UP,
    )

    assert result.intent == ConversationIntent.FOLLOW_UP
    assert result.previous_message == "open YouTube"
    assert "Previous user request:" in result.message
    assert "open YouTube" in result.message
    assert "also open Gmail" in result.message


def test_normal_message_is_not_modified() -> None:
    handler = FollowUpHandler()

    result = handler.handle(
        message="What is the weather?",
        previous_message="open YouTube",
        intent=ConversationIntent.NORMAL,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.message == "What is the weather?"
    assert result.previous_message == "open YouTube"


def test_follow_up_without_previous_message_becomes_normal() -> None:
    handler = FollowUpHandler()

    result = handler.handle(
        message="also open Gmail",
        previous_message=None,
        intent=ConversationIntent.FOLLOW_UP,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.message == "also open Gmail"
    assert result.previous_message is None


def test_follow_up_with_empty_previous_message_becomes_normal() -> None:
    handler = FollowUpHandler()

    result = handler.handle(
        message="and open Gmail",
        previous_message="   ",
        intent=ConversationIntent.FOLLOW_UP,
    )

    assert result.intent == ConversationIntent.NORMAL
    assert result.message == "and open Gmail"


def test_empty_message_is_rejected() -> None:
    handler = FollowUpHandler()

    try:
        handler.handle(
            message="   ",
            previous_message="open YouTube",
            intent=ConversationIntent.FOLLOW_UP,
        )
    except ValueError as exc:
        assert str(exc) == "Message cannot be empty."
    else:
        raise AssertionError("Expected ValueError for empty message")