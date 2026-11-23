from app.database import get_db_connection
from app.memory_job_fence import assert_memory_job_lease_in_transaction
IMPORTANT_THRESHOLD = 80

async def request_memory_change(session_id: str, memory_id: int, action: str, proposed_content: str | None=None, reason: str | None=None, expected_updated_at=None, *, job_id=None, job_attempts=None, job_locked_until=None) -> dict:
    if action not in ('update', 'delete'):
        raise ValueError('Invalid memory change action')
    if action == 'update' and (proposed_content is None or not proposed_content.strip()):
        raise ValueError('Update requires proposed content')
    if action == 'delete' and proposed_content is not None:
        raise ValueError('Delete must not include proposed content')
    if job_id is None:
        if job_attempts is not None or job_locked_until is not None:
            raise ValueError('Incomplete memory job fence context')
    elif job_attempts is None or job_locked_until is None:
        raise ValueError('Incomplete memory job fence context')
    async with await get_db_connection() as conn:
        if job_id is not None:
            await assert_memory_job_lease_in_transaction(conn=conn, job_id=job_id, expected_attempts=job_attempts, expected_locked_until=job_locked_until)
        async with conn.cursor() as cur:
            await cur.execute('\n                SELECT\n                    importance,\n                    is_protected,\n                    content,\n                    updated_at,\n                    category\n                FROM long_term_memories\n                WHERE id = %s\n                  AND session_id = %s\n                FOR UPDATE\n                ', (memory_id, session_id))
            memory = await cur.fetchone()
            if memory is None:
                return {'status': 'not_found'}
            importance, is_protected, original_content, original_updated_at, category = memory
            if expected_updated_at is not None and original_updated_at != expected_updated_at:
                return {'status': 'conflict', 'reason': 'memory_changed_during_restore'}
            if is_protected:
                return {'status': 'blocked', 'reason': 'memory_protected'}
            if importance < IMPORTANT_THRESHOLD:
                return {'status': 'allowed', 'reason': 'ordinary_memory'}
            await cur.execute('\n                INSERT INTO memory_change_requests (\n                    memory_id,\n                    session_id,\n                    action,\n                    proposed_content,\n                    reason,\n                    original_content,\n                    original_updated_at,\n                    original_importance,\n                    original_category,\n                    original_is_protected\n                )\n                VALUES (\n                    %s, %s, %s, %s, %s,\n                    %s, %s, %s, %s, %s\n                )\n                RETURNING id\n                ', (memory_id, session_id, action, proposed_content, reason, original_content, original_updated_at, importance, category, is_protected))
            request_id = (await cur.fetchone())[0]
        await conn.commit()
    return {'status': 'pending', 'request_id': request_id, 'reason': 'user_approval_required'}
