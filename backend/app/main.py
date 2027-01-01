import re
import time
import os
import traceback
from contextlib import asynccontextmanager
from typing import Any
from app.config import settings

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from .config import get_llm
from .db import (
    create_escalation,
    get_order,
    get_traces,
    init_db,
    list_escalations,
    log_trace,
)

# Simple in-memory conversation history per session_id
SESSION_HISTORY: dict[str, list[dict[str, str]]] = {}

SYSTEM_PROMPT = """You are a concise, helpful e-commerce AI Support Agent.
Rules:
1. Return window is 30 days from delivery.
2. Auto-refund cap is $150. Any return over $150 MUST be escalated to a human agent.
3. Always cite the exact order ID, item SKU, price, and days since delivery when provided in context.
4. Keep answers clear, polite, and under 4 sentences."""

raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allow_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]


def extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    parts.append(block["text"])
                elif (
                    isinstance(block.get("text"), str)
                    and block.get("type") != "reasoning"
                ):
                    parts.append(block["text"])
        return "\n".join(p.strip() for p in parts if p.strip())
    return str(content).strip()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Support Agent API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str
    escalated: bool = False
    ticket_id: str | None = None
    latency_ms: int


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok"}


@app.get("/api/escalations")
def api_escalations() -> list[dict[str, Any]]:
    return list_escalations()


@app.get("/api/sessions/{session_id}/traces")
def api_session_traces(session_id: str) -> list[dict[str, Any]]:
    return get_traces(session_id)


@app.post("/api/chat", response_model=ChatResponse)
async def api_chat(payload: ChatRequest) -> ChatResponse:
    start = time.perf_counter()
    session_id = payload.session_id.strip() or "default"
    user_text = payload.message.strip()

    try:
        log_trace(session_id, "receive_message", {"message": user_text})

        # Extract any ORD-XXXX order ID from current message or session history
        match = re.search(r"\bORD-\d{4}\b", user_text, re.IGNORECASE)
        history = SESSION_HISTORY.setdefault(session_id, [])

        order_id = match.group(0).upper() if match else None
        if not order_id:
            for prev in reversed(history):
                prev_match = re.search(r"\bORD-\d{4}\b", prev["content"], re.IGNORECASE)
                if prev_match:
                    order_id = prev_match.group(0).upper()
                    break

        order = get_order(order_id) if order_id else None
        context_lines: list[str] = []
        escalated = False
        ticket_id: str | None = None

        if order:
            log_trace(session_id, "order_lookup", order)
            context_lines.append(
                f"Order {order['order_id']}: status={order['status']}, "
                f"sku={order['sku']}, item={order['item_name']}, "
                f"price=${order['unit_price']:.2f}, "
                f"days_since_delivery={order['days_since_delivery']}."
            )

            wants_return = any(
                k in user_text.lower()
                for k in ["return", "refund", "too small", "does not fit", "doesn't fit"]
            )
            if wants_return:
                if order["days_since_delivery"] > 30:
                    context_lines.append(
                        "Policy check: INELIGIBLE for return (outside 30-day return window)."
                    )
                    log_trace(
                        session_id,
                        "policy_check",
                        {"eligible": False, "reason": "outside_30_day_window"},
                    )
                elif order["unit_price"] > 150:
                    esc = create_escalation(
                        session_id=session_id,
                        order_id=order["order_id"],
                        reason="exceeds_auto_refund_cap",
                        summary=f"Return request for {order['sku']} (${order['unit_price']:.2f}) exceeds $150 cap.",
                    )
                    escalated = True
                    ticket_id = esc["escalation_id"]
                    context_lines.append(
                        f"Policy check: ESCALATED to human agent. Ticket ID: {ticket_id} (exceeds $150 auto-refund cap)."
                    )
                    log_trace(session_id, "escalate", esc)
                else:
                    context_lines.append(
                        "Policy check: ELIGIBLE for instant auto-return (within 30 days and <= $150)."
                    )
                    log_trace(
                        session_id,
                        "policy_check",
                        {"eligible": True, "auto_refund": True},
                    )

        # Build prompt for Gemini
        recent_history = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in history[-6:]
        )
        prompt_parts = []
        if context_lines:
            prompt_parts.append("DATABASE CONTEXT:\n" + "\n".join(context_lines))
        if recent_history:
            prompt_parts.append("CONVERSATION HISTORY:\n" + recent_history)
        prompt_parts.append(f"USER MESSAGE:\n{user_text}")

        llm = get_llm()
        ai_msg = await llm.ainvoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content="\n\n".join(prompt_parts)),
            ]
        )
        reply_text = extract_text(ai_msg.content)

        # Save turn to session history
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": reply_text})

        latency_ms = int((time.perf_counter() - start) * 1000)
        log_trace(
            session_id,
            "llm_response",
            {"latency_ms": latency_ms, "escalated": escalated, "ticket_id": ticket_id},
        )

        return ChatResponse(
            reply=reply_text,
            escalated=escalated,
            ticket_id=ticket_id,
            latency_ms=latency_ms,
        )

    except Exception as exc:
        traceback.print_exc()
        log_trace(session_id, "error", f"{type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500, detail=f"{type(exc).__name__}: {exc}"
        ) from exc