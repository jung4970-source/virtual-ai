from app.database import get_db_connection


async def save_message(session_id: str, role: str, content: str):
    async with await get_db_connection() as conn:
        await conn.execute(
            "INSERT INTO chat_messages (session_id, role, content) VALUES (%s, %s, %s)",
            (session_id, role, content),
        )
        await conn.commit()


async def get_messages(session_id: str, limit: int = 20):
    async with await get_db_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT role, content FROM chat_messages WHERE session_id = %s ORDER BY id DESC LIMIT %s",
                (session_id, limit),
            )
            rows = await cur.fetchall()
    return [{"role": role, "content": content} for role, content in reversed(rows)]
