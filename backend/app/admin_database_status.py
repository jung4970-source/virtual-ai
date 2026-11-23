import asyncio
import os

import psycopg


_REQUIRED_KEYS = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
)


async def check_admin_database_status() -> str:
    """Return online, offline, or not_checked without exposing credentials."""

    if not all(os.environ.get(key) for key in _REQUIRED_KEYS):
        return "not_checked"

    connection = None

    try:
        connection = await asyncio.wait_for(
            psycopg.AsyncConnection.connect(
                host=os.environ["DB_HOST"],
                port=os.environ["DB_PORT"],
                dbname=os.environ["DB_NAME"],
                user=os.environ["DB_USER"],
                password=os.environ["DB_PASSWORD"],
                connect_timeout=5,
            ),
            timeout=6,
        )

        async with connection.cursor() as cursor:
            await asyncio.wait_for(
                cursor.execute("SELECT 1"),
                timeout=3,
            )
            row = await asyncio.wait_for(
                cursor.fetchone(),
                timeout=3,
            )
        
            if row != (1,):
                return "offline"
        
        return "online"

    except (Exception, asyncio.TimeoutError):
        return "offline"

    finally:
        if connection is not None:
            try:
                await asyncio.wait_for(connection.close(), timeout=2)
            except Exception:
                pass