import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "store.db"


def log_trace_event(session_id: str, event_type: str, payload: dict[str, Any]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO trace_events (session_id, event_type, payload_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, event_type, json.dumps(payload), now),
        )
    conn.close()


def get_order(order_id: str) -> dict[str, Any] | None:
    conn = get_connection()
    row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id.upper(),)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "order_id": row["order_id"],
        "customer_id": row["customer_id"],
        "status": row["status"],
        "days_since_delivery": row["days_since_delivery"],
        "items": json.loads(row["items_json"]),
    }


def record_return(
    order_id: str, sku: str, qty: int, reason: str, refund_amount: float, status: str
) -> str:
    return_id = f"RET-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO returns (return_id, order_id, sku, qty, reason, refund_amount, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (return_id, order_id.upper(), sku.upper(), qty, reason, refund_amount, status, now),
        )
    conn.close()
    return return_id


def record_escalation(
    session_id: str,
    reason: str,
    summary: str,
    order_id: str | None = None,
    priority: str = "high",
) -> dict[str, Any]:
    escalation_id = f"ESC-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO escalations (escalation_id, session_id, order_id, reason, priority, summary, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'queued', ?)
            """,
            (escalation_id, session_id, order_id, reason, priority, summary, now),
        )
    conn.close()
    return {
        "escalation_id": escalation_id,
        "session_id": session_id,
        "order_id": order_id,
        "reason": reason,
        "priority": priority,
        "summary": summary,
        "status": "queued",
    }


def list_escalations() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM escalations ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_session_traces(session_id: str) -> list[dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM trace_events WHERE session_id = ? ORDER BY id ASC",
        (session_id,),
    ).fetchall()
    conn.close()
    return [
        {
            "id": r["id"],
            "session_id": r["session_id"],
            "event_type": r["event_type"],
            "payload": json.loads(r["payload_json"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]

def get_order(order_id: str) -> dict[str, Any] | None:
    conn = get_connection()
    row = conn.execute("SELECT * FROM orders where order_id = ?", (order_id.upper(),)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "order_id": row["order_id"],
        "customer_id": row["customer_id"],
        "status": row["status"],
        "days_since_delivery": row["days_since_delivery"],
        "items": json.loads(row["items_json"])
    }


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                status TEXT NOT NULL,
                days_since_delivery INTEGER NOT NULL,
                items_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS returns (
                return_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                sku TEXT NOT NULL,
                qty INTEGER NOT NULL,
                reason TEXT NOT NULL,
                refund_amount REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS escalations (
                escalation_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                order_id TEXT,
                reason TEXT NOT NULL,
                priority TEXT NOT NULL,
                summary TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS trace_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        seed_orders = [
            (
                "ORD-1001",
                "CUST-101",
                "delivered",
                6,
                json.dumps([{"sku": "TEE-WHT-M", "title": "Heavyweight Tee", "qty": 1, "unit_price": 45.0}]),
            ),
            (
                "ORD-1002",
                "CUST-102",
                "delivered",
                4,
                json.dumps([{"sku": "COAT-NAV-L", "title": "Wool Overcoat", "qty": 1, "unit_price": 240.0}]),
            ),
            (
                "ORD-1003",
                "CUST-103",
                "delivered",
                45,
                json.dumps([{"sku": "CAP-BLK-OS", "title": "Structured Cap", "qty": 1, "unit_price": 35.0}]),
            ),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO orders (order_id, customer_id, status, days_since_delivery, items_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            seed_orders,
        )
    conn.close()