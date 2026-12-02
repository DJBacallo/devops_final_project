import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent / "chatops.db"


def initialize_tickets():
    """Create or upgrade the help desk ticket table."""

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_number TEXT UNIQUE,
                requester_id TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                created_at TEXT NOT NULL,
                message_id TEXT UNIQUE
            )
        """)

        # Upgrade an existing database without
        # deleting previously created tickets.
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(tickets)"
            )
        }

        if "message_id" not in columns:
            conn.execute("""
                ALTER TABLE tickets
                ADD COLUMN message_id TEXT
            """)

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_tickets_message_id
            ON tickets(message_id)
        """)


def get_ticket_by_message(message_id):
    """Find a ticket created by a Webex message."""

    if not message_id:
        return None

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute(
            """
            SELECT ticket_number,
                   requester_id,
                   description,
                   status,
                   created_at,
                   message_id
            FROM tickets
            WHERE message_id = ?
            """,
            (message_id,)
        ).fetchone()

    return dict(row) if row else None


def create_ticket(requester_id, description, message_id=None):
    """Create a ticket, preventing duplicate Webex requests."""

    if not requester_id or not requester_id.strip():
        raise ValueError("Requester ID is required")

    if not description or not description.strip():
        raise ValueError("Ticket description is required")

    description = description.strip()

    if len(description) > 1000:
        raise ValueError(
            "Ticket description cannot exceed 1000 characters"
        )

    created_at = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        # Use an immediate transaction to serialize
        # concurrent ticket creation requests.
        conn.execute("BEGIN IMMEDIATE")

        if message_id:
            existing = conn.execute(
                """
                SELECT ticket_number,
                       requester_id,
                       description,
                       status,
                       created_at,
                       message_id
                FROM tickets
                WHERE message_id = ?
                """,
                (message_id,)
            ).fetchone()

            if existing:
                return dict(existing)

        cursor = conn.execute(
            """
            INSERT INTO tickets (
                requester_id,
                description,
                created_at,
                message_id
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                requester_id,
                description,
                created_at,
                message_id
            )
        )

        ticket_id = cursor.lastrowid
        ticket_number = f"TKT-{ticket_id:05d}"

        conn.execute(
            """
            UPDATE tickets
            SET ticket_number = ?
            WHERE id = ?
            """,
            (ticket_number, ticket_id)
        )

    return {
        "ticket_number": ticket_number,
        "requester_id": requester_id,
        "description": description,
        "status": "Open",
        "created_at": created_at,
        "message_id": message_id
    }


def get_ticket(ticket_number):
    """Retrieve a ticket by ticket number."""

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute(
            """
            SELECT ticket_number,
                   requester_id,
                   description,
                   status,
                   created_at,
                   message_id
            FROM tickets
            WHERE ticket_number = ?
            """,
            (ticket_number,)
        ).fetchone()

    return dict(row) if row else None


def list_tickets():
    """List all tickets, newest first."""

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            """
            SELECT ticket_number,
                   requester_id,
                   description,
                   status,
                   created_at,
                   message_id
            FROM tickets
            ORDER BY id DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":
    initialize_tickets()
    print("Help desk ticket database initialized successfully")