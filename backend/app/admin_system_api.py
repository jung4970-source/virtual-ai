"""Read-only system status API for authenticated browser admins."""

from app.admin_database_status import check_admin_database_status
import asyncio
import os
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from .admin_session import SESSION_COOKIE_NAME, admin_sessions


router = APIRouter(
    prefix="/api/admin/system",
    tags=["admin-system"],
)


def require_admin_session(request: Request) -> None:
    token = request.cookies.get(SESSION_COOKIE_NAME)

    if not admin_sessions.validate(token):
        raise HTTPException(
            status_code=401,
            detail="Admin session required",
        )


def _service_url(name: str, default: str) -> str:
    value = os.environ.get(name, default).strip()
    parsed = urlsplit(value)

    if (
        parsed.scheme != "http"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
        or parsed.query
    ):
        raise ValueError("Invalid service URL")

    return value


async def _check_service(
    client: httpx.AsyncClient,
    url: str,
) -> str:
    try:
        response = await client.get(url)
        return "online" if response.status_code == 200 else "offline"
    except (httpx.HTTPError, ValueError):
        return "offline"


@router.get("/status", dependencies=[Depends(require_admin_session)])
async def system_status():
    targets = {
        "backend": (
            "VIRTUAL_AI_STATUS_BACKEND_URL",
            "http://host.docker.internal:8000/health",
        ),
        "tts": (
            "VIRTUAL_AI_STATUS_TTS_URL",
            "http://host.docker.internal:18082/health",
        ),
        "live2d": (
            "VIRTUAL_AI_STATUS_LIVE2D_URL",
            "http://host.docker.internal:5966/",
        ),
    }

    async with httpx.AsyncClient(
        timeout=3.0,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        names = list(targets.keys())
        checks = []

        for name in names:
            env_name, default_url = targets[name]

            try:
                url = _service_url(env_name, default_url)
                checks.append(_check_service(client, url))
            except ValueError:
                checks.append(asyncio.sleep(0, result="offline"))

        results = await asyncio.gather(*checks)

    return {
        "services": dict(zip(names, results)),
        "database": await check_admin_database_status(),
    }