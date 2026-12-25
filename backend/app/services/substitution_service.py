from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.cart import CartItem
from app.models.restaurant import Dish
from app.models.user import User
from app.services.cart_service import get_or_create_active_cart, serialize_cart
from app.services.food_trust_service import get_food_trust_status
from app.services.guardrail_service import check_budget


def find_substitutions_for_cart_item(
    db: Session,
    user: User,
    target_dish_id: Optional[str] = None,
    cheaper: bool = False,
    less_spicy: bool = False,
    same_restaurant: bool = True,
    limit: int = 5,
) -> Dict[str, Any]:
    cart = get_or_create_active_cart(db, user.id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your cart is empty.")

    target_item: Optional[CartItem] = None
    if target_dish_id:
        target_item = next((i for i in cart.items if i.dish_id == target_dish_id), None)
    if not target_item:
        target_item = cart.items[-1]

    orig_dish = db.get(Dish, target_item.dish_id)
    if not orig_dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original dish not found.")

    profile = user.profile
    q = db.query(Dish).filter(Dish.id != orig_dish.id, Dish.is_available.is_(True))
    if same_restaurant:
        q = q.filter(Dish.restaurant_id == orig_dish.restaurant_id)
    if cheaper:
        q = q.filter(Dish.price < orig_dish.price)
    if less_spicy:
        q = q.filter(Dish.spice_level < orig_dish.spice_level)

    candidates = q.all()
    alternatives: List[Dict[str, Any]] = []

    for d in candidates:
        trust = get_food_trust_status(
            dish_veg_type=d.veg_type,
            dish_jain_friendly=d.jain_friendly,
            dish_allergens=d.allergens,
            user_diet=profile.diet if profile else None,
            user_allergens=profile.allergens if profile else None,
        )
        if not trust.allowed_for_cart:
            continue

        other_total = sum(i.unit_price * i.quantity for i in cart.items if i.dish_id != orig_dish.id)
        projected = round(other_total + d.price * target_item.quantity, 2)
        budget_ok = check_budget(projected, profile.default_budget if profile else None).allowed
        if not budget_ok:
            continue

        alternatives.append(
            {
                "dish_id": d.id,
                "name": d.name,
                "restaurant_id": d.restaurant_id,
                "price": d.price,
                "price_diff": round(d.price - orig_dish.price, 2),
                "spice_level": d.spice_level,
                "spice_diff": d.spice_level - orig_dish.spice_level,
                "rating": d.rating,
                "trust_status": trust.status,
            }
        )

    alternatives.sort(key=lambda a: (a["price"] if cheaper else -a["rating"], a["spice_level"]))

    return {
        "original_dish": {
            "dish_id": orig_dish.id,
            "name": orig_dish.name,
            "price": orig_dish.price,
            "spice_level": orig_dish.spice_level,
            "quantity": target_item.quantity,
        },
        "alternatives": alternatives[:limit],
    }


def replace_cart_item(
    db: Session,
    user: User,
    old_dish_id: str,
    new_dish_id: str,
) -> Dict[str, Any]:
    cart = get_or_create_active_cart(db, user.id)
    old_item = next((i for i in cart.items if i.dish_id == old_dish_id), None)
    if not old_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{old_dish_id}' is not in your cart.",
        )

    new_dish = db.get(Dish, new_dish_id)
    if not new_dish or not new_dish.is_available:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Dish '{new_dish_id}' is unavailable.")

    if cart.restaurant_id and new_dish.restaurant_id != cart.restaurant_id and len(cart.items) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Replacement dish must be from the same restaurant while other items are in the cart.",
        )

    profile = user.profile
    trust = get_food_trust_status(
        dish_veg_type=new_dish.veg_type,
        dish_jain_friendly=new_dish.jain_friendly,
        dish_allergens=new_dish.allergens,
        user_diet=profile.diet if profile else None,
        user_allergens=profile.allergens if profile else None,
    )
    if not trust.allowed_for_cart:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=trust.reason)

    qty = old_item.quantity
    other_total = sum(i.unit_price * i.quantity for i in cart.items if i.dish_id != old_dish_id)
    projected_total = round(other_total + new_dish.price * qty, 2)
    budget_res = check_budget(projected_total, profile.default_budget if profile else None)
    if not budget_res.allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=budget_res.reason)

    # Update in place or merge if new_dish_id already exists in cart (no duplicates)
    existing_new = next((i for i in cart.items if i.dish_id == new_dish_id), None)
    if existing_new:
        existing_new.quantity += qty
        existing_new.unit_price = new_dish.price
        db.delete(old_item)
    else:
        old_item.dish_id = new_dish.id
        old_item.unit_price = new_dish.price

    cart.restaurant_id = new_dish.restaurant_id
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile).model_dump()
