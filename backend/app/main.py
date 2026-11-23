from app.memory_admin_api import router as memory_admin_router
from app.admin_login_api import router as admin_login_router
from app.admin_system_api import router as admin_system_router
from fastapi import Depends
from app.admin_auth import require_admin_api_key

import logging

from fastapi import FastAPI
from pydantic import BaseModel

from app.ollama_client import generate_response
from app.chat_repository import get_messages, save_message
from app.long_term_memory import search_long_term_memories
from app.memory_job_repository import save_user_message_with_memory_job


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Virtual AI API", version="0.1.0")
app.include_router(memory_admin_router)
app.include_router(admin_login_router)
app.include_router(admin_system_router)


@app.get("/")
async def root():
    return {
        "message": "Virtual AI Backend",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "virtual-ai-backend"
    }


from app.chat_session_profile_repository import save_chat_session_nickname

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    nickname: str = ""


@app.post("/chat")
async def chat(request: ChatRequest):

    # 1. 기존 대화 기록 조회
    history = await get_messages(request.session_id)

    # 2. 관련 장기 기억 검색
    memories = await search_long_term_memories(
        request.session_id,
        request.message,
        limit=3
    )

    # 3. AI 응답 생성
    reply = await generate_response(
        request.message,
        history,
        memories
    )

    # 4. 사용자 메시지와 기억 추출 작업을 원자적으로 저장
    await save_user_message_with_memory_job(
        session_id=request.session_id,
        content=request.message
    )

    # 5. AI 응답 저장
    await save_message(
        request.session_id,
        "assistant",
        reply
    )

    # 닉네임은 채팅/기억 저장과 독립적으로 관리
    if request.nickname.strip():
        try:
            await save_chat_session_nickname(
                request.session_id,
                request.nickname,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                "Failed to save chat session nickname"
            )

    # 6. 사용자에게 AI 응답 반환
    return {
        "reply": reply
    }

@app.get("/admin/auth-check", dependencies=[Depends(require_admin_api_key)])
async def admin_auth_check():
    return {"status": "ok", "admin_authenticated": True}
