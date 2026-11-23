"""Edge TTS implementation of the common speech interface."""

import edge_tts

from app.text_to_speech import (
    InvalidSpeechTextError,
    SpeechSynthesisResult,
    SpeechSynthesisUnavailable,
    validate_speech_text,
)


class EdgeTtsEngine:
    def __init__(
        self,
        default_voice: str = "ko-KR-SunHiNeural",
        rate: str = "+0%",
        pitch: str = "+0Hz",
    ):
        self.default_voice = default_voice
        self.rate = rate
        self.pitch = pitch

    async def synthesize(
        self,
        text: str,
        voice: str | None = None,
    ) -> SpeechSynthesisResult:
        normalized = validate_speech_text(text)
        selected_voice = voice or self.default_voice

        if not isinstance(selected_voice, str):
            raise InvalidSpeechTextError("Invalid voice")

        if not selected_voice.strip():
            raise InvalidSpeechTextError("Voice must not be empty")

        try:
            communicate = edge_tts.Communicate(
                text=normalized,
                voice=selected_voice,
                rate=self.rate,
                pitch=self.pitch,
            )

            chunks = []

            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])

            audio = b"".join(chunks)

            if not audio:
                raise SpeechSynthesisUnavailable(
                    "TTS provider returned empty audio"
                )

            return SpeechSynthesisResult(
                audio=audio,
                content_type="audio/mpeg",
                voice=selected_voice,
                text=normalized,
            )

        except InvalidSpeechTextError:
            raise
        except SpeechSynthesisUnavailable:
            raise
        except Exception as exc:
            raise SpeechSynthesisUnavailable(
                "Edge TTS synthesis failed"
            ) from exc