from app.database import get_db_connection
from app.memory_lock_token import MemoryLockToken
from app.memory_save_locked import (
    EMBEDDING_DIMENSIONS,
    validate_embedding,
)
from app.embedding_client import generate_embedding
from app.memory_job_fence import assert_memory_job_lease_in_transaction


async def save_memory_if_new_under_session_lock(
    session_id: str,
    content: str,
    token: MemoryLockToken,
    threshold: float = 0.90,
    *,
    job_id: int | None = None,
    job_attempts: int | None = None,
    job_locked_until = None,
) -> dict:
    """
    Save memory while the caller holds the matching
    PostgreSQL session-level advisory lock.

    Does not acquire the advisory lock again.

    Duplicate check and INSERT use one DB transaction.
    """

    if not isinstance(token, MemoryLockToken):
        raise TypeError("MemoryLockToken required")

    token.assert_valid(session_id)

    if job_id is None:
        if job_attempts is not None or job_locked_until is not None:
            raise ValueError('Incomplete memory job fence context')
    elif job_attempts is None or job_locked_until is None:
        raise ValueError('Incomplete memory job fence context')


    if not isinstance(content, str):
        raise ValueError("Invalid content")

    content = content.strip()

    if not content:
        return {
            "status": "skipped",
            "reason": "empty_content",
        }

    if (
        isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not 0.0 <= threshold <= 1.0
    ):
        raise ValueError("Invalid threshold")

    embedding = validate_embedding(
        await generate_embedding(content)
    )

    # Revalidate after the asynchronous embedding call.
    token.assert_valid(session_id)

    vector = "[" + ",".join(
        str(value) for value in embedding
    ) + "]"

    async with await get_db_connection() as conn:
        try:
            if job_id is not None:
                await assert_memory_job_lease_in_transaction(
                    conn=conn,
                    job_id=job_id,
                    expected_attempts=job_attempts,
                    expected_locked_until=job_locked_until,
                )

            async with conn.cursor() as cur:
                token.assert_valid(session_id)

                await cur.execute(
                    """
                    SELECT
                        id,
                        1 - (embedding <=> %s::vector)
                            AS similarity
                    FROM long_term_memories
                    WHERE session_id = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT 1
                    """,
                    (vector, session_id, vector),
                )

                row = await cur.fetchone()

                token.assert_valid(session_id)

                if row is not None:
                    existing_id, similarity = row

                    if (
                        similarity is not None
                        and float(similarity) >= threshold
                    ):
                        await conn.commit()

                        return {
                            "status": "duplicate",
                            "existing_id": existing_id,
                            "similarity": float(similarity),
                        }

                await cur.execute(
                    """
                    INSERT INTO long_term_memories (
                        session_id,
                        content,
                        embedding
                    )
                    VALUES (%s, %s, %s::vector)
                    RETURNING id
                    """,
                    (session_id, content, vector),
                )

                memory_id = (await cur.fetchone())[0]

            await conn.commit()

            return {
                "status": "saved",
                "memory_id": memory_id,
            }

        except BaseException:
            await conn.rollback()
            raise