"""Bridge speech recognition to the existing chat API contract."""

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.speech_to_text import TranscriptionResult


@dataclass(frozen=True)
class VoiceChatResult:
    transcription: TranscriptionResult
    reply: str
    session_id: str


class ChatClient(Protocol):
    async def send_message(
        self,
        message: str,
        session_id: str,
    ) -> str:
        ...


class HttpChatClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def send_message(
        self,
        message: str,
        session_id: str,
    ) -> str:
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            trust_env=False,
        ) as client:
            response = await client.post(
                f"{self.base_url}/chat",
                json={
                    "message": message,
                    "session_id": session_id,
                },
            )

            response.raise_for_status()
            payload = response.json()

        reply = payload.get("reply")

        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Invalid chat API reply")

        return reply


class VoiceChatBridge:
    def __init__(
        self,
        stt_client,
        chat_client: ChatClient,
    ):
        self.stt_client = stt_client
        self.chat_client = chat_client

    async def process(
        self,
        audio: bytes,
        filename: str,
        session_id: str,
        language: str = "ko",
    ) -> VoiceChatResult:
        if not session_id.strip():
            raise ValueError("session_id must not be empty")

        transcription = await self.stt_client.transcribe(
            audio=audio,
            filename=filename,
            language=language,
        )

        if not transcription.text.strip():
            raise ValueError("STT returned empty text")

        reply = await self.chat_client.send_message(
            message=transcription.text,
            session_id=session_id,
        )

        return VoiceChatResult(
            transcription=transcription,
            reply=reply,
            session_id=session_id,
        )