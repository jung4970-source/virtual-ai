"""Reusable STT -> LLM -> TTS voice pipeline."""

from dataclasses import dataclass
from typing import Protocol
import time

from app.voice_chat import VoiceChatBridge


class TtsClient(Protocol):
    async def synthesize(
        self,
        text: str,
        voice: str,
    ) -> bytes:
        ...


@dataclass(frozen=True)
class VoicePipelineResult:
    transcription: str
    reply: str
    audio: bytes
    session_id: str
    stt_llm_seconds: float
    tts_seconds: float
    total_seconds: float


class VoicePipeline:
    def __init__(
        self,
        voice_chat: VoiceChatBridge,
        tts_client: TtsClient,
        default_voice: str = "ko-KR-SunHiNeural",
    ):
        self.voice_chat = voice_chat
        self.tts_client = tts_client
        self.default_voice = default_voice

    async def process(
        self,
        audio: bytes,
        filename: str,
        session_id: str,
        language: str = "ko",
        voice: str | None = None,
    ) -> VoicePipelineResult:
        started = time.perf_counter()

        chat_result = await self.voice_chat.process(
            audio=audio,
            filename=filename,
            session_id=session_id,
            language=language,
        )

        chat_finished = time.perf_counter()

        selected_voice = voice or self.default_voice

        speech = await self.tts_client.synthesize(
            text=chat_result.reply,
            voice=selected_voice,
        )

        if not isinstance(speech, bytes) or not speech:
            raise ValueError("TTS returned empty audio")

        finished = time.perf_counter()

        return VoicePipelineResult(
            transcription=chat_result.transcription.text,
            reply=chat_result.reply,
            audio=speech,
            session_id=chat_result.session_id,
            stt_llm_seconds=round(
                chat_finished - started, 3
            ),
            tts_seconds=round(
                finished - chat_finished, 3
            ),
            total_seconds=round(
                finished - started, 3
            ),
        )