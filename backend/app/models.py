from typing import Any, Literal
from pydantic import BaseModel, Field


class OrderRecord(BaseModel):
    order_id: str
    status: str
    sku: str
    item_name: str
    unit_price: float
    days_since_delivery: int


class PolicyDecision(BaseModel):
    order_id: str
    eligible: bool
    auto_refund: bool = False
    escalated: bool = False
    reason: str
    ticket_id: str | None = None


class EscalationRecord(BaseModel):
    escalation_id: str
    session_id: str
    order_id: str
    reason: str
    summary: str
    status: Literal["Open", "RESOLVED"] = "OPEN"


class TraceEvent(BaseModel):
    session_id: str
    step: str
    payload: dict[str, Any]


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    reply: str
    escalated: bool = False
    ticket_id: str | None = None
    latency_ms: int