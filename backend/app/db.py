import json
import sqlite3
from datetime import datetime, timezone
from typing import Any
from .config import STORE_DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(STORE_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                days_since_delivery INTEGER NOT NULL,
                sku TEXT NOT NULL,
                item_name TEXT NOT NULL,
                unit_price REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS escalations (
                escalation_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                order_id TEXT,
                reason TEXT NOT NULL,
                summary TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'high',
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS traces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                node TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        seed_orders = [
            ("ORD-1001", "delivered", 5, "TEE-BLK-M", "Core Tee", 45.0),
            ("ORD-1002", "delivered", 8, "COAT-NAV-L", "Navy Coat", 220.0),
            ("ORD-1003", "delivered", 42, "SHOE-WHT-9", "Runner", 95.0),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO orders
            (order_id, status, days_since_delivery, sku, item_name, unit_price)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            seed_orders,
        )
        conn.commit()


def get_order(order_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE UPPER(order_id) = UPPER(?)",
            (order_id.strip(),),
        ).fetchone()
        return dict(row) if row else None


def create_escalation(
    session_id: str, order_id: str | None, reason: str, summary: str
) -> dict[str, Any]:
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM escalations").fetchone()[0]
        esc_id = f"ESC-{1001 + count}"
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO escalations
            (escalation_id, session_id, order_id, reason, summary, priority, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'high', 'open', ?)
            """,
            (esc_id, session_id, order_id, reason, summary, now),
        )
        conn.commit()
        return {
            "escalation_id": esc_id,
            "session_id": session_id,
            "order_id": order_id,
            "reason": reason,
            "summary": summary,
            "priority": "high",
            "status": "open",
            "created_at": now,
        }


def list_escalations() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM escalations ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


list_escalation = list_escalations


def log_trace(session_id: str, node: str, detail: dict[str, Any] | str) -> None:
    detail_str = detail if isinstance(detail, str) else json.dumps(detail)
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO traces (session_id, node, detail, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, node, detail_str, now),
        )
        conn.commit()


def get_traces(session_id: str) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, node, detail, created_at
            FROM traces
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT 50
            """,
            (session_id,),
        ).fetchall()
        return [dict(r) for r in rows]