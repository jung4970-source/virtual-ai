from app.memory_conflict_detector import search_conflict_candidates
from app.memory_conflict_judge import judge_memory_conflict


async def analyze_memory_conflicts(
    session_id: str,
    new_memory: str,
    limit: int = 5,
    min_similarity: float = 0.30,
) -> dict:
    """
    Retrieve existing memories and classify their relationships.

    Read-only: never modifies memories or approval requests.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Invalid session_id")

    if not isinstance(new_memory, str) or not new_memory.strip():
        raise ValueError("Invalid new_memory")

    candidates = await search_conflict_candidates(
        session_id=session_id,
        content=new_memory,
        limit=limit,
        min_similarity=min_similarity,
    )

    results = []

    for candidate in candidates:
        try:
            judgment = await judge_memory_conflict(
                existing_memory=candidate["content"],
                new_memory=new_memory,
            )
            relation = judgment["relation"]
        except Exception:
            # A model failure must not be interpreted as no conflict.
            relation = "uncertain"

        results.append({
            "memory_id": candidate["id"],
            "existing_content": candidate["content"],
            "similarity": candidate["similarity"],
            "importance": candidate["importance"],
            "category": candidate["category"],
            "is_protected": candidate["is_protected"],
            "updated_at": candidate["updated_at"],
            "relation": relation,
            "requires_review": relation in {"conflict", "uncertain"},
        })

    has_conflict = any(
        item["relation"] == "conflict"
        for item in results
    )

    has_uncertain = any(
        item["relation"] == "uncertain"
        for item in results
    )

    return {
        "session_id": session_id,
        "new_memory": new_memory,
        "candidate_count": len(results),
        "has_conflict": has_conflict,
        "has_uncertain": has_uncertain,
        "requires_review": has_conflict or has_uncertain,
        "candidates": results,
    }