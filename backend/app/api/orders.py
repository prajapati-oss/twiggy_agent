import asyncio
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user
from app.database.session import SessionLocal, get_db
from app.models.user import User
from app.schemas.commerce import CancelOrderRequest, OrderOut, OrderPreviewOut, PlaceOrderRequest
from app.services.confirmation_service import preview_order
from app.services.delivery_service import TERMINAL_STATUSES
from app.services.order_service import (
    cancel_order_for_user,
    get_order_for_user,
    list_orders_for_user,
    place_order,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/preview", response_model=OrderPreviewOut)
def create_order_preview(
    active_budget: Optional[float] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewOut:
    return preview_order(db=db, user=current_user, active_budget=active_budget)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def submit_order(
    payload: PlaceOrderRequest,
    active_budget: Optional[float] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    return place_order(
        db=db,
        user=current_user,
        confirmation_id=payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
        active_budget=active_budget,
    )


@router.get("", response_model=List[OrderOut])
def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[OrderOut]:
    return list_orders_for_user(db=db, user=current_user)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    return get_order_for_user(db=db, user=current_user, order_id=order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    payload: Optional[CancelOrderRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    reason = payload.reason if payload else None
    return cancel_order_for_user(db=db, user=current_user, order_id=order_id, reason=reason)


@router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user),
) -> EventSourceResponse:
    async def event_generator():
        last_status = None
        last_event_count = 0
        while True:
            with SessionLocal() as db:
                user_obj = db.get(User, current_user.id)
                order_out = get_order_for_user(db, user_obj, order_id)
                if order_out.order_status != last_status or len(order_out.events) != last_event_count:
                    last_status = order_out.order_status
                    last_event_count = len(order_out.events)
                    yield {
                        "event": "order_update",
                        "data": order_out.model_dump_json(),
                    }
                if order_out.order_status in TERMINAL_STATUSES:
                    yield {
                        "event": "order_complete",
                        "data": json.dumps({"order_id": order_id, "status": order_out.order_status}),
                    }
                    break
            await asyncio.sleep(3)

    return EventSourceResponse(event_generator())
