"""Admin browser login API.

This router is not mounted automatically.
Requires a separate admin login password.
"""

import hmac
import os
import threading
import time
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .admin_session import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    admin_sessions,
)


router = APIRouter(prefix="/api/admin/session", tags=["admin-session"])

MAX_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 900

_attempts = defaultdict(list)
_attempts_lock = threading.Lock()


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=1024)


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    expected = os.environ.get("VIRTUAL_AI_ADMIN_ALLOWED_ORIGIN", "").strip()

    if not expected or not origin or not any(
        hmac.compare_digest(origin, allowed.strip())
        for allowed in expected.split(",")
        if allowed.strip()
    ):
        raise HTTPException(status_code=403, detail="Origin not allowed")


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()

    with _attempts_lock:
        recent = [
            timestamp
            for timestamp in _attempts[client_ip]
            if now - timestamp < ATTEMPT_WINDOW_SECONDS
        ]

        if len(recent) >= MAX_ATTEMPTS:
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts",
            )

        recent.append(now)
        _attempts[client_ip] = recent


def _clear_attempts(client_ip: str) -> None:
    with _attempts_lock:
        _attempts.pop(client_ip, None)


def _cookie_secure() -> bool:
    return os.environ.get(
        "VIRTUAL_AI_ADMIN_COOKIE_SECURE", "true"
    ).lower() != "false"


@router.post("/login")
async def admin_login(
    body: LoginRequest,
    request: Request,
    response: Response,
):
    _check_origin(request)

    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    expected = os.environ.get(
        "VIRTUAL_AI_ADMIN_LOGIN_PASSWORD", ""
    )

    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Admin login is not configured",
        )

    if not hmac.compare_digest(
        body.password.encode("utf-8"),
        expected.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
        )

    _clear_attempts(client_ip)

    token = admin_sessions.create()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=_cookie_secure(),
        samesite="strict",
        path="/api/admin",
    )

    response.headers["Cache-Control"] = "no-store"

    return {"authenticated": True}


@router.get("/status")
async def admin_status(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"

    token = request.cookies.get(SESSION_COOKIE_NAME)

    return {
        "authenticated": admin_sessions.validate(token),
    }


@router.post("/logout")
async def admin_logout(request: Request, response: Response):
    _check_origin(request)

    token = request.cookies.get(SESSION_COOKIE_NAME)
    admin_sessions.revoke(token)

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/api/admin",
        secure=_cookie_secure(),
        httponly=True,
        samesite="strict",
    )

    response.headers["Cache-Control"] = "no-store"

    return {"authenticated": False}