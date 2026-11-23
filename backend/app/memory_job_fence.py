"""Transaction-scoped ownership verification for memory job writes."""

from datetime import datetime


class MemoryJobLeaseLost(RuntimeError):
    """The current worker no longer owns an active memory job lease."""


async def assert_memory_job_lease_in_transaction(
    conn,
    job_id: int,
    expected_attempts: int,
    expected_locked_until: datetime,
) -> None:
    """
    Verify ownership while locking the job row.

    The caller must use this connection for the subsequent memory
    write and must commit or roll back the same transaction.

    Never commit or roll back inside this function.
    """

    if type(job_id) is not int or job_id <= 0:
        raise ValueError("Invalid job_id")

    if type(expected_attempts) is not int or expected_attempts <= 0:
        raise ValueError("Invalid expected_attempts")

    if (
        not isinstance(expected_locked_until, datetime)
        or expected_locked_until.utcoffset() is None
    ):
        raise ValueError("Expected timezone-aware locked_until")

    if conn is None:
        raise ValueError("Database connection required")

    async with conn.cursor() as cur:
        await cur.execute(
            """
            SELECT id
            FROM public.memory_extraction_jobs
            WHERE id = %s
              AND status = 'processing'
              AND attempts = %s
              AND locked_until = %s
              AND locked_until > clock_timestamp()
            FOR UPDATE
            """,
            (
                job_id,
                expected_attempts,
                expected_locked_until,
            ),
        )

        row = await cur.fetchone()

    if row is None:
        raise MemoryJobLeaseLost(
            "Memory job lease is no longer owned by this worker"
        )