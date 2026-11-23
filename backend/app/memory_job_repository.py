"""PostgreSQL-backed durable memory extraction job repository."""

from app.database import get_db_connection


async def save_user_message_with_memory_job(
    session_id: str,
    content: str,
) -> dict:
    """
    Atomically save a user message and enqueue its memory extraction job.

    Both inserts share one PostgreSQL transaction.
    A failed insert rolls back the entire transaction.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("content must be a non-empty string")

    async with await get_db_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO public.chat_messages (
                        session_id,
                        role,
                        content
                    )
                    VALUES (%s, 'user', %s)
                    RETURNING id
                    """,
                    (session_id, content),
                )

                message_row = await cur.fetchone()

                if message_row is None:
                    raise RuntimeError("User message insert returned no ID")

                message_id = message_row[0]

                await cur.execute(
                    """
                    INSERT INTO public.memory_extraction_jobs (
                        message_id,
                        session_id
                    )
                    VALUES (%s, %s)
                    RETURNING id
                    """,
                    (message_id, session_id),
                )

                job_row = await cur.fetchone()

                if job_row is None:
                    raise RuntimeError("Memory job insert returned no ID")

                job_id = job_row[0]

        return {
            "message_id": message_id,
            "job_id": job_id,
        }
async def claim_next_memory_job(
    lease_seconds: int = 300,
) -> dict | None:
    """
    Atomically claim one pending memory extraction job.

    Concurrent workers skip rows locked by other workers.
    The claim is committed before returning to the caller.
    """

    if (
        not isinstance(lease_seconds, int)
        or isinstance(lease_seconds, bool)
        or lease_seconds < 1
        or lease_seconds > 3600
    ):
        raise ValueError(
            "lease_seconds must be an integer from 1 to 3600"
        )

    async with await get_db_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    WITH candidate AS (
                        SELECT id
                        FROM public.memory_extraction_jobs
                        WHERE status = 'pending'
                          AND next_run_at <= NOW()
                          AND attempts < max_attempts
                        ORDER BY next_run_at, id
                        FOR UPDATE SKIP LOCKED
                        LIMIT 1
                    )
                    UPDATE public.memory_extraction_jobs AS job
                    SET status = 'processing',
                        attempts = attempts + 1,
                        locked_until =
                            NOW() + (%s * INTERVAL '1 second'),
                        updated_at = NOW()
                    FROM candidate
                    WHERE job.id = candidate.id
                    RETURNING
                        job.id,
                        job.message_id,
                        job.session_id,
                        job.attempts,
                        job.max_attempts,
                        job.locked_until
                    """,
                    (lease_seconds,),
                )

                row = await cur.fetchone()

        if row is None:
            return None

        return {
            "job_id": row[0],
            "message_id": row[1],
            "session_id": row[2],
            "attempts": row[3],
            "max_attempts": row[4],
            "locked_until": row[5],
        }
async def complete_memory_job(
    job_id: int,
    expected_attempts: int,
    expected_locked_until,
) -> bool:
    """
    Mark a successfully processed job as completed.

    Completion requires the exact claim generation and lease timestamp.
    Stale workers cannot complete a job claimed by a newer worker.
    """

    from datetime import datetime

    if (
        not isinstance(job_id, int)
        or isinstance(job_id, bool)
        or job_id < 1
    ):
        raise ValueError("job_id must be a positive integer")

    if (
        not isinstance(expected_attempts, int)
        or isinstance(expected_attempts, bool)
        or expected_attempts < 1
    ):
        raise ValueError(
            "expected_attempts must be a positive integer"
        )

    if (
        not isinstance(expected_locked_until, datetime)
        or expected_locked_until.tzinfo is None
        or expected_locked_until.utcoffset() is None
    ):
        raise ValueError(
            "expected_locked_until must be timezone-aware"
        )

    async with await get_db_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE public.memory_extraction_jobs
                    SET status = 'completed',
                        locked_until = NULL,
                        completed_at = NOW(),
                        updated_at = NOW()
                    WHERE id = %s
                      AND status = 'processing'
                      AND attempts = %s
                      AND locked_until = %s
                      AND locked_until > NOW()
                    RETURNING id
                    """,
                    (
                        job_id,
                        expected_attempts,
                        expected_locked_until,
                    ),
                )

                row = await cur.fetchone()

        return row is not None
