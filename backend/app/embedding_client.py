import os
import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "qwen3-embedding:0.6b")


async def generate_embedding(text: str) -> list[float]:
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBEDDING_MODEL, "input": text},
        )
        response.raise_for_status()
        embedding = response.json()["embeddings"][0]
        if len(embedding) != 1024:
            raise ValueError(f"Expected 1024 dimensions, got {len(embedding)}")
        return embedding
