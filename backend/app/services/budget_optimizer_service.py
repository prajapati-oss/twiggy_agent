from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import calculate_eta_minutes, normalize_city

VALID_MODES = {"CHEAPEST", "BEST_VALUE", "BEST_RATED"}


def optimize_meal_budget(
    db: Session,
    user: User,
    budget: float,
    people: int = 1,
    mode: str = "BEST_VALUE",
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
) -> Dict[str, Any]:
    if budget <= 0:
        return {"found": False, "reason": "Budget must be greater than ₹0.", "combinations": []}

    opt_mode = mode.strip().upper()
    if opt_mode not in VALID_MODES:
        opt_mode = "BEST_VALUE"

    people = max(1, min(10, people))
    profile = user.profile
    target_city = normalize_city(city) if city else (normalize_city(profile.city) if profile else "Bengaluru")
    settings = get_settings()

    q = db.query(Restaurant).filter(
        func.lower(Restaurant.city) == target_city.lower(),
        Restaurant.is_open.is_(True),
    )
    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))

    restaurants = q.order_by(Restaurant.rating.desc()).limit(25).all()

    candidates: List[Dict[str, Any]] = []
    for rest in restaurants:
        dishes = (
            db.query(Dish)
            .filter(Dish.restaurant_id == rest.id, Dish.is_available.is_(True))
            .all()
        )
        safe_dishes = []
        for d in dishes:
            trust = get_food_trust_status(
                dish_veg_type=d.veg_type,
                dish_jain_friendly=d.jain_friendly,
                dish_allergens=d.allergens,
                user_diet=profile.diet if profile else None,
                user_allergens=profile.allergens if profile else None,
            )
            if trust.allowed_for_cart:
                safe_dishes.append(d)

        if not safe_dishes:
            continue

        # Sort safe dishes according to optimization mode
        if opt_mode == "CHEAPEST":
            ordered = sorted(safe_dishes, key=lambda x: (x.price, -x.rating))
        elif opt_mode == "BEST_RATED":
            ordered = sorted(safe_dishes, key=lambda x: (-x.rating, x.price))
        else:
            # BEST_VALUE: high rating per rupee
            ordered = sorted(safe_dishes, key=lambda x: (-(x.rating / max(x.price, 1.0)), x.price))

        # Build a meal combination for `people` within budget using actual prices
        selected_items: List[Dict[str, Any]] = []
        running_subtotal = 0.0
        max_prep = 0

        # Pick 1 dish per person (cycling or diversifying if available)
        idx = 0
        while len(selected_items) < people and idx < len(ordered):
            dish = ordered[idx]
            if running_subtotal + dish.price <= budget:
                # Check if already selected -> increment quantity
                existing = next((s for s in selected_items if s["dish_id"] == dish.id), None)
                if existing:
                    existing["quantity"] += 1
                    existing["subtotal"] = round(existing["quantity"] * existing["unit_price"], 2)
                else:
                    selected_items.append(
                        {
                            "dish_id": dish.id,
                            "dish_name": dish.name,
                            "veg_type": dish.veg_type,
                            "jain_friendly": dish.jain_friendly,
                            "rating": dish.rating,
                            "quantity": 1,
                            "unit_price": dish.price,
                            "subtotal": round(dish.price, 2),
                        }
                    )
                running_subtotal = round(running_subtotal + dish.price, 2)
                max_prep = max(max_prep, dish.prep_minutes)
            idx += 1

        # If we still need items for `people` and the cheapest safe dish fits, repeat cheapest
        cheapest = min(safe_dishes, key=lambda x: x.price)
        total_qty = sum(s["quantity"] for s in selected_items)
        while total_qty < people and running_subtotal + cheapest.price <= budget:
            existing = next((s for s in selected_items if s["dish_id"] == cheapest.id), None)
            if existing:
                existing["quantity"] += 1
                existing["subtotal"] = round(existing["quantity"] * existing["unit_price"], 2)
            else:
                selected_items.append(
                    {
                        "dish_id": cheapest.id,
                        "dish_name": cheapest.name,
                        "veg_type": cheapest.veg_type,
                        "jain_friendly": cheapest.jain_friendly,
                        "rating": cheapest.rating,
                        "quantity": 1,
                        "unit_price": cheapest.price,
                        "subtotal": round(cheapest.price, 2),
                    }
                )
            running_subtotal = round(running_subtotal + cheapest.price, 2)
            max_prep = max(max_prep, cheapest.prep_minutes)
            total_qty += 1

        if not selected_items or total_qty < people:
            continue

        delivery_fee = 0.0
        tax_amount = 0.0
        estimated_total = round(running_subtotal + delivery_fee + tax_amount, 2)
        if estimated_total > budget:
            continue

        remaining = round(budget - estimated_total, 2)
        avg_rating = round(
            sum(s["rating"] * s["quantity"] for s in selected_items) / total_qty, 2
        )
        eta, _, _ = calculate_eta_minutes(
            prep_minutes=max_prep or 15,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=profile.latitude if profile else None,
            user_lng=profile.longitude if profile else None,
            user_city=target_city,
            speed_kmph=settings.DELIVERY_AVERAGE_SPEED_KMPH,
            overhead_minutes=settings.DELIVERY_FIXED_OVERHEAD_MINUTES,
        )

        explanation = (
            f"Selected under {opt_mode} mode for {people} person(s) within ₹{budget:.0f}: "
            f"{total_qty} safe dish(es) totaling ₹{estimated_total:.2f} (avg rating {avg_rating}★, "
            f"₹{remaining:.2f} under budget)."
        )

        candidates.append(
            {
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "cuisine": rest.cuisine,
                "restaurant_rating": rest.rating,
                "estimated_eta_minutes": eta,
                "optimization_mode": opt_mode,
                "people": people,
                "items": selected_items,
                "food_subtotal": running_subtotal,
                "delivery_fee": delivery_fee,
                "tax_amount": tax_amount,
                "estimated_total": estimated_total,
                "remaining_budget": remaining,
                "avg_dish_rating": avg_rating,
                "explanation": explanation,
            }
        )

    if opt_mode == "CHEAPEST":
        candidates.sort(key=lambda c: (c["estimated_total"], -c["avg_dish_rating"]))
    elif opt_mode == "BEST_RATED":
        candidates.sort(key=lambda c: (-c["avg_dish_rating"], -c["restaurant_rating"], c["estimated_total"]))
    else:
        candidates.sort(
            key=lambda c: (-(c["avg_dish_rating"] / max(c["estimated_total"], 1.0)), c["estimated_total"])
        )

    if not candidates:
        return {
            "found": False,
            "optimization_mode": opt_mode,
            "budget": budget,
            "people": people,
            "reason": (
                f"No open restaurant in {target_city} has {people} safe dish(es) totaling ₹{budget:.0f} or less "
                f"matching your dietary and allergen restrictions."
            ),
            "combinations": [],
        }

    return {
        "found": True,
        "optimization_mode": opt_mode,
        "budget": budget,
        "people": people,
        "combinations": candidates[:5],
    }
