import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "chatops.db"


def initialize_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                message_id TEXT PRIMARY KEY,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def claim_event(message_id):
    if not message_id:
        return False

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO processed_events (message_id)
            VALUES (?)
            """,
            (message_id,)
        )

        return cursor.rowcount == 1


def release_event(message_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM processed_events WHERE message_id = ?",
            (message_id,)
        )


if __name__ == "__main__":
    initialize_database()
    print("ChatOps event database initialized successfully")