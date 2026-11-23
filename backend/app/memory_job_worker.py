import asyncio
"""Process one durable memory extraction job at a time."""

import logging

from app.memory_job_fence import MemoryJobLeaseLost
from app.database import get_db_connection
from app.memory_extractor_serialized import (
    extract_and_save_memories_serialized,
)
from app.memory_job_repository import (
    renew_memory_job_lease,
    claim_next_memory_job,
    complete_memory_job,
    fail_memory_job,
    recover_expired_memory_jobs,
)

logger = logging.getLogger(__name__)


async def load_job_message(
    message_id: int,
    session_id: str,
) -> str:
    """Load the exact user message referenced by a claimed job."""

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT content
                FROM public.chat_messages
                WHERE id = %s
                  AND session_id = %s
                  AND role = 'user'
                """,
                (message_id, session_id),
            )

            row = await cur.fetchone()

    if row is None:
        raise RuntimeError("MemoryJobMessageMissing")

    return row[0]



async def maintain_memory_job_lease(
    job_id: int,
    attempts: int,
    lease_state: dict,
    stop_event: asyncio.Event,
    interval_seconds: float = 60.0,
    lease_seconds: int = 300,
) -> None:
    """Renew the lease while memory extraction is running."""

    while not stop_event.is_set():
        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=interval_seconds,
            )
            break
        except asyncio.TimeoutError:
            pass

        try:
            renewed = await renew_memory_job_lease(
                job_id=job_id,
                expected_attempts=attempts,
                expected_locked_until=lease_state["locked_until"],
                lease_seconds=lease_seconds,
            )
        except Exception:
            logger.exception(
                "Memory job lease renewal failed: job_id=%s",
                job_id,
            )
            lease_state["lost"] = True
            break

        if renewed is None:
            logger.error(
                "Memory job lease ownership lost: job_id=%s",
                job_id,
            )
            lease_state["lost"] = True
            break

        lease_state["locked_until"] = renewed


async def process_one_memory_job() -> dict:
    recovery = await recover_expired_memory_jobs(batch_size=100)
    job = await claim_next_memory_job(lease_seconds=300)

    if job is None:
        return {"status": "idle", "recovery": recovery}

    job_id = job["job_id"]
    attempts = job["attempts"]

    lease_state = {
        "locked_until": job["locked_until"],
        "lost": False,
    }

    stop_event = asyncio.Event()

    heartbeat_task = asyncio.create_task(
        maintain_memory_job_lease(
            job_id=job_id,
            attempts=attempts,
            lease_state=lease_state,
            stop_event=stop_event,
        )
    )

    extraction_error = None

    try:
        message = await load_job_message(
            message_id=job["message_id"],
            session_id=job["session_id"],
        )

        await extract_and_save_memories_serialized(
            session_id=job['session_id'],
            message=message,
            job_id=job_id,
            job_attempts=attempts,
            job_lease_state=lease_state,
        )

    except MemoryJobLeaseLost as exc:
        extraction_error = exc
        lease_state["lost"] = True
        logger.warning(
            "Memory extraction job lease lost: job_id=%s",
            job_id,
        )

    except Exception as exc:
        extraction_error = exc
        logger.exception(
            "Memory extraction job processing failed: job_id=%s",
            job_id,
        )

    finally:
        stop_event.set()
        await heartbeat_task

    if lease_state["lost"]:
        return {
            "status": "lease_lost",
            "job_id": job_id,
            "recovery": recovery,
        }

    if extraction_error is not None:
        status = await fail_memory_job(
            job_id=job_id,
            expected_attempts=attempts,
            expected_locked_until=lease_state["locked_until"],
            error_type=type(extraction_error).__name__,
            retry_delay_seconds=30,
        )

        return {
            "status": status if status is not None else "lease_lost",
            "job_id": job_id,
            "recovery": recovery,
        }

    completed = await complete_memory_job(
        job_id=job_id,
        expected_attempts=attempts,
        expected_locked_until=lease_state["locked_until"],
    )

    return {
        "status": "completed" if completed else "lease_lost",
        "job_id": job_id,
        "recovery": recovery,
    }
