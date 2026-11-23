"""Common text-to-speech interfaces."""

from dataclasses import dataclass
from typing import Protocol


class TextToSpeechError(Exception):
    """Base exception for speech synthesis."""


class InvalidSpeechTextError(TextToSpeechError):
    """Raised when synthesis text is invalid."""


class SpeechSynthesisUnavailable(TextToSpeechError):
    """Raised when the synthesis provider is unavailable."""


@dataclass(frozen=True)
class SpeechSynthesisResult:
    audio: bytes
    content_type: str
    voice: str
    text: str


class TextToSpeechEngine(Protocol):
    async def synthesize(
        self,
        text: str,
        voice: str | None = None,
    ) -> SpeechSynthesisResult:
        ...


def validate_speech_text(text: str) -> str:
    if not isinstance(text, str):
        raise InvalidSpeechTextError("Text must be a string")

    normalized = text.strip()

    if not normalized:
        raise InvalidSpeechTextError("Text must not be empty")

    if len(normalized) > 3000:
        raise InvalidSpeechTextError(
            "Text exceeds the 3000-character limit"
        )

    return normalized