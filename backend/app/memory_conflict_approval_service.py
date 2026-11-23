from app.memory_conflict_service import analyze_memory_conflicts
from app.memory_change_request_guard import request_memory_change_safely

async def process_memory_conflict_for_approval(session_id: str, new_memory: str, *, job_id=None, job_attempts=None, job_locked_until=None) -> dict:
    """
    Analyze a proposed memory and decide whether approval is needed.

    This function does not directly update or delete memories.
    Independent memories are returned to the caller for the
    existing save flow.
    """
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError('Invalid session_id')
    if not isinstance(new_memory, str) or not new_memory.strip():
        raise ValueError('Invalid new_memory')
    analysis = await analyze_memory_conflicts(session_id=session_id, new_memory=new_memory)
    candidates = analysis.get('candidates', [])
    duplicates = [item for item in candidates if item.get('relation') == 'duplicate']
    conflicts = [item for item in candidates if item.get('relation') == 'conflict']
    uncertain = [item for item in candidates if item.get('relation') == 'uncertain']
    if uncertain:
        return {'status': 'requires_review', 'reason': 'uncertain_memory_relationship', 'candidate_count': len(candidates), 'candidates': uncertain}
    if conflicts:
        if len(conflicts) != 1:
            return {'status': 'requires_review', 'reason': 'multiple_conflicting_memories', 'candidate_count': len(candidates), 'candidates': conflicts}
        target = conflicts[0]
        if target.get('is_protected'):
            return {'status': 'blocked', 'reason': 'memory_protected', 'memory_id': target['memory_id']}
        importance = target.get('importance')
        if importance is None or importance < 80:
            return {'status': 'requires_review', 'reason': 'ordinary_memory_conflict', 'memory_id': target['memory_id']}
        result = await request_memory_change_safely(session_id=session_id, memory_id=target['memory_id'], action='update', proposed_content=new_memory, reason='automatic_memory_conflict_detection', expected_updated_at=target['updated_at'], job_id=job_id, job_attempts=job_attempts, job_locked_until=job_locked_until)
        return {**result, 'memory_id': target['memory_id'], 'relation': 'conflict'}
    if duplicates:
        return {'status': 'duplicate', 'reason': 'existing_memory_matches', 'memory_ids': [item['memory_id'] for item in duplicates]}
    return {'status': 'independent', 'reason': 'no_conflicting_memory_detected', 'candidate_count': len(candidates)}
