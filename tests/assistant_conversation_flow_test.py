from core.assistant import Assistant
from core.intent import ConversationIntent


def create_test_assistant() -> Assistant:
    """
    Create an Assistant instance without running its expensive
    production initialization.
    """

    assistant = Assistant.__new__(Assistant)

    from core.context import ContextManager
    from core.intent_detector import IntentDetector
    from core.follow_up import FollowUpHandler
    from core.correction import CorrectionHandler
    from core.cancellation import CancellationHandler

    assistant.context = ContextManager(max_messages=10)
    assistant.intent_detector = IntentDetector()
    assistant.follow_up_handler = FollowUpHandler()
    assistant.correction_handler = CorrectionHandler()
    assistant.cancellation_handler = CancellationHandler()

    return assistant


def test_normal_message_passes_through() -> None:
    assistant = create_test_assistant()

    message, intent, cancelled = assistant._prepare_conversation_message(
        "What is the weather today?"
    )

    assert message == "What is the weather today?"
    assert intent == ConversationIntent.NORMAL
    assert cancelled is False


def test_follow_up_uses_previous_user_message() -> None:
    assistant = create_test_assistant()

    assistant.context.add_user_message("Open YouTube")

    message, intent, cancelled = assistant._prepare_conversation_message(
        "also open Gmail"
    )

    assert intent == ConversationIntent.FOLLOW_UP
    assert cancelled is False
    assert "Open YouTube" in message
    assert "also open Gmail" in message


def test_correction_preserves_corrected_message() -> None:
    assistant = create_test_assistant()

    assistant.context.add_user_message("Open Gmail")

    message, intent, cancelled = assistant._prepare_conversation_message(
        "No, I meant YouTube"
    )

    assert intent == ConversationIntent.CORRECTION
    assert cancelled is False
    assert message == "No, I meant YouTube"


def test_cancellation_stops_current_flow() -> None:
    assistant = create_test_assistant()

    message, intent, cancelled = assistant._prepare_conversation_message(
        "cancel that"
    )

    assert intent == ConversationIntent.CANCELLATION
    assert cancelled is True
    assert message == "The current request has been cancelled."


def test_follow_up_without_history_does_not_fake_context() -> None:
    assistant = create_test_assistant()

    message, intent, cancelled = assistant._prepare_conversation_message(
        "also open Gmail"
    )

    assert intent == ConversationIntent.NORMAL
    assert cancelled is False
    assert message == "also open Gmail"

def test_cancellation_does_not_require_llm_or_tools() -> None:
    assistant = create_test_assistant()

    message, intent, cancelled = assistant._prepare_conversation_message(
        "never mind"
    )

    assert intent == ConversationIntent.CANCELLATION
    assert cancelled is True
    assert message == "The current request has been cancelled."