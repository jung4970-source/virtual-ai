from app.database import get_db_connection


async def save_chat_session_nickname(
    session_id: str,
    nickname: str,
) -> None:
    session_id = session_id.strip()
    nickname = nickname.strip()

    if not session_id or not nickname:
        return

    if len(session_id) > 255:
        raise ValueError("session_id exceeds 255 characters")

    nickname = nickname[:100]

    query = """
        INSERT INTO public.chat_session_profiles (
            session_id,
            nickname
        )
        VALUES (%s, %s)
        ON CONFLICT (session_id)
        DO UPDATE SET
            nickname = EXCLUDED.nickname,
            updated_at = NOW()
        WHERE chat_session_profiles.nickname
              IS DISTINCT FROM EXCLUDED.nickname
    """

    async with await get_db_connection() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                query,
                (session_id, nickname),
            )
        await conn.commit()