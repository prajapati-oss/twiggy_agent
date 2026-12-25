import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.cart import Cart
from app.models.order import OrderConfirmation
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.schemas.commerce import OrderPreviewOut
from app.services.cart_service import get_or_create_active_cart, serialize_cart
from app.services.guardrail_service import check_budget, validate_dish_for_user


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_cart_fingerprint(db: Session, cart: Cart, delivery_address: str) -> str:
    items_repr = []
    for item in sorted(cart.items, key=lambda x: x.dish_id):
        dish = db.get(Dish, item.dish_id)
        current_price = round(dish.price, 2) if dish else round(item.unit_price, 2)
        items_repr.append(
            {
                "dish_id": item.dish_id,
                "quantity": item.quantity,
                "unit_price": round(item.unit_price, 2),
                "current_price": current_price,
            }
        )
    payload = {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "delivery_address": delivery_address.strip(),
        "items": items_repr,
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def preview_order(db: Session, user: User, active_budget: Optional[float] = None) -> OrderPreviewOut:
    settings = get_settings()
    cart = get_or_create_active_cart(db, user.id)
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty. Add at least one dish before previewing an order.",
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name if restaurant else cart.restaurant_id}' is currently closed.",
        )

    profile = user.profile
    delivery_address = profile.address if profile else "Default Address"

    for item in cart.items:
        dish = db.get(Dish, item.dish_id)
        if not dish or not dish.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{dish.name if dish else item.dish_id}' is no longer available.",
            )
        if round(dish.price, 2) != round(item.unit_price, 2):
            item.unit_price = dish.price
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

    fingerprint = compute_cart_fingerprint(db, cart, delivery_address)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ORDER_CONFIRMATION_TTL_MINUTES)
    confirmation_id = f"CONF-{secrets.token_hex(6).upper()}"

    conf = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        cart_fingerprint=fingerprint,
        total_amount=cart_out.total_amount,
        high_value_confirmed=False,
        status="pending",
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    requires_hv = cart_out.total_amount > settings.ORDER_HIGH_VALUE_THRESHOLD
    instructions = (
        f"Your order total is ₹{cart_out.total_amount:.2f}. "
        + (
            f"Because this exceeds ₹{settings.ORDER_HIGH_VALUE_THRESHOLD:.0f}, explicit high-value confirmation is required. "
            if requires_hv
            else ""
        )
        + f"Confirm with confirmation_id '{confirmation_id}' before {expires_at.isoformat()}."
    )

    return OrderPreviewOut(
        confirmation_id=confirmation_id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        delivery_address=delivery_address,
        items=cart_out.items,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax_amount=cart_out.tax_amount,
        total_amount=cart_out.total_amount,
        estimated_delivery_minutes=cart_out.estimated_delivery_minutes or 25,
        eta_is_exact=bool(cart_out.eta_is_exact),
        expires_at=expires_at,
        requires_high_value_confirmation=requires_hv,
        confirmation_instructions=instructions,
    )
