from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.admin_auth import require_admin_api_key
from app.memory_approval import request_memory_change


router = APIRouter(
    prefix="/admin/memories",
    tags=["Admin Memory Management"],
    dependencies=[Depends(require_admin_api_key)],
)


class MemoryChangeRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=200)
    memory_id: int = Field(gt=0)
    action: Literal["update", "delete"]
    proposed_content: str | None = Field(default=None, max_length=10000)
    reason: str | None = Field(default=None, max_length=2000)


@router.post("/change-requests")
async def create_memory_change_request(
    request: MemoryChangeRequest,
):
    if not request.session_id.strip():
        from fastapi import HTTPException
        raise HTTPException(
            status_code=422,
            detail="session_id must not be blank",
        )

    if request.action == "update":
        if (
            request.proposed_content is None
            or not request.proposed_content.strip()
        ):
            from fastapi import HTTPException
            raise HTTPException(
                status_code=422,
                detail="Update requires proposed_content",
            )

    if request.action == "delete":
        if request.proposed_content is not None:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=422,
                detail="Delete must not include proposed_content",
            )

    result = await request_memory_change(
        session_id=request.session_id,
        memory_id=request.memory_id,
        action=request.action,
        proposed_content=request.proposed_content,
        reason=request.reason,
    )

    if result.get("status") == "allowed":
        return {
            "status": "not_submitted",
            "reason": "ordinary_memory_requires_separate_change_flow",
            "change_applied": False,
        }

    return {
        **result,
        "change_applied": False,
    }

# Memory change approval / rejection API
from app.memory_review import review_memory_change


class MemoryReviewRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=200)
    decision: Literal["approved", "rejected"]


@router.post("/change-requests/{request_id}/review")
async def review_memory_change_request(
    request_id: int,
    request: MemoryReviewRequest,
):
    from fastapi import HTTPException

    if request_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="request_id must be positive",
        )

    if not request.session_id.strip():
        raise HTTPException(
            status_code=422,
            detail="session_id must not be blank",
        )

    result = await review_memory_change(
        session_id=request.session_id,
        request_id=request_id,
        decision=request.decision,
    )

    return {
        **result,
        "change_applied": False,
    }

# Approved memory change application API
from app.memory_apply import apply_approved_memory_change


class MemoryApplyRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=200)


@router.post("/change-requests/{request_id}/apply")
async def apply_memory_change_request(
    request_id: int,
    request: MemoryApplyRequest,
):
    from fastapi import HTTPException

    if request_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="request_id must be positive",
        )

    if not request.session_id.strip():
        raise HTTPException(
            status_code=422,
            detail="session_id must not be blank",
        )

    return await apply_approved_memory_change(
        session_id=request.session_id,
        request_id=request_id,
    )
