from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant
from app.models.user import UserProfile
from app.schemas.commerce import DishOut
from app.services.food_trust_service import get_food_trust_status


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    user_profile: Optional[UserProfile] = None,
    query: Optional[str] = None,
    veg_only: Optional[bool] = None,
    jain_only: Optional[bool] = None,
    max_price: Optional[float] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    safe_only: bool = False,
) -> List[DishOut]:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )

    q = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if query:
        q = q.filter(func.lower(Dish.name).contains(query.strip().lower()))
    if veg_only is True:
        q = q.filter(Dish.veg_type == "veg")
    if jain_only is True:
        q = q.filter(Dish.jain_friendly.is_(True))
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)
    if min_spice is not None:
        q = q.filter(Dish.spice_level >= min_spice)
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= max_spice)

    dishes = q.order_by(Dish.rating.desc(), Dish.price.asc()).all()

    results: List[DishOut] = []
    for d in dishes:
        trust = get_food_trust_status(
            dish_veg_type=d.veg_type,
            dish_jain_friendly=d.jain_friendly,
            dish_allergens=d.allergens,
            user_diet=user_profile.diet if user_profile else None,
            user_allergens=user_profile.allergens if user_profile else None,
        )
        if safe_only and user_profile and not trust.allowed_for_cart:
            continue
        out = DishOut.model_validate(d)
        out.trust_status = trust.status
        out.trust_reason = trust.reason
        results.append(out)

    return results
