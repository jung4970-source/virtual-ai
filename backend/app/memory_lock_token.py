import asyncio


class MemoryLockToken:
    """
    Internal ownership marker for a held memory session lock.

    This token is not a PostgreSQL lock by itself.
    The owning context manager must activate and invalidate it.
    """

    __slots__ = (
        "_session_id",
        "_owner_task",
        "_active",
    )

    def __init__(self, session_id: str):
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("Invalid session_id")

        self._session_id = session_id
        self._owner_task = asyncio.current_task()
        self._active = False

    @property
    def session_id(self):
        return self._session_id

    @property
    def active(self):
        return self._active

    def _activate(self):
        if self._active:
            raise RuntimeError("Lock token already active")

        if asyncio.current_task() is not self._owner_task:
            raise RuntimeError("Lock token owner mismatch")

        self._active = True

    def _invalidate(self):
        self._active = False

    def assert_valid(self, session_id: str):
        if not self._active:
            raise RuntimeError("Memory lock token is inactive")

        if session_id != self._session_id:
            raise RuntimeError("Memory lock session mismatch")

        if asyncio.current_task() is not self._owner_task:
            raise RuntimeError("Memory lock task mismatch")