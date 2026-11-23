from psycopg.errors import UniqueViolation
from app.database import get_db_connection
from app.memory_approval import request_memory_change

async def find_active_memory_change_request(session_id: str, memory_id: int) -> dict | None:
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("\n                SELECT id, status\n                FROM memory_change_requests\n                WHERE session_id = %s\n                  AND memory_id = %s\n                  AND status IN ('pending', 'approved')\n                ORDER BY id\n                LIMIT 1\n                ", (session_id, memory_id))
            row = await cur.fetchone()
    if row is None:
        return None
    return {'request_id': row[0], 'current_status': row[1]}

async def request_memory_change_safely(session_id: str, memory_id: int, action: str, proposed_content: str | None=None, reason: str | None=None, expected_updated_at=None, *, job_id=None, job_attempts=None, job_locked_until=None) -> dict:
    """
    Prevent duplicate active memory change requests.

    Requires a unique partial index on
    (session_id, memory_id) for pending/approved requests.
    """
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError('Invalid session_id')
    if not isinstance(memory_id, int) or isinstance(memory_id, bool):
        raise ValueError('Invalid memory_id')
    if memory_id <= 0:
        raise ValueError('Invalid memory_id')
    if action not in ('update', 'delete'):
        raise ValueError('Invalid action')
    if action == 'update' and (not isinstance(proposed_content, str) or not proposed_content.strip()):
        raise ValueError('Invalid proposed_content')
    if action == 'delete' and proposed_content is not None:
        raise ValueError('Delete must not include proposed_content')
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute('\n                SELECT importance, is_protected, updated_at\n                FROM long_term_memories\n                WHERE id = %s\n                  AND session_id = %s\n                ', (memory_id, session_id))
            memory = await cur.fetchone()
    if memory is None:
        return {'status': 'not_found'}
    importance, is_protected, updated_at = memory
    if expected_updated_at is not None and updated_at != expected_updated_at:
        return {'status': 'conflict', 'reason': 'memory_changed_during_restore'}
    if is_protected:
        return {'status': 'blocked', 'reason': 'memory_protected'}
    if importance < 80:
        return await request_memory_change(session_id=session_id, memory_id=memory_id, action=action, proposed_content=proposed_content, reason=reason, expected_updated_at=expected_updated_at, job_id=job_id, job_attempts=job_attempts, job_locked_until=job_locked_until)
    existing = await find_active_memory_change_request(session_id=session_id, memory_id=memory_id)
    if existing is not None:
        return {'status': 'already_pending', **existing}
    try:
        return await request_memory_change(session_id=session_id, memory_id=memory_id, action=action, proposed_content=proposed_content, reason=reason, expected_updated_at=expected_updated_at, job_id=job_id, job_attempts=job_attempts, job_locked_until=job_locked_until)
    except UniqueViolation:
        existing = await find_active_memory_change_request(session_id=session_id, memory_id=memory_id)
        if existing is None:
            raise
        return {'status': 'already_pending', **existing}
