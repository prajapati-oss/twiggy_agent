from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import calculate_eta_minutes


def generate_decision_passport(
    db: Session,
    user: User,
    dish_id: str,
) -> Dict[str, Any]:
    dish = db.get(Dish, dish_id)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Dish '{dish_id}' not found.")

    rest = db.get(Restaurant, dish.restaurant_id)
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    profile = user.profile
    settings = get_settings()
    trust = get_food_trust_status(
        dish_veg_type=dish.veg_type,
        dish_jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
        user_diet=profile.diet if profile else None,
        user_allergens=profile.allergens if profile else None,
    )

    eta, eta_exact, dist_km = calculate_eta_minutes(
        prep_minutes=dish.prep_minutes,
        rest_lat=rest.lat,
        rest_lng=rest.lng,
        user_lat=profile.latitude if profile else None,
        user_lng=profile.longitude if profile else None,
        user_city=profile.city if profile else rest.city,
        speed_kmph=settings.DELIVERY_AVERAGE_SPEED_KMPH,
        overhead_minutes=settings.DELIVERY_FIXED_OVERHEAD_MINUTES,
    )

    value_ratio = round(dish.rating / max(dish.price / 100.0, 0.5), 2)
    value_label = "Excellent Value" if value_ratio >= 1.5 else ("Good Value" if value_ratio >= 1.0 else "Premium Priced")

    return {
        "dish_id": dish.id,
        "dish_name": dish.name,
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "rating": rest.rating,
            "price_band": rest.price_band,
            "is_open": rest.is_open,
            "open_hours": rest.open_hours,
            "distance_km": dist_km,
            "estimated_eta_minutes": eta,
            "eta_is_exact": eta_exact,
        },
        "verified_menu_data": {
            "price": dish.price,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "prep_minutes": dish.prep_minutes,
            "rating": dish.rating,
            "listed_allergens": dish.allergens,
            "is_available": dish.is_available,
        },
        "food_trust": {
            "status": trust.status,
            "allowed_for_cart": trust.allowed_for_cart,
            "reason": trust.reason,
            "data_limitation_note": trust.data_limitation_note,
        },
        "ai_assessment": {
            "value_for_money": value_label,
            "confidence_level": "MEDIUM" if dish.allergens is not None else "LOW",
            "summary": (
                f"Genie recommends checking {dish.name} (₹{dish.price:.0f}, {dish.rating}★) from {rest.name} ({rest.rating}★). "
                f"Food Trust status: {trust.status}."
            ),
        },
        "unverified_or_unavailable_fields": [
            "Customer review text & sentiment (not included in v1 dataset)",
            "Hygiene certification & kitchen cross-contact practices (not disclosed in dataset)",
            "Full raw ingredient list & serving portion weight (not disclosed in dataset)",
        ],
        "source_reference": "twiggy_genie_v1 structured restaurant & dish catalogue",
    }
