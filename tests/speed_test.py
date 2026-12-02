from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from core.assistant import Assistant
from speech.listener import SpeechListener


class FakeStream:
    """Yields 0.5s of speech, then silence, and counts blocks read."""

    def __init__(self, **kwargs):
        self.reads = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, frames):
        self.reads += 1
        level = 0.2 if self.reads <= 5 else 0.0
        return np.full((frames, 1), level, dtype="float32"), False


def test_recording_stops_shortly_after_speech_ends():
    streams = []

    def make(**kwargs):
        streams.append(FakeStream())
        return streams[-1]

    with patch("speech.listener.sd.InputStream", make, create=True):
        audio = SpeechListener().record_until_silence(max_duration=5.0)

    # 5 speech blocks + 8 quiet blocks, far less than the 50-block window.
    assert streams[0].reads == 13
    assert len(audio) == 13 * 1600


def test_fast_response_only_for_simple_successful_actions():
    assistant = Assistant.__new__(Assistant)
    check = lambda *a: assistant._can_use_fast_response(*a[1:])
    call = SimpleNamespace(name="app_launcher")
    ok = {"status": "success", "message": "Opening notepad."}

    assert check(None, call, ok)
    assert not check(None, SimpleNamespace(name="web_search"), ok)
    assert not check(None, call, {"status": "error", "message": "x"})
    assert not check(None, call, {"status": "success"})