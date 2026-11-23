from fastapi import APIRouter, Depends, HTTPException, Query
from app.admin_system_api import require_admin_session
from app.database import get_db_connection

router = APIRouter(
    prefix="/api/admin/chats",
    tags=["admin-chats"],
    dependencies=[Depends(require_admin_session)],
)


@router.get("/sessions")
async def list_chat_sessions(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    history.session_id,
                    history.message_count,
                    history.last_message_at,
                    COALESCE(profile.nickname, '') AS nickname
                FROM (
                    SELECT
                        session_id,
                        COUNT(*) AS message_count,
                        MAX(created_at) AS last_message_at
                    FROM chat_messages
                    GROUP BY session_id
                ) AS history
                LEFT JOIN public.chat_session_profiles AS profile
                    ON profile.session_id = history.session_id
                ORDER BY history.last_message_at DESC, history.session_id
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )
            rows = await cur.fetchall()

    return {
        "sessions": [
            {
                "session_id": row[0],
                "message_count": row[1],
                "last_message_at": row[2],
                "nickname": row[3],
            }
            for row in rows
        ]
    }


@router.get("/sessions/{session_id}/messages")
async def list_chat_messages(
    session_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    if not session_id or len(session_id) > 255:
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID",
        )

    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, session_id, role, content, created_at
                FROM (
                    SELECT
                        id, session_id, role, content, created_at
                    FROM chat_messages
                    WHERE session_id = %s
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                ) AS recent_messages
                ORDER BY id ASC
                """,
                (session_id, limit, offset),
            )
            rows = await cur.fetchall()

    return {
        "session_id": session_id,
        "messages": [
            {
                "id": row[0],
                "session_id": row[1],
                "role": row[2],
                "content": row[3],
                "created_at": row[4],
            }
            for row in rows
        ],
    }

