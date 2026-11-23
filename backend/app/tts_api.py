"""HTTP API for speech synthesis."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.text_to_speech import (
    InvalidSpeechTextError,
    SpeechSynthesisUnavailable,
    TextToSpeechEngine,
)


class SynthesisRequest(BaseModel):
    text: str
    voice: str | None = None


router = APIRouter(prefix="/tts", tags=["text-to-speech"])

_engine: TextToSpeechEngine | None = None


def configure_tts_engine(engine: TextToSpeechEngine) -> None:
    global _engine
    _engine = engine


@router.post("/synthesize")
async def synthesize(request: SynthesisRequest):
    if _engine is None:
        raise HTTPException(
            status_code=503,
            detail="TTS engine is not configured",
        )

    try:
        result = await _engine.synthesize(
            text=request.text,
            voice=request.voice,
        )

    except InvalidSpeechTextError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except SpeechSynthesisUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="Speech synthesis is unavailable",
        ) from exc

    return Response(
        content=result.audio,
        media_type=result.content_type,
        headers={
            "X-TTS-Voice": result.voice,
        },
    )