async def fail_memory_job(
    job_id: int,
    expected_attempts: int,
    expected_locked_until,
    error_type: str,
    retry_delay_seconds: int = 30,
) -> str | None:
    """
    Record a failed processing attempt.

    Return 'pending' when retrying, 'failed' when exhausted,
    or None if the caller no longer owns the active lease.
    """

    from datetime import datetime

    if (
        not isinstance(job_id, int)
        or isinstance(job_id, bool)
        or job_id < 1
    ):
        raise ValueError("job_id must be a positive integer")

    if (
        not isinstance(expected_attempts, int)
        or isinstance(expected_attempts, bool)
        or expected_attempts < 1
    ):
        raise ValueError(
            "expected_attempts must be a positive integer"
        )

    if (
        not isinstance(expected_locked_until, datetime)
        or expected_locked_until.tzinfo is None
        or expected_locked_until.utcoffset() is None
    ):
        raise ValueError(
            "expected_locked_until must be timezone-aware"
        )

    if (
        not isinstance(error_type, str)
        or not error_type.strip()
        or len(error_type) > 100
    ):
        raise ValueError(
            "error_type must be 1 to 100 characters"
        )

    if (
        not isinstance(retry_delay_seconds, int)
        or isinstance(retry_delay_seconds, bool)
        or retry_delay_seconds < 0
        or retry_delay_seconds > 3600
    ):
        raise ValueError(
            "retry_delay_seconds must be 0 to 3600"
        )

    async with await get_db_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE public.memory_extraction_jobs
                    SET status = CASE
                            WHEN attempts >= max_attempts
                            THEN 'failed'
                            ELSE 'pending'
                        END,
                        locked_until = NULL,
                        next_run_at =
                            NOW() + (%s * INTERVAL '1 second'),
                        last_error_type = %s,
                        updated_at = NOW()
                    WHERE id = %s
                      AND status = 'processing'
                      AND attempts = %s
                      AND locked_until = %s
                      AND locked_until > NOW()
                    RETURNING status
                    """,
                    (
                        retry_delay_seconds,
                        error_type.strip(),
                        job_id,
                        expected_attempts,
                        expected_locked_until,
                    ),
                )

                row = await cur.fetchone()

        return row[0] if row is not None else None
async def recover_expired_memory_jobs(
    batch_size: int = 100,
) -> dict:
    """
    Recover jobs whose processing lease has expired.

    Expired jobs with remaining attempts become pending.
    Exhausted jobs become failed.
    Recovery does not increment attempts.
    """

    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size < 1
        or batch_size > 1000
    ):
        raise ValueError(
            "batch_size must be an integer from 1 to 1000"
        )

    async with await get_db_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    WITH expired AS (
                        SELECT id
                        FROM public.memory_extraction_jobs
                        WHERE status = 'processing'
                          AND locked_until <= NOW()
                        ORDER BY locked_until, id
                        FOR UPDATE SKIP LOCKED
                        LIMIT %s
                    )
                    UPDATE public.memory_extraction_jobs AS job
                    SET status = CASE
                            WHEN job.attempts >= job.max_attempts
                            THEN 'failed'
                            ELSE 'pending'
                        END,
                        locked_until = NULL,
                        next_run_at = NOW(),
                        last_error_type = 'WorkerLeaseExpired',
                        updated_at = NOW()
                    FROM expired
                    WHERE job.id = expired.id
                    RETURNING job.status
                    """,
                    (batch_size,),
                )

                rows = await cur.fetchall()

        return {
            "recovered_pending": sum(
                1 for row in rows if row[0] == "pending"
            ),
            "recovered_failed": sum(
                1 for row in rows if row[0] == "failed"
            ),
        }
async def renew_memory_job_lease(
    job_id: int,
    expected_attempts: int,
    expected_locked_until,
    lease_seconds: int = 300,
):
    """Extend an active job lease only for its current owner."""

    if job_id <= 0:
        raise ValueError("job_id must be positive")

    if expected_attempts <= 0:
        raise ValueError("expected_attempts must be positive")

    if expected_locked_until is None:
        raise ValueError("expected_locked_until is required")

    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be positive")

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE public.memory_extraction_jobs
                SET
                    locked_until = NOW()
                        + (%s * INTERVAL '1 second'),
                    updated_at = NOW()
                WHERE id = %s
                  AND status = 'processing'
                  AND attempts = %s
                  AND locked_until = %s
                  AND locked_until > NOW()
                RETURNING locked_until
                """,
                (
                    lease_seconds,
                    job_id,
                    expected_attempts,
                    expected_locked_until,
                ),
            )

            row = await cur.fetchone()

        await conn.commit()

    return row[0] if row is not None else None