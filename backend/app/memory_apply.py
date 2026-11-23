
from app.database import get_db_connection
from app.embedding_client import generate_embedding


async def apply_approved_memory_change(
    session_id: str,
    request_id: int,
) -> dict:
    # Phase 1: Read approved request.
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT action, proposed_content, approved_content, status
                FROM memory_change_requests
                WHERE id = %s
                  AND session_id = %s
                """,
                (request_id, session_id),
            )
            request = await cur.fetchone()

    if request is None:
        return {"status": "not_approved_or_not_found"}

    action, proposed_content, approved_snapshot, status = request

    if status != "approved":
        return {
            "status": "already_processed",
            "current_status": status,
        }

    if action != "update":
        return {
            "status": "unsupported_action",
            "action": action,
        }

    if not proposed_content or not proposed_content.strip():
        return {"status": "invalid_proposed_content"}

    if approved_snapshot is None:
        return {
            "status": "missing_approved_content",
        }

    
    if approved_snapshot != proposed_content:
        async with await get_db_connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE memory_change_requests
                    SET status = 'conflicted',
                        conflict_detected_at = NOW()
                    WHERE id = %s
                      AND session_id = %s
                      AND status = 'approved'
                      AND proposed_content IS DISTINCT FROM approved_content
                    RETURNING id
                    """,
                    (request_id, session_id),
                )
                updated = await cur.fetchone()
            await conn.commit()

        if updated is None:
            return {"status": "state_changed_retry_required"}

        return {
            "status": "conflict",
            "reason": "approved_content_changed",
            "request_id": request_id,
        }


    # Generate embedding before opening write transaction.
    embedding = await generate_embedding(proposed_content)

    if len(embedding) != 1024:
        raise ValueError("Invalid embedding dimensions")

    vector = "[" + ",".join(str(v) for v in embedding) + "]"

    # Phase 2: Apply changes atomically.
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    r.memory_id,
                    r.status,
                    r.original_content,
                    r.original_updated_at,
                    r.original_importance,
                    r.original_category,
                    r.original_is_protected,
                    r.proposed_content,
                    r.approved_content,
                    m.content,
                    m.embedding::text,
                    m.importance,
                    m.category,
                    m.is_protected,
                    m.updated_at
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
                memory_id,
                status,
                original_content,
                original_updated_at,
                original_importance,
                original_category,
                original_is_protected,
                proposed_content_in_db,
                approved_content,
                current_content,
                current_embedding,
                current_importance,
                current_category,
                current_is_protected,
                current_updated_at,
            ) = row

            if status != "approved":
                return {
                    "status": "already_processed",
                    "current_status": status,
                }

            
            if current_is_protected:
                await cur.execute(
                    """
                    UPDATE memory_change_requests
                    SET status = 'blocked'
                    WHERE id = %s
                      AND session_id = %s
                      AND status = 'approved'
                    RETURNING id
                    """,
                    (request_id, session_id),
                )

                updated = await cur.fetchone()

                if updated is None:
                    return {
                        "status": "state_changed_retry_required",
                    }

                await conn.commit()

                return {
                    "status": "blocked",
                    "reason": "memory_protected",
                    "request_id": request_id,
                }


            if (
                original_content is None
                or original_updated_at is None
                or original_importance is None
                or original_category is None
                or original_is_protected is None
            ):
                return {"status": "missing_original_snapshot"}

            
            if (
                current_content != original_content
                or current_updated_at != original_updated_at
                or current_importance != original_importance
                or current_category != original_category
                or current_is_protected != original_is_protected
            ):
                await cur.execute(
                    """
                    UPDATE memory_change_requests
                    SET status = 'conflicted',
                        conflict_detected_at = NOW()
                    WHERE id = %s
                      AND session_id = %s
                      AND status = 'approved'
                    """,
                    (request_id, session_id),
                )

                await conn.commit()

                return {
                    "status": "conflict",
                    "reason": "memory_changed_since_request",
                    "request_id": request_id,
                }


            # Prevent applying content different from the approved text.
            
            if (
                approved_content is None
                or approved_content != proposed_content_in_db
                or approved_content != approved_snapshot
            ):
                await cur.execute(
                    """
                    UPDATE memory_change_requests
                    SET status = 'conflicted',
                        conflict_detected_at = NOW()
                    WHERE id = %s
                      AND session_id = %s
                      AND status = 'approved'
                    RETURNING id
                    """,
                    (request_id, session_id),
                )

                updated = await cur.fetchone()

                if updated is None:
                    return {
                        "status": "state_changed_retry_required",
                    }

                await conn.commit()

                return {
                    "status": "conflict",
                    "reason": "approved_content_changed",
                    "request_id": request_id,
                }

            await cur.execute(
                """
                INSERT INTO memory_change_history (
                    memory_id,
                    request_id,
                    session_id,
                    action,
                    previous_content,
                    previous_embedding,
                    previous_importance,
                    previous_category,
                    previous_is_protected
                )
                VALUES (
                    %s, %s, %s, 'update',
                    %s, %s::vector, %s, %s, %s
                )
                """,
                (
                    memory_id,
                    request_id,
                    session_id,
                    current_content,
                    current_embedding,
                    current_importance,
                    current_category,
                    current_is_protected,
                ),
            )

            await cur.execute(
                """
                UPDATE long_term_memories
                SET content = %s,
                    embedding = %s::vector,
                    updated_at = NOW()
                WHERE id = %s
                  AND session_id = %s
                """,
                (
                    proposed_content,
                    vector,
                    memory_id,
                    session_id,
                ),
            )

            await cur.execute(
                """
                UPDATE memory_change_requests
                SET status = 'applied',
                    applied_at = NOW()
                WHERE id = %s
                  AND status = 'approved'
                """,
                (request_id,),
            )

        await conn.commit()

    return {
        "status": "applied",
        "request_id": request_id,
        "memory_id": memory_id,
        "action": "update",
    }
