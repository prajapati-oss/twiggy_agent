import re
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.food_dna import UserFoodPreference, UserTasteHistory
from app.models.order import Order
from app.models.restaurant import Dish
from app.models.user import User

VALID_CATEGORIES = {
    "cuisine",
    "dish",
    "ingredient_like",
    "ingredient_dislike",
    "spice_level",
    "price_range",
    "group_size",
}

CUISINE_KEYWORDS = [
    "South Indian",
    "North Indian",
    "Chinese",
    "Street Food",
    "Healthy",
    "Seafood",
    "Biryani",
    "Desserts",
]


def list_preferences(db: Session, user_id: str) -> List[UserFoodPreference]:
    return (
        db.query(UserFoodPreference)
        .filter(UserFoodPreference.user_id == user_id)
        .order_by(UserFoodPreference.category.asc(), UserFoodPreference.updated_at.desc())
        .all()
    )


def upsert_preference(
    db: Session,
    user_id: str,
    category: str,
    value: str,
    source: str = "explicit",
    confidence: float = 1.0,
    status_val: str = "active",
) -> UserFoodPreference:
    cat = category.strip().lower()
    if cat not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid preference category '{category}'. Allowed: {sorted(VALID_CATEGORIES)}",
        )
    val = value.strip()
    if not val:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Preference value cannot be empty.")

    existing = (
        db.query(UserFoodPreference)
        .filter(
            UserFoodPreference.user_id == user_id,
            UserFoodPreference.category == cat,
            UserFoodPreference.value == val,
        )
        .first()
    )
    if existing:
        # Never silently downgrade an explicit active preference
        if existing.source == "explicit" and source == "inferred":
            return existing
        existing.source = source
        existing.confidence = max(0.0, min(1.0, confidence))
        existing.status = status_val
        db.commit()
        db.refresh(existing)
        return existing

    pref = UserFoodPreference(
        user_id=user_id,
        category=cat,
        value=val,
        source=source,
        confidence=max(0.0, min(1.0, confidence)),
        status=status_val,
    )
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def update_preference(
    db: Session,
    user_id: str,
    pref_id: str,
    value: Optional[str] = None,
    status_val: Optional[str] = None,
    source: Optional[str] = None,
) -> UserFoodPreference:
    pref = db.get(UserFoodPreference, pref_id)
    if not pref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preference not found.")
    if pref.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to modify this preference.")

    if value is not None and value.strip():
        pref.value = value.strip()
    if status_val is not None:
        pref.status = status_val
    if source is not None:
        pref.source = source
    db.commit()
    db.refresh(pref)
    return pref


def delete_preference(db: Session, user_id: str, pref_id: str) -> None:
    pref = db.get(UserFoodPreference, pref_id)
    if not pref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preference not found.")
    if pref.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this preference.")
    db.delete(pref)
    db.commit()


