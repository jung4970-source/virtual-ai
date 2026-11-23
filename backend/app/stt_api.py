"""Speech-to-text API router.

The router is independent from the production application.
Call configure_stt_engine() during isolated STT service startup.
"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.speech_to_text import (
    InvalidAudioError,
    SpeechRecognitionUnavailable,
    SpeechToTextError,
    UnconfiguredSpeechToTextEngine,
)

router = APIRouter(prefix="/stt", tags=["speech-to-text"])

_engine = UnconfiguredSpeechToTextEngine()


def configure_stt_engine(engine):
    global _engine
    _engine = engine


@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = Form("ko"),
):
    try:
        audio = await file.read(25 * 1024 * 1024 + 1)

        result = await _engine.transcribe(
            audio=audio,
            filename=file.filename or "",
            language=language,
        )

        return {
            "text": result.text,
            "language": result.language,
            "duration_seconds": result.duration_seconds,
        }

    except InvalidAudioError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except SpeechRecognitionUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except SpeechToTextError as exc:
        raise HTTPException(
            status_code=500,
            detail="Speech recognition failed",
        ) from exc

    finally:
        await file.close()