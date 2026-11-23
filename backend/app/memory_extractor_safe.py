import logging

from app.memory_extractor import extract_memories
from app.memory_validator import validate_memory
from app.memory_conflict_approval_service import (
    process_memory_conflict_for_approval,
)
from app.long_term_memory import (
    update_memory_classification,
)
from app.memory_save_locked import save_memory_if_new_locked
from app.memory_classifier import classify_memory


logger = logging.getLogger(__name__)


async def extract_and_save_memories_safely(
    session_id: str,
    message: str,
) -> list[dict]:
    """
    Extract memories with conflict/approval checks before saving.

    Conflict, duplicate, uncertain, and analysis failures
    never proceed to automatic memory insertion.
    """

    memories = await extract_memories(message)
    results = []

    for memory in memories:
        if not validate_memory(message, memory):
            results.append({
                "status": "rejected",
                "reason": "validation_failed",
            })
            continue

        try:
            decision = await process_memory_conflict_for_approval(
                session_id=session_id,
                new_memory=memory,
            )

        except Exception as exc:
            logger.exception(
                "Memory conflict analysis failed"
            )

            results.append({
                "memory": memory,
                "status": "analysis_failed",
                "reason": "conflict_analysis_error",
                "error_type": type(exc).__name__,
            })
            continue

        if decision.get("status") != "independent":
            results.append({
                "memory": memory,
                **decision,
            })
            continue

        try:
            result = await save_memory_if_new_locked(
                session_id=session_id,
                content=memory,
            )

        except Exception as exc:
            logger.exception(
                "Memory saving failed"
            )

            results.append({
                "memory": memory,
                "status": "save_failed",
                "reason": "memory_storage_error",
                "error_type": type(exc).__name__,
            })
            continue

        if result["status"] == "saved":
            memory_id = result["memory_id"]

            try:
                classification = await classify_memory(memory)

                updated = await update_memory_classification(
                    memory_id=memory_id,
                    importance=classification["importance"],
                    category=classification["category"],
                )

                if updated:
                    result["importance"] = classification["importance"]
                    result["category"] = classification["category"]
                else:
                    result["classification_status"] = "not_updated"

            except Exception as exc:
                logger.exception(
                    "Memory classification failed"
                )

                result["classification_status"] = "failed"
                result["classification_error"] = type(exc).__name__

        results.append({
            "memory": memory,
            **result,
        })

    return results