def record_taste_feedback(
    db: Session,
    user_id: str,
    dish_name: str,
    sentiment: str,
    dish_id: Optional[str] = None,
    notes: Optional[str] = None,
) -> UserTasteHistory:
    sent = sentiment.strip().lower()
    if sent not in ("liked", "disliked"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Sentiment must be 'liked' or 'disliked'.")

    row = UserTasteHistory(
        user_id=user_id,
        dish_id=dish_id,
        dish_name=dish_name.strip(),
        sentiment=sent,
        notes=notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def extract_and_save_explicit_preferences(db: Session, user_id: str, text: str) -> List[Dict[str, str]]:
    """
    Detect explicit user statements about food preferences (cuisines, spice level,
    disliked/liked ingredients, price range) and persist them to Food DNA.
    """
    lower = text.lower()
    saved: List[Dict[str, str]] = []

    # Cuisines
    if any(k in lower for k in ("prefer", "like", "love", "favorite", "favourite", "usually")):
        for cuisine in CUISINE_KEYWORDS:
            if cuisine.lower() in lower:
                upsert_preference(db, user_id, "cuisine", cuisine, source="explicit", confidence=1.0)
                saved.append({"category": "cuisine", "value": cuisine})

    # Spice level
    if any(k in lower for k in ("don't like very spicy", "do not like spicy", "less spicy", "mild", "not spicy")):
        upsert_preference(db, user_id, "spice_level", "mild", source="explicit", confidence=1.0)
        saved.append({"category": "spice_level", "value": "mild"})
    elif any(k in lower for k in ("love spicy", "prefer spicy", "extra spicy", "very spicy")):
        upsert_preference(db, user_id, "spice_level", "spicy", source="explicit", confidence=1.0)
        saved.append({"category": "spice_level", "value": "spicy"})

    # Preferred ingredients/dishes
    if any(k in lower for k in ("usually order paneer", "love paneer", "prefer paneer", "like paneer")):
        upsert_preference(db, user_id, "ingredient_like", "paneer", source="explicit", confidence=1.0)
        saved.append({"category": "ingredient_like", "value": "paneer"})

    # Disliked ingredients (non-allergen dislikes)
    m_dislike = re.search(r"(?:don't like|do not like|dislike|hate|avoid)\s+([a-z\s]{3,25})", lower)
    if m_dislike:
        item = m_dislike.group(1).strip().split(".")[0].split(",")[0].strip()
        if item and item not in ("very spicy", "spicy food", "spicy"):
            upsert_preference(db, user_id, "ingredient_dislike", item, source="explicit", confidence=0.9)
            saved.append({"category": "ingredient_dislike", "value": item})

    # Price range preference
    m_price = re.search(r"(?:prefer meals under|usually under|budget around)\s*[₹rs.\s]*(\d{2,5})", lower)
    if m_price:
        val = f"under ₹{m_price.group(1)}"
        upsert_preference(db, user_id, "price_range", val, source="explicit", confidence=1.0)
        saved.append({"category": "price_range", "value": val})

    return saved


def build_food_dna_summary(db: Session, user: User) -> Dict[str, Any]:
    prefs = list_preferences(db, user.id)
    taste_rows = (
        db.query(UserTasteHistory)
        .filter(UserTasteHistory.user_id == user.id)
        .order_by(UserTasteHistory.created_at.desc())
        .limit(20)
        .all()
    )

    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id, Order.order_status != "CANCELLED")
        .order_by(Order.created_at.desc())
        .limit(20)
        .all()
    )
    inferred_cuisines: Dict[str, int] = {}
    for o in orders:
        if o.restaurant:
            inferred_cuisines[o.restaurant.cuisine] = inferred_cuisines.get(o.restaurant.cuisine, 0) + 1

    grouped: Dict[str, List[Dict[str, Any]]] = {
        "cuisines": [],
        "dishes": [],
        "liked_ingredients": [],
        "disliked_ingredients": [],
        "spice_level": [],
        "price_range": [],
        "group_size": [],
    }
    cat_map = {
        "cuisine": "cuisines",
        "dish": "dishes",
        "ingredient_like": "liked_ingredients",
        "ingredient_dislike": "disliked_ingredients",
        "spice_level": "spice_level",
        "price_range": "price_range",
        "group_size": "group_size",
    }

    for p in prefs:
        key = cat_map.get(p.category)
        if key:
            grouped[key].append(
                {
                    "id": p.id,
                    "category": p.category,
                    "value": p.value,
                    "source": p.source,
                    "confidence": p.confidence,
                    "status": p.status,
                }
            )

    profile = user.profile
    return {
        "user_id": user.id,
        "dietary_preference": profile.diet if profile else "veg",
        "allergens": profile.allergens if profile else [],
        "default_budget": profile.default_budget if profile else None,
        "city": profile.city if profile else "Bengaluru",
        "preferences": grouped,
        "inferred_patterns": {
            "top_ordered_cuisines": [
                {"cuisine": k, "order_count": v, "source": "inferred"}
                for k, v in sorted(inferred_cuisines.items(), key=lambda x: -x[1])[:3]
            ]
        },
        "taste_history": [
            {
                "id": t.id,
                "dish_id": t.dish_id,
                "dish_name": t.dish_name,
                "sentiment": t.sentiment,
                "notes": t.notes,
            }
            for t in taste_rows
        ],
    }
