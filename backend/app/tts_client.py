"""HTTP client for the standalone TTS service."""

import httpx


class TtsHttpClientError(Exception):
    """Base error for TTS HTTP requests."""


class TtsHttpServiceUnavailable(TtsHttpClientError):
    """TTS service failed or is unreachable."""


class TtsHttpInvalidResponse(TtsHttpClientError):
    """TTS service returned an invalid audio response."""


class TtsHttpClient:
    def __init__(
        self,
        base_url: str = "http://host.docker.internal:18082",
        timeout_seconds: float = 90.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def synthesize(
        self,
        text: str,
        voice: str = "ko-KR-SunHiNeural",
    ) -> bytes:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("TTS text must not be empty")

        if not isinstance(voice, str) or not voice.strip():
            raise ValueError("TTS voice must not be empty")

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                trust_env=False,
            ) as client:
                response = await client.post(
                    f"{self.base_url}/tts/synthesize",
                    json={
                        "text": text,
                        "voice": voice,
                    },
                )

                response.raise_for_status()

                content_type = response.headers.get(
                    "content-type", ""
                )

                if not content_type.startswith("audio/mpeg"):
                    raise TtsHttpInvalidResponse(
                        "Unexpected TTS content type"
                    )

                audio = response.content

                if len(audio) < 1000:
                    raise TtsHttpInvalidResponse(
                        "TTS audio is empty or too small"
                    )

                is_id3 = audio.startswith(b"ID3")
                is_frame = (
                    len(audio) >= 2
                    and audio[0] == 0xFF
                    and (audio[1] & 0xE0) == 0xE0
                )

                if not (is_id3 or is_frame):
                    raise TtsHttpInvalidResponse(
                        "Invalid MP3 header"
                    )

                return audio

        except TtsHttpInvalidResponse:
            raise
        except httpx.HTTPError as exc:
            raise TtsHttpServiceUnavailable(
                "TTS HTTP request failed"
            ) from exc