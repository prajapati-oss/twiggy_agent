from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.order import DeliveryEvent, Order

ORDER_FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
TERMINAL_STATUSES = {"DELIVERED", "CANCELLED"}
CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}

STATUS_MESSAGES: Dict[str, str] = {
    "PLACED": "Order placed successfully.",
    "ACCEPTED": "Your order has been accepted by the restaurant.",
    "PREPARING": "Your food is being prepared.",
    "OUT_FOR_DELIVERY": "Your order is out for delivery.",
    "DELIVERED": "Your order has been delivered.",
    "CANCELLED": "Your order has been cancelled.",
}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def advance_order_if_due(db: Session, order: Order, now: Optional[datetime] = None) -> bool:
    if order.order_status in TERMINAL_STATUSES:
        return False
    current_time = now or datetime.now(timezone.utc)
    next_at = _ensure_utc(order.next_transition_at)
    if next_at is None or current_time < next_at:
        return False

    settings = get_settings()
    step_delta = timedelta(seconds=settings.DELIVERY_STEP_INTERVAL_SECONDS)
    changed = False

    while order.order_status not in TERMINAL_STATUSES:
        next_at = _ensure_utc(order.next_transition_at)
        if next_at is None or current_time < next_at:
            break
        try:
            idx = ORDER_FLOW.index(order.order_status)
        except ValueError:
            break
        if idx + 1 >= len(ORDER_FLOW):
            order.next_transition_at = None
            break

        next_status = ORDER_FLOW[idx + 1]
        order.order_status = next_status
        db.add(
            DeliveryEvent(
                order_id=order.id,
                status=next_status,
                message=STATUS_MESSAGES.get(next_status, f"Order status updated to {next_status}."),
                created_at=next_at,
            )
        )
        changed = True
        if next_status == "DELIVERED":
            order.next_transition_at = None
            break
        order.next_transition_at = next_at + step_delta

    if changed:
        db.commit()
        db.refresh(order)
    return changed


def advance_all_due_orders(db: Session) -> int:
    now = datetime.now(timezone.utc)
    active_orders = (
        db.query(Order)
        .filter(
            Order.order_status.notin_(list(TERMINAL_STATUSES)),
            Order.next_transition_at.isnot(None),
        )
        .all()
    )
    count = 0
    for order in active_orders:
        if advance_order_if_due(db, order, now=now):
            count += 1
    return count
