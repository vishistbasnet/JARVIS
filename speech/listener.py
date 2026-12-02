"""
Speech-to-text listener for JARVIS.

Uses:
    - sounddevice for microphone recording
    - faster-whisper for speech recognition

This module is intentionally independent from the AI/LLM layer.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

from config import settings
from core.errors import SpeechError
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SpeechResult:
    """Result returned after speech recognition."""

    text: str
    duration: float


class SpeechListener:
    """
    Records audio from the default microphone and transcribes it
    using faster-whisper.
    """

    SAMPLE_RATE = 16_000
    CHANNELS = 1
    DTYPE = "float32"

    def __init__(
        self,
        model_size: str | None = None,
    ) -> None:
        self.model_size = model_size or settings.stt_model_size
        self._model: WhisperModel | None = None

    def load_model(self) -> None:
        """Load the Whisper model into memory."""

        if self._model is not None:
            return

        logger.info(
            "Loading Whisper model: %s",
            self.model_size,
        )

        self._model = WhisperModel(
            self.model_size,
            device="cpu",
            compute_type="int8",
        )

        logger.info("Whisper model loaded successfully.")

    def record(self, duration: float = 5.0, quiet: bool = False) -> np.ndarray:
        """
        Record audio from the default microphone.

        Args:
            duration: Recording duration in seconds.

        Returns:
            NumPy array containing mono float32 audio.
        """

        if duration <= 0:
            raise ValueError("Recording duration must be greater than 0.")

        (logger.debug if quiet else logger.info)(
            "Recording for %.1f seconds...", duration
        )

        try:
            audio = sd.rec(
                int(duration * self.SAMPLE_RATE),
                samplerate=self.SAMPLE_RATE,
                channels=self.CHANNELS,
                dtype=self.DTYPE,
            )

            sd.wait()

        except Exception as exc:
            logger.exception("Microphone recording failed.")
            raise SpeechError(
                f"Could not record from the microphone: {exc}"
            ) from exc

        # Convert from shape (samples, 1) to (samples,)
        return np.squeeze(audio)

    def record_until_silence(self, max_duration: float = 5.0) -> np.ndarray:
        """
        Record until the speaker stops talking (or max_duration passes).

        Returns as soon as speech has been heard and is followed by
        settings.stt_silence_seconds of quiet, so short commands do not
        wait for the full listen window.
        """

        block = int(0.1 * self.SAMPLE_RATE)
        max_blocks = max(1, int(max_duration / 0.1))
        silence_blocks = max(1, int(settings.stt_silence_seconds / 0.1))
        threshold = settings.stt_speech_threshold

        chunks: list[np.ndarray] = []
        heard_speech = False
        quiet_run = 0

        logger.info("Listening (up to %.1f seconds)...", max_duration)

        try:
            with sd.InputStream(
                samplerate=self.SAMPLE_RATE,
                channels=self.CHANNELS,
                dtype=self.DTYPE,
                blocksize=block,
            ) as stream:
                for _ in range(max_blocks):
                    data, _overflow = stream.read(block)
                    data = np.squeeze(data)
                    chunks.append(data)

                    loud = float(np.sqrt(np.mean(np.square(data)))) >= threshold

                    if loud:
                        heard_speech = True
                        quiet_run = 0
                    elif heard_speech:
                        quiet_run += 1
                        if quiet_run >= silence_blocks:
                            break

        except Exception as exc:
            logger.exception("Microphone recording failed.")
            raise SpeechError(
                f"Could not record from the microphone: {exc}"
            ) from exc

        if not chunks:
            return np.zeros(0, dtype=np.float32)

        return np.concatenate(chunks)

    @staticmethod
    def _has_speech(audio: np.ndarray) -> bool:
        """True if any 100 ms block is loud enough to be speech."""

        size = int(0.1 * SpeechListener.SAMPLE_RATE)

        if audio.size == 0:
            return False

        if audio.size < size:
            frames = audio.reshape(1, -1)
        else:
            frames = audio[: audio.size // size * size].reshape(-1, size)

        rms = np.sqrt(np.mean(np.square(frames), axis=1))
        return bool((rms >= settings.stt_speech_threshold).any())

    def transcribe(self, audio: np.ndarray, log_text: bool = True) -> str:
        """
        Convert recorded audio into text.

        Args:
            audio: Mono float32 audio samples.

        Returns:
            Recognized text.

        Raises:
            SpeechError: If the Whisper model cannot be loaded
                or transcription fails.
        """

        if audio.size == 0:
            return ""

        try:
            self.load_model()

            assert self._model is not None

            logger.info("Transcribing audio...")
            segments, _info = self._model.transcribe(
                audio,
                language="en",
                beam_size=settings.stt_beam_size,
                vad_filter=True,
                initial_prompt=settings.stt_initial_prompt or None,
            )

            text = " ".join(
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            ).strip()

        except Exception as exc:
            logger.exception(
                "Speech transcription failed."
            )
            raise SpeechError(
                f"Could not transcribe audio: {exc}"
            ) from exc

        if log_text:
            logger.info("Transcription complete: %s", text)
        else:
            # Used for wake-word checks: never log overheard speech.
            logger.debug("Transcription complete (%d characters).", len(text))

        return text

    def listen(self, duration: float = 5.0) -> SpeechResult:
        """
        Record and transcribe speech.

        This is the main method other parts of JARVIS will use later.
        """

        if settings.stt_endpointing and hasattr(sd, "InputStream"):
            audio = self.record_until_silence(duration)

            if not self._has_speech(audio):
                # Nothing but silence: skip Whisper entirely.
                return SpeechResult(text="", duration=duration)
        else:
            audio = self.record(duration)

        text = self.transcribe(audio)

        return SpeechResult(
            text=text,
            duration=duration,
        )