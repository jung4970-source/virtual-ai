"""Standalone TTS service application."""

from fastapi import FastAPI

from app.edge_tts_engine import EdgeTtsEngine
from app.tts_api import configure_tts_engine, router


app = FastAPI(
    title="Virtual AI TTS",
    version="0.1.0",
)

configure_tts_engine(EdgeTtsEngine())

app.include_router(router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "virtual-ai-tts",
    }