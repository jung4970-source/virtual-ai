from app.memory_apply import apply_approved_memory_change
from app.memory_session_lock import memory_session_lock


async def apply_approved_memory_change_serialized(
    session_id: str,
    request_id: int,
) -> dict:
    """
    Apply an approved memory change while holding the
    same session-level advisory lock used by the
    serialized memory extraction service.

    The original apply function retains responsibility
    for snapshot checks, row locks, audit history,
    and atomic database updates.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Invalid session_id")

    if isinstance(request_id, bool) or not isinstance(request_id, int):
        raise ValueError("Invalid request_id")

    if request_id <= 0:
        raise ValueError("Invalid request_id")

    async with memory_session_lock(session_id) as token:
        token.assert_valid(session_id)

        result = await apply_approved_memory_change(
            session_id=session_id,
            request_id=request_id,
        )

        token.assert_valid(session_id)

        return result