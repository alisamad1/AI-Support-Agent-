import json
import sqlite3
from pathlib import Path
from typing import Annotated, Literal, TypedDict
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from app.config import settings
from app.guardrails import is_likely_angry, mask_pii
from app import store_db

CHECKPOINT_DB = Path(__file__).resolve().parent.parent / "data" / "checkpoints.db"

SYSTEM_PROMPT = """You are a helpful, concise online store support agent.
- Use `get_order_status` for order lookups or tracking questions.
- Use `search_policy` before stating return, refund, or shipping policies.
- Use `create_return` only when the customer wants to return items and provides an order ID, SKU, and reason.
- Use `escalate_to_human` when a refund exceeds policy limits, the customer is angry/demanding a human, or an exception is needed.
- Politely refuse off-topic requests unrelated to this online store.
"""

POLICIES = [
    {"id": "POL-RET", "topic": "returns", "text": f"Eligible items can be returned within {settings.return_window_days} days of delivery."},
    {"id": "POL-REF", "topic": "refunds", "text": f"Returns up to ${settings.max_auto_refund:.2f} auto-approve; higher amounts require specialist review."},
    {"id": "POL-SHP", "topic": "shipping", "text": "Orders ship within 1 business day and arrive in 3-5 business days."},
]


@tool
def get_order_status(order_id: str) -> str:
    """Fetch order status, delivery age, and line items by order ID."""
    order = store_db.get_order(order_id)
    if not order:
        return json.dumps({"ok": False, "error": {"code": "ORDER_NOT_FOUND", "message": f"Order {order_id} not found."}})
    return json.dumps({"ok": True, "data": order})


@tool
def search_policy(query: str, topic: Literal["returns", "refunds", "shipping"] | None = None) -> str:
    """Search store policies for returns, refunds, or shipping."""
    words = set(query.lower().split())
    matches = []
    for doc in POLICIES:
        if topic and doc["topic"] != topic:
            continue
        score = len(words & set(doc["text"].lower().split()))
        matches.append((score, doc))
    matches.sort(key=lambda x: x[0], reverse=True)
    return json.dumps({"ok": True, "data": [m[1] for m in matches[:2]]})


@tool
def create_return(order_id: str, reason: str, sku: str, qty: int = 1) -> str:
    """Create a return if within the return window and auto-refund cap."""
    order = store_db.get_order(order_id)
    if not order:
        return json.dumps({"ok": False, "error": {"code": "ORDER_NOT_FOUND", "message": "Order not found."}})
    if order["days_since_delivery"] > settings.return_window_days:
        return json.dumps({"ok": False, "error": {"code": "WINDOW_EXPIRED", "message": "Return window expired."}})
    item = next((i for i in order["items"] if i["sku"] == sku.upper()), None)
    if not item:
        return json.dumps({"ok": False, "error": {"code": "SKU_NOT_IN_ORDER", "message": "SKU not found on order."}})
    refund_amount = item["unit_price"] * qty
    safe_reason = mask_pii(reason)
    if refund_amount > settings.max_auto_refund:
        return json.dumps({
            "ok": False,
            "error": {"code": "REFUND_ABOVE_THRESHOLD", "message": f"Refund ${refund_amount:.2f} exceeds ${settings.max_auto_refund:.2f}."},
            "requires_escalation": True,
            "order_id": order["order_id"],
            "refund_amount": refund_amount,
        })
    return_id = store_db.record_return(order["order_id"], sku, qty, safe_reason, refund_amount, "approved")
    return json.dumps({
        "ok": True,
        "data": {"return_id": return_id, "order_id": order["order_id"], "refund_amount": refund_amount, "status": "approved"},
    })


@tool
def escalate_to_human(reason: str, summary: str, order_id: str | None = None, session_id: str = "unknown") -> str:
    """Escalate conversation to a human support agent with a concise summary."""
    record = store_db.record_escalation(
        session_id=session_id,
        reason=reason,
        summary=mask_pii(summary),
        order_id=order_id,
        priority="high",
    )
    return json.dumps({"ok": True, "data": record})


TOOLS = [get_order_status, search_policy, create_return, escalate_to_human]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}


class SupportState(TypedDict):
    session_id: str
    messages: Annotated[list[BaseMessage], add_messages]
    steps: int
    escalate: bool
    escalation_reason: str | None


