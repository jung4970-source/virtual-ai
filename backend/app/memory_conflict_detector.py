from app.database import get_db_connection
from app.embedding_client import generate_embedding


async def search_conflict_candidates(
    session_id: str,
    content: str,
    limit: int = 5,
    min_similarity: float = 0.30,
) -> list[dict]:
    """
    Search existing memories that may conflict with new content.

    This function only retrieves candidates.
    It does not determine whether a conflict exists.
    It never modifies stored memories.
    """

    if not session_id or not session_id.strip():
        raise ValueError("session_id must not be blank")

    if not content or not content.strip():
        return []

    if not 1 <= limit <= 20:
        raise ValueError("limit must be between 1 and 20")

    if not 0.0 <= min_similarity <= 1.0:
        raise ValueError("Invalid similarity threshold")

    embedding = await generate_embedding(content)

    vector = "[" + ",".join(
        str(value) for value in embedding
    ) + "]"

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    id,
                    content,
                    importance,
                    category,
                    is_protected,
                    updated_at,
                    1 - (embedding <=> %s::vector)
                        AS similarity
                FROM long_term_memories
                WHERE session_id = %s
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    vector,
                    session_id,
                    vector,
                    limit,
                ),
            )

            rows = await cur.fetchall()

    candidates = []

    for row in rows:
        similarity = row[6]

        if similarity is None:
            continue

        similarity = float(similarity)

        if similarity < min_similarity:
            continue

        candidates.append({
            "id": row[0],
            "content": row[1],
            "importance": row[2],
            "category": row[3],
            "is_protected": row[4],
            "updated_at": row[5],
            "similarity": similarity,
        })

    return candidates