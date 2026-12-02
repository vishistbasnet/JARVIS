import pytest

from core.confirmation import ConfirmationManager
from core.safety import SafetyManager


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes.", "yeah, go ahead", "yes please", "sure thing", "do it", "Confirmed!"],
)
def test_natural_confirmations_are_accepted(text):
    assert SafetyManager.is_confirmation(text)
    assert not SafetyManager.is_cancellation(text)


@pytest.mark.parametrize(
    "text",
    ["no", "No.", "nope", "cancel that", "stop", "don't", "do not do it", "don\u2019t do it"],
)
def test_natural_cancellations_are_accepted(text):
    assert SafetyManager.is_cancellation(text)
    assert not SafetyManager.is_confirmation(text)


@pytest.mark.parametrize(
    "text",
    ["no, don't do it", "no do it", "yes no wait", "yes, stop", "don't confirm", "do not go ahead"],
)
def test_mixed_responses_never_confirm(text):
    assert not SafetyManager.is_confirmation(text)


@pytest.mark.parametrize(
    "text", ["I know", "now", "yesterday", "surely", "maybe", "", "  "]
)
def test_words_inside_other_words_do_not_match(text):
    assert not SafetyManager.is_confirmation(text)
    assert not SafetyManager.is_cancellation(text)


@pytest.mark.parametrize("action", ["shutdown", "restart"])
def test_dont_do_it_cancels_pending_action(action):
    manager = ConfirmationManager()
    manager.request_confirmation(action)

    result = manager.process_response("no, don't do it")

    assert result["status"] == "cancelled"
    assert manager.pending_action is None


def test_old_hardcoded_shutdown_phrase_is_not_special():
    assert not SafetyManager.is_confirmation("i want to shut it down")