def intake_node(state: SupportState) -> SupportState:
    next_steps = state["steps"] + 1
    last_human = next((m.content for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), "")
    angry = is_likely_angry(str(last_human))
    over_cap = next_steps > settings.max_steps
    escalate = state["escalate"] or angry or over_cap
    reason = state["escalation_reason"] or ("angry_customer" if angry else ("step_cap_exceeded" if over_cap else None))
    store_db.log_trace_event(state["session_id"], "intake", {"step": next_steps, "angry": angry, "escalate": escalate})
    return {**state, "steps": next_steps, "escalate": escalate, "escalation_reason": reason}


def decide_node(state: SupportState) -> SupportState:
    use_openrouter = bool(settings.openrouter_api_key)
    api_key = settings.openrouter_api_key if use_openrouter else settings.openai_api_key
    base_url = settings.openrouter_base_url if use_openrouter else None
    model = settings.openai_model
    if use_openrouter and "/" not in model:
        model = f"openai/{model}"

    llm = ChatOpenAI(
        model=model,
        temperature=0.1,
        api_key=api_key,
        base_url=base_url,
    ).bind_tools(TOOLS)
    response = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
    store_db.log_trace_event(
        state["session_id"],
        "decide",
        {"tool_calls": [c["name"] for c in getattr(response, "tool_calls", [])]},
    )
    return {**state, "messages": [response]}


def act_node(state: SupportState) -> SupportState:
    last_msg = state["messages"][-1]
    tool_messages: list[ToolMessage] = []
    escalate = state["escalate"]
    reason = state["escalation_reason"]

    if isinstance(last_msg, AIMessage) and last_msg.tool_calls:
        for call in last_msg.tool_calls:
            tool_fn = TOOLS_BY_NAME.get(call["name"])
            args = dict(call["args"])
            if call["name"] == "escalate_to_human":
                args.setdefault("session_id", state["session_id"])
            if not tool_fn:
                raw = json.dumps({"ok": False, "error": {"code": "UNKNOWN_TOOL", "message": "Tool not found."}})
            else:
                raw = tool_fn.invoke(args)
                parsed = json.loads(raw)
                if parsed.get("requires_escalation"):
                    escalate = True
                    reason = "refund_above_threshold"
            store_db.log_trace_event(state["session_id"], "tool_call", {"tool": call["name"], "output": json.loads(raw)})
            tool_messages.append(ToolMessage(content=raw, tool_call_id=call["id"]))

    return {**state, "messages": tool_messages, "escalate": escalate, "escalation_reason": reason}


def escalate_node(state: SupportState) -> SupportState:
    record = store_db.record_escalation(
        session_id=state["session_id"],
        reason=state["escalation_reason"] or "policy_or_guardrail",
        summary=f"Session {state['session_id']} escalated ({state['escalation_reason']}).",
    )
    store_db.log_trace_event(state["session_id"], "escalated", record)
    return {
        **state,
        "messages": [AIMessage(content=f"I've escalated this to a specialist for you. Ticket ID: {record['escalation_id']}.")],
    }


def route_after_intake(state: SupportState) -> str:
    return "escalate" if state["escalate"] else "decide"


def route_after_decide(state: SupportState) -> str:
    last_msg = state["messages"][-1]
    if isinstance(last_msg, AIMessage) and last_msg.tool_calls:
        return "act"
    return END


def route_after_act(state: SupportState) -> str:
    if state["escalate"] or state["steps"] >= settings.max_steps:
        return "escalate"
    return "decide"


def build_support_graph():
    CHECKPOINT_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CHECKPOINT_DB, check_same_thread=False)
    checkpointer = SqliteSaver(conn)

    graph = StateGraph(SupportState)
    graph.add_node("intake", intake_node)
    graph.add_node("decide", decide_node)
    graph.add_node("act", act_node)
    graph.add_node("escalate", escalate_node)

    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", route_after_intake, {"escalate": "escalate", "decide": "decide"})
    graph.add_conditional_edges("decide", route_after_decide, {"act": "act", END: END})
    graph.add_conditional_edges("act", route_after_act, {"escalate": "escalate", "decide": "decide"})
    graph.add_edge("escalate", END)
    return graph.compile(checkpointer=checkpointer)