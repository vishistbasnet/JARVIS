from types import SimpleNamespace
from unittest.mock import Mock

from core.assistant import Assistant
from core.intent import ConversationIntent


def create_test_assistant() -> Assistant:
    """Create an Assistant with external services replaced by mocks."""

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

    assistant.listener = Mock()
    assistant.llm = Mock()
    assistant.tool_caller = Mock()
    assistant.speaker = Mock()

    assistant.memory = Mock()
    assistant.memory.build_context.return_value = ""
    assistant.memory.remember_from_message.return_value = None

    assistant.memory_extractor = Mock()
    assistant.confirmation = Mock()
    assistant.planner = Mock()
    assistant.plan_validator = Mock()
    assistant.task_executor = Mock()

    return assistant


def speech_result(text: str) -> SimpleNamespace:
    """Create a minimal speech-recognition result."""

    return SimpleNamespace(text=text)


def test_normal_request_reaches_llm() -> None:
    assistant = create_test_assistant()

    assistant.listener.listen.return_value = speech_result(
        "What is the weather today?"
    )

    assistant.tool_caller.request_tool_call.return_value = (
        "normal response",
        None,
    )

    assistant.llm.chat.return_value = "The weather is clear."

    response = assistant.process_once()

    assert response == "The weather is clear."

    assistant.llm.chat.assert_called_once()

    call_args = assistant.llm.chat.call_args
    assert call_args.args[0] == "What is the weather today?"


def test_follow_up_reaches_llm_with_previous_context() -> None:
    assistant = create_test_assistant()

    assistant.context.add_user_message("Open YouTube")

    assistant.listener.listen.return_value = speech_result(
        "also open Gmail"
    )

    assistant.tool_caller.request_tool_call.return_value = (
        "normal response",
        None,
    )

    assistant.llm.chat.return_value = "Opening Gmail."

    response = assistant.process_once()

    assert response == "Opening Gmail."

    assistant.llm.chat.assert_called_once()

    call_args = assistant.llm.chat.call_args
    processing_message = call_args.args[0]

    assert "Open YouTube" in processing_message
    assert "also open Gmail" in processing_message


def test_correction_reaches_llm_with_corrected_request() -> None:
    assistant = create_test_assistant()

    assistant.context.add_user_message("Open Gmail")

    assistant.listener.listen.return_value = speech_result(
        "No, I meant YouTube"
    )

    assistant.tool_caller.request_tool_call.return_value = (
        "normal response",
        None,
    )

    assistant.llm.chat.return_value = "Opening YouTube."

    response = assistant.process_once()

    assert response == "Opening YouTube."

    assistant.llm.chat.assert_called_once()

    call_args = assistant.llm.chat.call_args
    processing_message = call_args.args[0]

    assert processing_message == "No, I meant YouTube"


def test_cancellation_does_not_call_llm_or_tools() -> None:
    assistant = create_test_assistant()

    assistant.listener.listen.return_value = speech_result(
        "cancel that"
    )

    response = assistant.process_once()

    assert response == "The current request has been cancelled."

    assistant.tool_caller.request_tool_call.assert_not_called()
    assistant.llm.chat.assert_not_called()


def test_raw_user_messages_are_preserved_in_context() -> None:
    assistant = create_test_assistant()

    assistant.listener.listen.return_value = speech_result(
        "also open Gmail"
    )

    assistant.context.add_user_message("Open YouTube")

    assistant.tool_caller.request_tool_call.return_value = (
        "normal response",
        None,
    )

    assistant.llm.chat.return_value = "Opening Gmail."

    assistant.process_once()

    messages = assistant.context.get_messages()

    user_messages = [
        message.content
        for message in messages
        if message.role == "user"
    ]

    assert user_messages == [
        "Open YouTube",
        "also open Gmail",
    ]


def test_cancellation_is_recorded_in_context() -> None:
    assistant = create_test_assistant()

    assistant.listener.listen.return_value = speech_result(
        "never mind"
    )

    assistant.process_once()

    messages = assistant.context.get_messages()

    assert messages[0].role == "user"
    assert messages[0].content == "never mind"

    assert messages[1].role == "assistant"
    assert messages[1].content == (
        "The current request has been cancelled."
    )