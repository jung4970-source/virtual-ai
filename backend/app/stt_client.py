"""HTTP client for the standalone speech-to-text service."""

import httpx

from app.speech_to_text import (
    InvalidAudioError,
    SpeechRecognitionUnavailable,
    SpeechToTextError,
    TranscriptionResult,
    validate_audio,
)


class SttHttpClient:
    def __init__(
        self,
        base_url: str = "http://host.docker.internal:18081",
        timeout_seconds: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def transcribe(
        self,
        audio: bytes,
        filename: str,
        language: str | None = "ko",
    ) -> TranscriptionResult:
        validate_audio(audio, filename)

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                trust_env=False,
            ) as client:
                response = await client.post(
                    f"{self.base_url}/stt/transcribe",
                    files={
                        "file": (
                            filename,
                            audio,
                            "application/octet-stream",
                        )
                    },
                    data={"language": language or ""},
                )

        except (httpx.TimeoutException, httpx.RequestError) as exc:
            raise SpeechRecognitionUnavailable(
                "STT service is unavailable"
            ) from exc

        if response.status_code == 400:
            raise InvalidAudioError("STT service rejected audio")

        if response.status_code != 200:
            raise SpeechToTextError(
                f"STT service returned HTTP {response.status_code}"
            )

        try:
            payload = response.json()

            text = payload["text"]
            detected_language = payload.get("language")
            duration = payload.get("duration_seconds")

            if not isinstance(text, str):
                raise ValueError("Invalid STT text")

            if not text.strip():
                raise ValueError("Empty STT text")

            return TranscriptionResult(
                text=text,
                language=detected_language,
                duration_seconds=duration,
            )

        except (ValueError, KeyError, TypeError) as exc:
            raise SpeechToTextError(
                "Invalid STT service response"
            ) from exc