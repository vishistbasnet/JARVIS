from core.intent import ConversationIntent
from core.intent_detector import IntentDetector


def test_detect_normal_intent() -> None:
    detector = IntentDetector()

    assert detector.detect("What is the weather today?") == ConversationIntent.NORMAL


def test_detect_cancellation() -> None:
    detector = IntentDetector()

    assert detector.detect("cancel that") == ConversationIntent.CANCELLATION


def test_detect_correction() -> None:
    detector = IntentDetector()

    assert detector.detect("I meant tomorrow") == ConversationIntent.CORRECTION


def test_detect_confirmation() -> None:
    detector = IntentDetector()

    assert detector.detect("yes") == ConversationIntent.CONFIRMATION


def test_detect_repeat() -> None:
    detector = IntentDetector()

    assert detector.detect("say that again") == ConversationIntent.REPEAT


def test_detect_follow_up() -> None:
    detector = IntentDetector()

    assert detector.detect("also open YouTube") == ConversationIntent.FOLLOW_UP


def test_empty_text_is_normal() -> None:
    detector = IntentDetector()

    assert detector.detect("") == ConversationIntent.NORMAL