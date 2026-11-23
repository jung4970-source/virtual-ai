import hashlib
import math

from app.database import get_db_connection
from app.embedding_client import generate_embedding


LOCK_NAMESPACE = 2092030
EMBEDDING_DIMENSIONS = 1024


def session_lock_key(session_id: str) -> int:
    """
    Derive a stable signed 32-bit advisory lock key.

    PostgreSQL two-integer advisory locks use:
        (namespace, session_key)
    """
    digest = hashlib.sha256(
        session_id.encode("utf-8")
    ).digest()

    return int.from_bytes(
        digest[:4],
        byteorder="big",
        signed=True,
    )


def validate_embedding(embedding):
    if not isinstance(embedding, (list, tuple)):
        raise ValueError("Invalid embedding type")

    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError("Invalid embedding dimensions")

    values = []

    for value in embedding:
        if isinstance(value, bool):
            raise ValueError("Invalid embedding value")

        number = float(value)

        if not math.isfinite(number):
            raise ValueError("Non-finite embedding value")

        values.append(number)

    return values


async def save_memory_if_new_locked(
    session_id: str,
    content: str,
    threshold: float = 0.90,
) -> dict:
    """
    Serialize memory insertion per session using PostgreSQL
    transaction-scoped advisory locks.

    Duplicate check and INSERT use one connection and transaction.

    This function does not perform conflict approval analysis.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Invalid session_id")

    if not isinstance(content, str):
        raise ValueError("Invalid content")

    content = content.strip()

    if not content:
        return {
            "status": "skipped",
            "reason": "empty_content",
        }

    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
        raise ValueError("Invalid threshold")

    if not 0.0 <= threshold <= 1.0:
        raise ValueError("Invalid threshold")

    embedding = validate_embedding(
        await generate_embedding(content)
    )

    vector = "[" + ",".join(
        str(value) for value in embedding
    ) + "]"

    lock_key = session_lock_key(session_id)

    async with await get_db_connection() as conn:
        try:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT pg_advisory_xact_lock(%s, %s)
                    """,
                    (LOCK_NAMESPACE, lock_key),
                )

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