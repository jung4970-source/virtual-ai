from app.database import get_db_connection
from app.memory_approval import request_memory_change


async def request_memory_restore(
    session_id: str,
    history_id: int,
):
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    h.memory_id,
                    h.previous_content,
                    m.id,
                    m.is_protected,
                    m.updated_at
                FROM memory_change_history h
                JOIN memory_change_requests r
                    ON r.id = h.request_id
                JOIN long_term_memories m
                    ON m.id = h.memory_id
                WHERE h.id = %s
                  AND h.session_id = %s
                  AND r.session_id = %s
                  AND m.session_id = %s
                """,
                (history_id, session_id, session_id, session_id),
            )

            row = await cur.fetchone()

    if row is None:
        return {
            "status": "history_not_found",
            "history_id": history_id,
        }

    memory_id, previous_content, _, is_protected, expected_updated_at = row

    if is_protected:
        return {
            "status": "blocked",
            "reason": "protected_memory",
            "memory_id": memory_id,
        }

    result = await request_memory_change(
        session_id=session_id,
        memory_id=memory_id,
        action="update",
        proposed_content=previous_content,
        reason=f"Restore memory from history_id={history_id}",
        expected_updated_at=expected_updated_at,
    )

    return {
        **result,
        "history_id": history_id,
        "memory_id": memory_id,
    }
