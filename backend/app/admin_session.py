"""Server-side admin session storage.

This module does not expose admin API keys to browser clients.
Sessions are stored in process memory and are lost on restart.
"""

import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional


SESSION_TTL_SECONDS = 3600
SESSION_COOKIE_NAME = "virtual_ai_admin_session"


@dataclass
class AdminSession:
    created_at: float
    expires_at: float


class AdminSessionStore:
    def __init__(self) -> None:
        self._sessions: Dict[str, AdminSession] = {}
        self._lock = threading.Lock()

    def create(self) -> str:
        token = secrets.token_urlsafe(48)
        now = time.time()

        with self._lock:
            self._cleanup_locked(now)
            self._sessions[token] = AdminSession(
                created_at=now,
                expires_at=now + SESSION_TTL_SECONDS,
            )

        return token

    def validate(self, token: Optional[str]) -> bool:
        if not token:
            return False

        now = time.time()

        with self._lock:
            self._cleanup_locked(now)

            for stored_token in self._sessions:
                if hmac.compare_digest(stored_token, token):
                    return True

        return False

    def revoke(self, token: Optional[str]) -> None:
        if not token:
            return

        with self._lock:
            for stored_token in list(self._sessions):
                if hmac.compare_digest(stored_token, token):
                    del self._sessions[stored_token]
                    break

    def _cleanup_locked(self, now: float) -> None:
        expired = [
            token
            for token, session in self._sessions.items()
            if session.expires_at <= now
        ]

        for token in expired:
            del self._sessions[token]


admin_sessions = AdminSessionStore()