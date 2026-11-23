import logging
from app.memory_extractor import extract_memories
from app.memory_validator import validate_memory
from app.memory_classifier import classify_memory
from app.long_term_memory import update_memory_classification
from app.memory_session_lock import memory_session_lock
from app.memory_save_under_lock import save_memory_if_new_under_session_lock
from app.memory_conflict_approval_service import process_memory_conflict_for_approval
from app.memory_job_fence import MemoryJobLeaseLost
logger = logging.getLogger(__name__)

async def extract_and_save_memories_serialized(session_id: str, message: str, *, job_id: int | None=None, job_attempts: int | None=None, job_lease_state: dict | None=None) -> list[dict]:
    """
    Serialize conflict analysis and memory insertion
    for each session.

    Extraction and classification run outside the lock.
    """
    if job_id is None:
        if job_attempts is not None or job_lease_state is not None:
            raise ValueError('Incomplete memory job fence context')
    elif job_attempts is None or not isinstance(job_lease_state, dict):
        raise ValueError('Incomplete memory job fence context')
    memories = await extract_memories(message)
    results = []
    for memory in memories:
        if not validate_memory(message, memory):
            results.append({'status': 'rejected', 'reason': 'validation_failed'})
            continue
        try:
            async with memory_session_lock(session_id) as token:
                decision = await process_memory_conflict_for_approval(session_id=session_id, new_memory=memory, job_id=job_id, job_attempts=job_attempts, job_locked_until=job_lease_state['locked_until'] if job_lease_state is not None else None)
                if decision.get('status') != 'independent':
                    results.append({'memory': memory, **decision})
                    continue
                result = await save_memory_if_new_under_session_lock(session_id=session_id, content=memory, token=token, job_id=job_id, job_attempts=job_attempts, job_locked_until=job_lease_state['locked_until'] if job_lease_state is not None else None)
        except MemoryJobLeaseLost:
            raise
        except Exception as exc:
            logger.exception('Serialized memory processing failed')
            results.append({'memory': memory, 'status': 'processing_failed', 'reason': 'serialized_memory_processing_error', 'error_type': type(exc).__name__})
            continue
        if result['status'] == 'saved':
            memory_id = result['memory_id']
            try:
                classification = await classify_memory(memory)
                updated = await update_memory_classification(memory_id=memory_id, importance=classification['importance'], category=classification['category'], job_id=job_id, job_attempts=job_attempts, job_locked_until=job_lease_state['locked_until'] if job_lease_state is not None else None)
                if updated:
                    result['importance'] = classification['importance']
                    result['category'] = classification['category']
                else:
                    result['classification_status'] = 'not_updated'
            except MemoryJobLeaseLost:
                raise
            except Exception as exc:
                logger.exception('Memory classification failed')
                result['classification_status'] = 'failed'
                result['classification_error'] = type(exc).__name__
        results.append({'memory': memory, **result})
    return results
