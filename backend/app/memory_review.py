
from app.database import get_db_connection


async def review_memory_change(
    session_id: str,
    request_id: int,
    decision: str,
) -> dict:
    if decision not in ("approved", "rejected"):
        raise ValueError("Invalid review decision")

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    r.id,
                    r.memory_id,
                    r.status,
                    r.action,
                    r.proposed_content,
                    m.is_protected
                FROM memory_change_requests r
                JOIN long_term_memories m
                  ON m.id = r.memory_id
                WHERE r.id = %s
                  AND r.session_id = %s
                  AND m.session_id = %s
                FOR UPDATE OF r, m
                """,
                (request_id, session_id, session_id),
            )

            row = await cur.fetchone()

            if row is None:
                return {"status": "not_found"}

            (
                _,
                memory_id,
                status,
                action,
                proposed_content,
                is_protected,
            ) = row

            
            if decision == "approved":
                await cur.execute(
                    """
                    SELECT
                        r.original_content IS DISTINCT FROM m.content
                        OR r.original_updated_at IS DISTINCT FROM m.updated_at
                        OR r.original_importance IS DISTINCT FROM m.importance
                        OR r.original_category IS DISTINCT FROM m.category
                        OR r.original_is_protected IS DISTINCT FROM m.is_protected
                    FROM memory_change_requests r
                    JOIN long_term_memories m
                      ON m.id = r.memory_id
                     AND m.session_id = r.session_id
                    WHERE r.id = %s
                      AND r.session_id = %s
                    """,
                    (request_id, session_id),
                )

                snapshot_changed = (await cur.fetchone())[0]

                if snapshot_changed:
                    await cur.execute(
                        """
                        UPDATE memory_change_requests
                        SET status = 'conflicted',
                            conflict_detected_at = NOW()
                        WHERE id = %s
                          AND session_id = %s
                          AND status = 'pending'
                        """,
                        (request_id, session_id),
                    )

                    await conn.commit()

                    return {
                        "status": "conflict",
                        "reason": "memory_changed_since_request",
                        "request_id": request_id,
                    }


            if is_protected:
                return {
                    "status": "blocked",
                    "reason": "memory_protected",
                }

            if (
                decision == "approved"
                and action == "update"
                and (
                    proposed_content is None
                    or not proposed_content.strip()
                )
            ):
                return {
                    "status": "invalid_proposed_content",
                }

            await cur.execute(
                """
                UPDATE memory_change_requests
                SET status = %s,
                    reviewed_at = NOW(),
                    approved_content = CASE
                        WHEN %s = 'approved'
                             AND action = 'update'
                        THEN proposed_content
                        ELSE NULL
                    END
                WHERE id = %s
                  AND status = 'pending'
                RETURNING id
                """,
                (decision, decision, request_id),
            )

            updated = await cur.fetchone()

        await conn.commit()

    if updated is None:
        return {"status": "already_reviewed"}

    return {
        "status": decision,
        "request_id": request_id,
        "memory_id": memory_id,
        "change_applied": False,
    }
