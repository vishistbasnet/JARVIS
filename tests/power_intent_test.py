import pytest

from core.power_intent import detect_power_action


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Restart my computer.", "restart"),
        ("Really start my computer", "restart"),
        ("reboot the pc", "restart"),
        ("restart", "restart"),
        ("Shut down my PC", "shutdown"),
        ("So, down my PC.", "shutdown"),
        ("shutdown the computer", "shutdown"),
        ("turn off my laptop", "shutdown"),
        ("power off", "shutdown"),
        ("can you shut down my computer please", "shutdown"),
        ("put my computer to sleep", "sleep"),
        ("put my pc on sleep mode", "sleep"),
    ],
)
def test_power_commands_are_detected(text, expected):
    assert detect_power_action(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "don't shut down my computer",
        "cancel the restart of my pc",
        "how do I restart my computer",
        "what does shutdown do on a computer",
        "restart the app",
        "turn off the lights",
        "restart or shut down my computer",
        "lock my pc",
        "tell me a long story about how my computer would restart if it crashed",
        "",
    ],
)
def test_other_sentences_are_left_alone(text):
    assert detect_power_action(text) is None