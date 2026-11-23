import os
import psycopg

def get_db_connection():
    password = os.environ["DB_PASSWORD"]
    return psycopg.AsyncConnection.connect(
        host=os.getenv("DB_HOST", "virtual-ai-postgres"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "virtual_ai"),
        user=os.getenv("DB_USER", "virtual_ai"),
        password=password,
        connect_timeout=5,
    )
