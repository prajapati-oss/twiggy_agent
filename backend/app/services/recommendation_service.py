from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.food_dna import UserFoodPreference, UserTasteHistory
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import calculate_eta_minutes, normalize_city


def recommend_dishes_explained(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_budget: Optional[float] = None,
    desired_spice: Optional[int] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    profile = user.profile
    target_city = normalize_city(city) if city else (normalize_city(profile.city) if profile else "Bengaluru")
    settings = get_settings()

    prefs = (
        db.query(UserFoodPreference)
        .filter(UserFoodPreference.user_id == user.id, UserFoodPreference.status == "active")
        .all()
    )
    pref_cuisines = {p.value.lower() for p in prefs if p.category == "cuisine"}
    liked_ingredients = {p.value.lower() for p in prefs if p.category == "ingredient_like"}
    disliked_ingredients = {p.value.lower() for p in prefs if p.category == "ingredient_dislike"}
    spice_prefs = [p.value.lower() for p in prefs if p.category == "spice_level"]

    disliked_dishes = {
        t.dish_name.lower()
        for t in db.query(UserTasteHistory).filter(
            UserTasteHistory.user_id == user.id, UserTasteHistory.sentiment == "disliked"
        ).all()
    }

    effective_spice = desired_spice
    if effective_spice is None and spice_prefs:
        effective_spice = 2 if "mild" in spice_prefs else (4 if "spicy" in spice_prefs else None)

    q = db.query(Restaurant).filter(
        func.lower(Restaurant.city) == target_city.lower(),
        Restaurant.is_open.is_(True),
    )
    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))

    restaurants = q.order_by(Restaurant.rating.desc()).limit(25).all()
    scored: List[Dict[str, Any]] = []

    for rest in restaurants:
        eta, _, _ = calculate_eta_minutes(
            prep_minutes=15,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=profile.latitude if profile else None,
            user_lng=profile.longitude if profile else None,
            user_city=target_city,
            speed_kmph=settings.DELIVERY_AVERAGE_SPEED_KMPH,
            overhead_minutes=settings.DELIVERY_FIXED_OVERHEAD_MINUTES,
        )

        dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id, Dish.is_available.is_(True)).all()
        for d in dishes:
            trust = get_food_trust_status(
                dish_veg_type=d.veg_type,
                dish_jain_friendly=d.jain_friendly,
                dish_allergens=d.allergens,
                user_diet=profile.diet if profile else None,
                user_allergens=profile.allergens if profile else None,
            )
            # Mandatory safety filter: never let rating/price override allergen/diet violation
            if not trust.allowed_for_cart:
                continue

            if max_budget is not None and d.price > max_budget:
                continue

            dish_lower = d.name.lower()
            if dish_lower in disliked_dishes:
                continue
            if any(bad in dish_lower for bad in disliked_ingredients):
                continue

            # Deterministic 0-100 scoring
            score = 0.0
            reasons: List[str] = []
            matching_prefs: List[str] = []
            trade_offs: List[str] = []

            # 1. Safety & availability base (30 pts)
            score += 30.0
            reasons.append(f"Matches {profile.diet if profile else 'veg'} diet & passes listed allergen checks")

            # 2. Dish & restaurant quality (25 pts)
            score += (d.rating / 5.0) * 15.0 + (rest.rating / 5.0) * 10.0
            if d.rating >= 4.2:
                reasons.append(f"Highly rated dish ({d.rating}★) at {rest.name} ({rest.rating}★)")

            # 3. Food DNA cuisine & ingredient match (20 pts)
            if rest.cuisine.lower() in pref_cuisines:
                score += 12.0
                matching_prefs.append(f"Cuisine: {rest.cuisine}")
                reasons.append(f"Matches your preferred {rest.cuisine} cuisine")
            if any(ing in dish_lower for ing in liked_ingredients):
                score += 8.0
                matching_prefs.append("Preferred ingredient")
                reasons.append("Contains your preferred ingredient")

            # 4. Spice alignment (10 pts)
            if effective_spice is not None:
                diff = abs(d.spice_level - effective_spice)
                spice_pts = max(0.0, 10.0 - diff * 3.0)
                score += spice_pts
                if diff <= 1:
                    matching_prefs.append(f"Spice {d.spice_level}/5")
                    reasons.append(f"Matches your spice preference ({d.spice_level}/5)")
                else:
                    trade_offs.append(f"Spice level is {d.spice_level}/5")

            # 5. Budget & ETA suitability (15 pts)
            if max_budget:
                ratio = d.price / max_budget
                score += max(0.0, (1.0 - ratio * 0.5) * 8.0)
                reasons.append(f"Fits within ₹{max_budget:.0f} budget (₹{d.price:.0f})")
            else:
                score += 5.0

            if eta <= 30:
                score += 7.0
                reasons.append(f"Fast delivery (~{eta} mins)")
            else:
                score += 3.0
                trade_offs.append(f"Estimated delivery is ~{eta} mins")

            scored.append(
                {
                    "dish_id": d.id,
                    "dish_name": d.name,
                    "restaurant_id": rest.id,
                    "restaurant_name": rest.name,
                    "cuisine": rest.cuisine,
                    "price": d.price,
                    "veg_type": d.veg_type,
                    "jain_friendly": d.jain_friendly,
                    "spice_level": d.spice_level,
                    "rating": d.rating,
                    "eta_minutes": eta,
                    "trust_status": trust.status,
                    "score": round(score, 1),
                    "key_reasons": reasons,
                    "matching_preferences": matching_prefs,
                    "trade_offs": trade_offs,
                }
            )

    scored.sort(key=lambda x: (-x["score"], x["price"]))
    return scored[:limit]
