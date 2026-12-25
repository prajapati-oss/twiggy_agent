import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.cart import Cart
from app.models.order import DeliveryEvent, Order, OrderConfirmation, OrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.schemas.commerce import OrderOut
from app.services.cart_service import serialize_cart
from app.services.confirmation_service import compute_cart_fingerprint
from app.services.delivery_service import CANCELLABLE_STATUSES, STATUS_MESSAGES, advance_order_if_due
from app.services.guardrail_service import check_budget, validate_dish_for_user


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_order(db: Session, order: Order) -> OrderOut:
    rest = order.restaurant or db.get(Restaurant, order.restaurant_id)
    out = OrderOut.model_validate(order)
    out.restaurant_name = rest.name if rest else None
    return out


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirmed: bool = False,
    active_budget: Optional[float] = None,
) -> OrderOut:
    settings = get_settings()
    now = datetime.now(timezone.utc)

    conf = (
        db.query(OrderConfirmation)
        .filter(OrderConfirmation.confirmation_id == confirmation_id)
        .first()
    )
    if not conf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid confirmation_id. Generate a new order preview first.",
        )

    if conf.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to use this confirmation_id.",
        )

    if conf.status == "used":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This confirmation_id has already been used.",
        )

    if conf.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Confirmation is no longer valid (status: {conf.status}).",
        )

    if _ensure_utc(conf.expires_at) <= now:
        conf.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation has expired. Please preview your order again.",
        )

    cart = db.get(Cart, conf.cart_id)
    if not cart or cart.user_id != user.id or cart.status != "active" or not cart.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty or no longer active.",
        )

    profile = user.profile
    delivery_address = profile.address if profile else "Default Address"
    current_fingerprint = compute_cart_fingerprint(db, cart, delivery_address)
    if current_fingerprint != conf.cart_fingerprint:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart, prices, or delivery address changed after preview. Please preview your order again.",
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name if restaurant else cart.restaurant_id}' is currently closed.",
        )

    for item in cart.items:
        dish = db.get(Dish, item.dish_id)
        if not dish or not dish.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{dish.name if dish else item.dish_id}' is no longer available.",
            )
        guard = validate_dish_for_user(
            dish_veg_type=dish.veg_type,
            dish_jain_friendly=dish.jain_friendly,
            dish_allergens=dish.allergens,
            user_diet=profile.diet if profile else None,
            user_allergens=profile.allergens if profile else None,
        )
        if not guard.allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=guard.reason)

    cart_out = serialize_cart(db, cart, profile)
    budget_res = check_budget(
        projected_total=cart_out.total_amount,
        default_budget=profile.default_budget if profile else None,
        active_budget=active_budget,
    )
    if not budget_res.allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=budget_res.reason)

    if cart_out.total_amount > settings.ORDER_HIGH_VALUE_THRESHOLD and not high_value_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order total ₹{cart_out.total_amount:.2f} exceeds ₹{settings.ORDER_HIGH_VALUE_THRESHOLD:.0f}. "
                "Additional explicit confirmation is required."
            ),
        )

    # Atomic single-use claim to prevent concurrent duplicate order placement
    claim_stmt = (
        update(OrderConfirmation)
        .where(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.status == "pending",
        )
        .values(
            status="used",
            used_at=now,
            high_value_confirmed=high_value_confirmed,
        )
    )
    res = db.execute(claim_stmt)
    if res.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation has already been used or invalidated.",
        )

    order_id = f"ORD-{secrets.token_hex(5).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation_id,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax_amount=cart_out.tax_amount,
        total_amount=cart_out.total_amount,
        delivery_address=delivery_address,
        order_status="PLACED",
        estimated_delivery_minutes=cart_out.estimated_delivery_minutes or 25,
        next_transition_at=now + timedelta(seconds=settings.DELIVERY_STEP_INTERVAL_SECONDS),
    )
    db.add(order)
    db.flush()

    for ci in cart_out.items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=ci.dish_id,
                dish_name_snapshot=ci.dish_name,
                quantity=ci.quantity,
                unit_price=ci.unit_price,
                subtotal=ci.subtotal,
            )
        )

    db.add(
        DeliveryEvent(
            order_id=order.id,
            status="PLACED",
            message=STATUS_MESSAGES["PLACED"],
            created_at=now,
        )
    )

    cart.status = "ordered"
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


def get_order_for_user(db: Session, user: User, order_id: str) -> OrderOut:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order '{order_id}' not found.")
    if order.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this order.")
    advance_order_if_due(db, order)
    return _serialize_order(db, order)


def list_orders_for_user(db: Session, user: User) -> List[OrderOut]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    for o in orders:
        advance_order_if_due(db, o)
    return [_serialize_order(db, o) for o in orders]


def cancel_order_for_user(
    db: Session,
    user: User,
    order_id: str,
    reason: Optional[str] = None,
) -> OrderOut:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order '{order_id}' not found.")
    if order.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to cancel this order.")

    advance_order_if_due(db, order)
    if order.order_status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order cannot be cancelled in status '{order.order_status}'.",
        )

    order.order_status = "CANCELLED"
    order.next_transition_at = None
    order.cancellation_reason = reason or "Cancelled by user."
    db.add(
        DeliveryEvent(
            order_id=order.id,
            status="CANCELLED",
            message=f"Order cancelled: {order.cancellation_reason}",
        )
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)
