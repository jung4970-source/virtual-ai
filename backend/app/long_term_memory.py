from app.database import get_db_connection
from app.embedding_client import generate_embedding
from app.memory_job_fence import assert_memory_job_lease_in_transaction


async def save_long_term_memory(session_id: str, content: str) -> int:
    embedding = await generate_embedding(content)
    vector = "[" + ",".join(str(value) for value in embedding) + "]"

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO long_term_memories (session_id, content, embedding) VALUES (%s, %s, %s::vector) RETURNING id",
                (session_id, content, vector),
            )
            row = await cur.fetchone()
        await conn.commit()
    return row[0]


async def search_long_term_memories(session_id: str, query: str, limit: int = 5, min_similarity: float = 0.40):
    embedding = await generate_embedding(query)
    vector = "[" + ",".join(str(value) for value in embedding) + "]"

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id, content, 1 - (embedding <=> %s::vector) AS similarity FROM long_term_memories WHERE session_id = %s ORDER BY embedding <=> %s::vector LIMIT %s",
                (vector, session_id, vector, limit),
            )
            rows = await cur.fetchall()

    return [{"id": row[0], "content": row[1], "similarity": float(row[2])} for row in rows if row[2] is not None and float(row[2]) >= min_similarity]


async def find_duplicate_memory(
    session_id: str,
    content: str,
    threshold: float = 0.90,
):
    results = await search_long_term_memories(
        session_id=session_id,
        query=content,
        limit=1,
        min_similarity=threshold,
    )

    if results:
        return results[0]

    return None


async def save_memory_if_new(
    session_id: str,
    content: str,
):
    content = content.strip()

    if not content:
        return {
            "status": "skipped",
            "reason": "empty_content",
        }

    duplicate = await find_duplicate_memory(
        session_id=session_id,
        content=content,
    )

    if duplicate is not None:
        return {
            "status": "duplicate",
            "existing_id": duplicate["id"],
            "similarity": duplicate["similarity"],
        }

    memory_id = await save_long_term_memory(
        session_id=session_id,
        content=content,
    )

    return {
        "status": "saved",
        "memory_id": memory_id,
    }


async def update_memory_classification(
    memory_id: int,
    importance: int,
    category: str,
    *,
    job_id: int | None = None,
    job_attempts: int | None = None,
    job_locked_until = None,
) -> bool:
    from app.memory_classifier import ALLOWED_CATEGORIES

    if type(importance) is not int or not 0 <= importance <= 100:
        raise ValueError("Invalid memory importance")

    if category not in ALLOWED_CATEGORIES:
        raise ValueError("Invalid memory category")

    if job_id is None:
        if job_attempts is not None or job_locked_until is not None:
            raise ValueError('Incomplete memory job fence context')
    elif job_attempts is None or job_locked_until is None:
        raise ValueError('Incomplete memory job fence context')

    async with await get_db_connection() as conn:
        if job_id is not None:
            await assert_memory_job_lease_in_transaction(
                conn=conn,
                job_id=job_id,
                expected_attempts=job_attempts,
                expected_locked_until=job_locked_until,
            )

        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE long_term_memories
                SET importance = %s,
                    category = %s,
                    updated_at = NOW()
                WHERE id = %s
                  AND is_protected = FALSE
                RETURNING id
                """,
                (importance, category, memory_id),
            )
            updated = await cur.fetchone()

        await conn.commit()

    return updated is not None

