"""Standalone STT HTTP service."""

import os

from fastapi import FastAPI

from app.stt_api import configure_stt_engine, router
from app.whisper_stt import FasterWhisperEngine

app = FastAPI(
    title="Virtual AI STT",
    version="0.1.0",
)

engine = FasterWhisperEngine(
    model_size=os.environ["STT_MODEL_PATH"],
    device="cpu",
    compute_type="int8",
)

configure_stt_engine(engine)
app.include_router(router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "virtual-ai-stt",
    }