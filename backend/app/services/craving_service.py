from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import normalize_city

CRAVING_RULES = {
    "crispy": {"keywords": ["dosa", "samosa", "pakora", "kachori", "vada", "fry", "roast", "tikki", "crispy"], "label": "Crispy texture"},
    "cheesy": {"keywords": ["paneer", "cheese", "pizza", "pasta", "butter", "makhani", "malai"], "label": "Rich & creamy/cheesy"},
    "spicy": {"min_spice": 4, "keywords": ["spicy", "chilli", "masala", "mirchi", "pepper", "kadai", "vindaloo"], "label": "Bold & spicy"},
    "mild": {"max_spice": 2, "keywords": ["idli", "pongal", "dal", "khichdi", "salad", "plain"], "label": "Mild & soothing"},
    "sweet": {"keywords": ["gulab", "jamun", "halwa", "kheer", "rasmalai", "laddu", "jalebi", "cake", "brownie", "ice cream"], "label": "Sweet craving"},
    "light": {"max_price": 320, "max_spice": 2, "keywords": ["idli", "salad", "bowl", "soup", "steamed", "sprout", "oats"], "label": "Light & balanced"},
    "filling": {"keywords": ["biryani", "thali", "combo", "rice", "paratha", "noodles", "curry", "meal"], "label": "Hearty & filling"},
    "comfort": {"keywords": ["dal", "khichdi", "paneer", "biryani", "dosa", "masala", "butter"], "label": "Comfort food"},
    "high-protein": {"keywords": ["paneer", "tikka", "chicken", "egg", "fish", "prawn", "sprout", "dal", "soya"], "label": "Protein-rich"},
}


def interpret_craving(
    db: Session,
    user: User,
    craving_text: str,
    max_budget: Optional[float] = None,
    city: Optional[str] = None,
    limit: int = 8,
) -> Dict[str, Any]:
    lower = craving_text.lower()
    profile = user.profile
    target_city = normalize_city(city) if city else (normalize_city(profile.city) if profile else "Bengaluru")

    matched_dimensions: List[str] = []
    target_keywords: List[str] = []
    min_spice: Optional[int] = None
    max_spice: Optional[int] = None

    for key, rule in CRAVING_RULES.items():
        if key in lower or any(kw in lower for kw in rule.get("keywords", [])[:2]):
            matched_dimensions.append(rule["label"])
            target_keywords.extend(rule.get("keywords", []))
            if "min_spice" in rule:
                min_spice = max(min_spice or 0, rule["min_spice"])
            if "max_spice" in rule:
                max_spice = min(max_spice or 5, rule["max_spice"])

    if not matched_dimensions:
        matched_dimensions.append("Chef-curated matches")

    open_rests = (
        db.query(Restaurant)
        .filter(func.lower(Restaurant.city) == target_city.lower(), Restaurant.is_open.is_(True))
        .all()
    )
    rest_map = {r.id: r for r in open_rests}
    if not rest_map:
        return {"craving": craving_text, "dimensions": matched_dimensions, "matches": []}

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id.in_(list(rest_map.keys())), Dish.is_available.is_(True))
        .all()
    )

    scored: List[Dict[str, Any]] = []
    for d in dishes:
        if max_budget is not None and d.price > max_budget:
            continue
        trust = get_food_trust_status(
            dish_veg_type=d.veg_type,
            dish_jain_friendly=d.jain_friendly,
            dish_allergens=d.allergens,
            user_diet=profile.diet if profile else None,
            user_allergens=profile.allergens if profile else None,
        )
        if not trust.allowed_for_cart:
            continue

        d_lower = d.name.lower()
        kw_hits = [kw for kw in set(target_keywords) if kw in d_lower]
        score = d.rating * 10.0 + len(kw_hits) * 18.0
        reasons: List[str] = []

        if kw_hits:
            reasons.append(f"Matches craving cues ({', '.join(kw_hits[:3])})")
        if min_spice is not None and d.spice_level >= min_spice:
            score += 15.0
            reasons.append(f"High spice level ({d.spice_level}/5)")
        if max_spice is not None and d.spice_level <= max_spice:
            score += 12.0
            reasons.append(f"Gentle spice level ({d.spice_level}/5)")
        if not reasons:
            reasons.append(f"Top-rated {d.veg_type} option ({d.rating}★)")

        rest = rest_map[d.restaurant_id]
        scored.append(
            {
                "dish_id": d.id,
                "dish_name": d.name,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "cuisine": rest.cuisine,
                "price": d.price,
                "spice_level": d.spice_level,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "rating": d.rating,
                "trust_status": trust.status,
                "craving_score": round(score, 1),
                "explanation": "; ".join(reasons),
            }
        )

    scored.sort(key=lambda x: (-x["craving_score"], x["price"]))
    return {
        "craving": craving_text,
        "city": target_city,
        "dimensions": matched_dimensions,
        "matches": scored[:limit],
    }
