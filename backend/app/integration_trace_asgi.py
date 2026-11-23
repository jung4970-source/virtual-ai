"""
Test-only ASGI entrypoint for observing chat memory extraction.

Do not use in production.
"""

import asyncio
import uuid
from collections import deque

from fastapi import Depends, HTTPException

from app import main as main_module
from app import memory_admin_api as admin_module
from app.admin_auth import require_admin_api_key

from app.memory_extractor_serialized import (
    extract_and_save_memories_serialized,
)
from app.memory_apply_serialized import (
    apply_approved_memory_change_serialized,
)


# Keep serialized operations active in this test process.
admin_module.apply_approved_memory_change = (
    apply_approved_memory_change_serialized
)

_trace_records = deque(maxlen=100)
_trace_lock = asyncio.Lock()


async def traced_extract_and_save_memories(
    session_id: str,
    message: str,
):
    trace_id = uuid.uuid4().hex

    record = {
        "trace_id": trace_id,
        "session_id": session_id,
        "started": True,
        "completed": False,
        "error_type": None,
        "results": None,
    }

    try:
        results = await extract_and_save_memories_serialized(
            session_id=session_id,
            message=message,
        )

        record["completed"] = True
        record["results"] = results

        return results

    except Exception as exc:
        record["error_type"] = type(exc).__name__
        raise

    finally:
        async with _trace_lock:
            _trace_records.append(record)


main_module.extract_and_save_memories = (
    traced_extract_and_save_memories
)

app = main_module.app


@app.get(
    "/integration-test/memory-traces",
    dependencies=[Depends(require_admin_api_key)],
    include_in_schema=False,
)
async def get_memory_traces(session_id: str):
    if not session_id:
        raise HTTPException(
            status_code=400,
            detail="session_id is required",
        )

    async with _trace_lock:
        matches = [
            record.copy()
            for record in _trace_records
            if record["session_id"] == session_id
        ]

    return {
        "session_id": session_id,
        "count": len(matches),
        "traces": matches,
    }