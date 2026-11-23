"""CPU-first speech recognition using faster-whisper."""

import asyncio
import io
import logging
import wave
from functools import partial
from pathlib import Path

import numpy as np

from app.speech_to_text import (
    SpeechToTextError,
    TranscriptionResult,
    validate_audio,
)

logger = logging.getLogger(__name__)


def decode_pcm_wav(audio: bytes) -> np.ndarray:
    """Decode 16-bit mono 16 kHz PCM WAV without PyAV."""
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            if wav.getnchannels() != 1:
                raise ValueError("Expected mono WAV")
            if wav.getframerate() != 16000:
                raise ValueError("Expected 16000 Hz WAV")
            if wav.getsampwidth() != 2:
                raise ValueError("Expected 16-bit PCM WAV")
            if wav.getcomptype() != "NONE":
                raise ValueError("Expected uncompressed PCM WAV")

            pcm = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise SpeechToTextError("Invalid PCM WAV") from exc

    if not pcm:
        raise SpeechToTextError("Empty PCM WAV")

    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


class FasterWhisperEngine:
    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._model_lock = asyncio.Lock()
        self._transcription_lock = asyncio.Lock()

    async def _get_model(self):
        if self._model is not None:
            return self._model

        async with self._model_lock:
            if self._model is not None:
                return self._model

            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise SpeechToTextError(
                    "faster-whisper is not installed"
                ) from exc

            loop = asyncio.get_running_loop()

            model = await loop.run_in_executor(
                None,
                partial(
                    WhisperModel,
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                ),
            )

            self._model = model
            logger.info(
                "Whisper STT model loaded: model=%s device=%s",
                self.model_size,
                self.device,
            )

            return model

    def _transcribe_sync(
        self,
        model,
        audio: bytes,
        filename: str,
        language: str | None,
    ):
        if Path(filename).suffix.lower() == ".wav":
            input_audio = decode_pcm_wav(audio)
        else:
            input_audio = io.BytesIO(audio)

        segments, info = model.transcribe(
            input_audio,
            language=language,
            beam_size=5,
            vad_filter=True,
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
            if segment.text.strip()
        ).strip()

        return TranscriptionResult(
            text=text,
            language=getattr(info, "language", None),
            duration_seconds=getattr(info, "duration", None),
        )

    async def transcribe(
        self,
        audio: bytes,
        filename: str,
        language: str | None = "ko",
    ):
        validate_audio(audio, filename)

        async with self._transcription_lock:
            model = await self._get_model()
            loop = asyncio.get_running_loop()

            try:
                return await loop.run_in_executor(
                    None,
                    partial(
                        self._transcribe_sync,
                        model,
                        audio,
                        filename,
                        language,
                    ),
                )
            except Exception as exc:
                logger.exception("Whisper transcription failed")
                raise SpeechToTextError(
                    "Speech recognition failed"
                ) from exc