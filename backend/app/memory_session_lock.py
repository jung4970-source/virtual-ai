import asyncio
from contextlib import asynccontextmanager

from app.database import get_db_connection
from app.memory_lock_token import MemoryLockToken
from app.memory_save_locked import (
    LOCK_NAMESPACE,
    session_lock_key,
)


@asynccontextmanager
async def memory_session_lock(session_id: str):
    """
    Hold a PostgreSQL session-level advisory lock.

    Yield an active ownership token only after successful
    acquisition. Invalidate it before releasing the lock.

    The connection must not be returned to a connection pool
    while a session-level advisory lock remains held.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Invalid session_id")

    key = session_lock_key(session_id)
    token = MemoryLockToken(session_id)
    conn = await get_db_connection()

    acquired = False

    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT pg_advisory_lock(%s, %s)",
                (LOCK_NAMESPACE, key),
            )

        acquired = True

        await conn.commit()
        token._activate()

        try:
            yield token
        finally:
            token._invalidate()

            if acquired:
                await conn.rollback()

                async with conn.cursor() as cur:
                    await cur.execute(
                        "SELECT pg_advisory_unlock(%s, %s)",
                        (LOCK_NAMESPACE, key),
                    )

                    row = await cur.fetchone()

                    if row is None or row[0] is not True:
                        raise RuntimeError(
                            "Advisory lock release failed"
                        )

                await conn.commit()
                acquired = False

    finally:
        token._invalidate()

        # Closing the connection releases any remaining
        # session-level locks on that connection.
        await conn.close()