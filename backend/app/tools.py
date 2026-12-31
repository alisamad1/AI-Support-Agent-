import re
from typing import Any

from .db import create_escalation, get_order, log_trace

RETURN_WINDOW_DAYS = 30
AUTO_REFUND_CAP_USD = 150.0


def exact_order_id(text: str, history: list[dict[str, Any]] | None = None) -> str | None:
    match = re.search(r"\bORD-\d{4}\b", text, re.IGNORECASE)
    if match:
        return match.group(0).upper()

    if history:
        for prev in reversed(history):
            prev_match = re.search(r"\bORD-\d{4}\b", prev.get("content", ""), re.IGNORECASE)
            if prev_match:
                return match.group(0).upper()
    return None


def is_return_intent(text: str) -> bool:
    lowered = text.lower()
    keywords = (
        "return",
        "refund",
        "too small",
        "too large",
        "does not fit",
        "doesn't fit",
        "exchange",
    )
    return any(k in lowered for k in keywords)


def lookup_order_tool(session_id: str, order_id: str | None) -> dict[str, Any] | None:
    if not order_id:
        return None
    order = get_order(order_id)
    if order:
        log_trace(session_id, "order_lookup", order)
    return order


def evaluate_return_policy_tool(
    session_id: str,
    order: dict[str, Any],
    user_text: str,
) -> tuple[list[str], bool, str | None]:
    context_lines: list[str] = [
        f"Order {order['order_id']}: status={order['status']},"
        f"sku={order['sku']}, item={order['item_name']},"
        f"price=${order['unit_price']:.2f}, "
        f"days_since_delivery={order['days_since_delivery']}."
    ]

    if not is_return_intent(user_text):
        return context_lines, False, None

    days = int(order["days_since_delivery"])
    price = float(order['unit_price'])

    if days > RETURN_WINDOW_DAYS:
        log_trace(
            session_id,
            "policy_check",
            {"eligible": False, "reason": "outside_30_day_window", "days": days},
        )
        context_lines.append(
            f"Policy check: INELIGIBLE for return (delivered {days} days ago; exceeds {RETURN_WINDOW_DAYS}-day window)."
        )
        return context_lines, False, None

    if price > AUTO_REFUND_CAP_USD:
        esc = create_escalation(
            session_id=session_id,
            order_id=order['order_id'],
            reason="exceeds_auto_refund_cap",
            summary=(
                f"Return request for {order['sku']} (${price:.2f}) "
                f"exceeds ${AUTO_REFUND_CAP_USD:.0f} cap."
            ),
        )
        ticket_id = esc['escalation_id']
        log_trace(session_id, "escalate", esc)
        context_lines.append(
            f"Policy check: ESCALATED to human agent. Ticket ID: {ticket_id} "
            f"(exceeds ${AUTO_REFUND_CAP_USD:.0f} auto-refund cap)."
        )
        return context_lines, True, ticket_id

    log_trace(
        session_id,
        "policy_check",
        {"eligible": True, "auto_refund": True, "price": price},
    )
    context_lines.append(
        f"Policy check: ELIGIBLE for instant auto-return."
        f"(within {RETURN_WINDOW_DAYS} days and <= ${AUTO_REFUND_CAP_USD:.0f})."
    )
    return context_lines, False, None