"""Speech-to-text input validation and engine interface."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


MAX_AUDIO_BYTES = 25 * 1024 * 1024

SUPPORTED_AUDIO_EXTENSIONS = frozenset({
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
    ".webm",
})


class SpeechToTextError(Exception):
    """Base exception for STT operations."""


class InvalidAudioError(SpeechToTextError):
    """Raised when supplied audio is invalid."""


class SpeechRecognitionUnavailable(SpeechToTextError):
    """Raised when no speech recognition engine is configured."""


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str | None = None
    duration_seconds: float | None = None


class SpeechToTextEngine(Protocol):
    async def transcribe(
        self,
        audio: bytes,
        filename: str,
        language: str | None = None,
    ) -> TranscriptionResult:
        ...


def validate_audio(
    audio: bytes,
    filename: str,
) -> str:
    """Validate audio payload and return normalized extension."""

    if not isinstance(audio, bytes):
        raise InvalidAudioError("Audio payload must be bytes")

    if not audio:
        raise InvalidAudioError("Audio payload is empty")

    if len(audio) > MAX_AUDIO_BYTES:
        raise InvalidAudioError("Audio payload exceeds 25 MiB")

    if not isinstance(filename, str) or not filename.strip():
        raise InvalidAudioError("Audio filename is required")

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_AUDIO_EXTENSIONS:
        raise InvalidAudioError(
            f"Unsupported audio extension: {extension or 'none'}"
        )

    return extension


class UnconfiguredSpeechToTextEngine:
    """Placeholder engine until an STT backend is installed."""

    async def transcribe(
        self,
        audio: bytes,
        filename: str,
        language: str | None = None,
    ) -> TranscriptionResult:
        validate_audio(audio, filename)
        raise SpeechRecognitionUnavailable(
            "Speech recognition engine is not configured"
        )