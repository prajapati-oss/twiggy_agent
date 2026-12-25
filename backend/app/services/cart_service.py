from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.cart import Cart, CartItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User, UserProfile
from app.schemas.commerce import CartItemOut, CartOut
from app.services.guardrail_service import check_budget, validate_dish_for_user
from app.utils.normalization import calculate_eta_minutes


def get_or_create_active_cart(db: Session, user_id: str) -> Cart:
    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user_id, Cart.status == "active")
        .order_by(Cart.created_at.desc())
        .first()
    )
    if not cart:
        cart = Cart(user_id=user_id, status="active")
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def serialize_cart(db: Session, cart: Cart, user_profile: Optional[UserProfile] = None) -> CartOut:
    items_out: List[CartItemOut] = []
    subtotal = 0.0
    max_prep = 0
    warnings: List[str] = []

    for item in cart.items:
        dish = item.dish or db.get(Dish, item.dish_id)
        if not dish:
            continue
        line_sub = round(item.unit_price * item.quantity, 2)
        subtotal += line_sub
        max_prep = max(max_prep, dish.prep_minutes)
        items_out.append(
            CartItemOut(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens or [],
                quantity=item.quantity,
                unit_price=item.unit_price,
                subtotal=line_sub,
            )
        )

    subtotal = round(subtotal, 2)
    delivery_fee = 0.0
    tax_amount = 0.0
    total_amount = round(subtotal + delivery_fee + tax_amount, 2)

    restaurant_name = None
    eta = None
    eta_exact = None
    if cart.restaurant_id:
        rest = cart.restaurant or db.get(Restaurant, cart.restaurant_id)
        if rest:
            restaurant_name = rest.name
            if not rest.is_open:
                warnings.append(f"Restaurant '{rest.name}' is currently closed.")
            settings = get_settings()
            eta, eta_exact, _ = calculate_eta_minutes(
                prep_minutes=max_prep or 15,
                rest_lat=rest.lat,
                rest_lng=rest.lng,
                user_lat=user_profile.latitude if user_profile else None,
                user_lng=user_profile.longitude if user_profile else None,
                user_city=user_profile.city if user_profile else rest.city,
                speed_kmph=settings.DELIVERY_AVERAGE_SPEED_KMPH,
                overhead_minutes=settings.DELIVERY_FIXED_OVERHEAD_MINUTES,
            )

    if total_amount > get_settings().ORDER_HIGH_VALUE_THRESHOLD:
        warnings.append(
            f"Order total ₹{total_amount:.2f} exceeds ₹{get_settings().ORDER_HIGH_VALUE_THRESHOLD:.0f} and requires additional explicit confirmation."
        )

    return CartOut(
        id=cart.id,
        user_id=cart.user_id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=restaurant_name,
        items=items_out,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax_amount=tax_amount,
        total_amount=total_amount,
        estimated_delivery_minutes=eta,
        eta_is_exact=eta_exact,
        warnings=warnings,
    )


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    active_budget: Optional[float] = None,
) -> CartOut:
    if quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be at least 1.")

    dish = db.get(Dish, dish_id)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Dish '{dish_id}' not found.")
    if not dish.is_available:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Dish '{dish.name}' is currently unavailable.")

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{restaurant.name if restaurant else dish.restaurant_id}' is currently closed.",
        )

    profile = user.profile
    guardrail = validate_dish_for_user(
        dish_veg_type=dish.veg_type,
        dish_jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
        user_diet=profile.diet if profile else None,
        user_allergens=profile.allergens if profile else None,
    )
    if not guardrail.allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=guardrail.reason)

    cart = get_or_create_active_cart(db, user.id)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your cart contains items from another restaurant. Clear the cart before ordering from a different restaurant.",
        )

    # Calculate projected total for budget validation
    current_total = sum(i.unit_price * i.quantity for i in cart.items)
    projected_total = round(current_total + dish.price * quantity, 2)
    budget_check = check_budget(
        projected_total=projected_total,
        default_budget=profile.default_budget if profile else None,
        active_budget=active_budget,
    )
    if not budget_check.allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=budget_check.reason)

    cart.restaurant_id = dish.restaurant_id
    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing_item:
        existing_item.quantity += quantity
        existing_item.unit_price = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
        )

    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile)


def update_cart_item(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int,
    active_budget: Optional[float] = None,
) -> CartOut:
    cart = get_or_create_active_cart(db, user.id)
    item = next((i for i in cart.items if i.dish_id == dish_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Dish '{dish_id}' is not in your cart.")

    if quantity <= 0:
        db.delete(item)
        db.flush()
        db.refresh(cart)
        if not cart.items:
            cart.restaurant_id = None
    else:
        profile = user.profile
        other_total = sum(i.unit_price * i.quantity for i in cart.items if i.dish_id != dish_id)
        projected_total = round(other_total + item.unit_price * quantity, 2)
        budget_check = check_budget(
            projected_total=projected_total,
            default_budget=profile.default_budget if profile else None,
            active_budget=active_budget,
        )
        if not budget_check.allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=budget_check.reason)
        item.quantity = quantity

    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, user.profile)


def remove_cart_item(db: Session, user: User, dish_id: str) -> CartOut:
    return update_cart_item(db, user, dish_id, quantity=0)


def clear_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_active_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, user.profile)
