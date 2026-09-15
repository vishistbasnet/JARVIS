from core.intent import ConversationIntent


def test_conversation_intents_exist() -> None:
    assert ConversationIntent.NORMAL.value == "normal"
    assert ConversationIntent.FOLLOW_UP.value == "follow_up"
    assert ConversationIntent.CORRECTION.value == "correction"
    assert ConversationIntent.CONFIRMATION.value == "confirmation"
    assert ConversationIntent.CANCELLATION.value == "cancellation"
    assert ConversationIntent.REPEAT.value == "repeat"


def test_conversation_intent_is_string_compatible() -> None:
    assert isinstance(ConversationIntent.NORMAL, str)
    assert ConversationIntent.FOLLOW_UP == "follow_up"