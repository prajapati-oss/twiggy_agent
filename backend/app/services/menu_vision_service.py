import base64
from typing import Any, Dict, List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.food_trust_service import get_food_trust_status


def analyze_menu_image(
    db: Session,
    user: User,
    image_base64: str,
    hint_text: str = "",
) -> Dict[str, Any]:
    """
    Analyze an uploaded menu or food photo using a multimodal vision model if configured,
    or fall back transparently to hint-text matching with an explicit uncertainty notice.
    Never treats OCR/image estimates as verified restaurant menu data.
    """
    settings = get_settings()
    extracted_items: List[str] = []
    vision_used = False
    vision_note = ""

    if settings.OPENAI_API_KEY and image_base64:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Extract up to 8 dish names visible in this food or menu image as a comma-separated list only.",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
                            },
                        ],
                    }
                ],
                max_tokens=150,
            )
            raw = resp.choices[0].message.content or ""
            extracted_items = [x.strip() for x in raw.split(",") if x.strip()]
            vision_used = True
            vision_note = "Extracted via multimodal vision model; treat as unverified estimate."
        except Exception as exc:
            vision_note = f"Vision model unavailable ({type(exc).__name__}); matched using provided dish hint."
    else:
        vision_note = (
            "Multimodal vision API key (OPENAI_API_KEY) is not configured; "
            "using optional text hint to search verified catalogue dishes."
        )

    search_terms = extracted_items or ([t.strip() for t in hint_text.split(",") if t.strip()] if hint_text else ["paneer", "biryani", "dosa"])
    profile = user.profile
    city = profile.city if profile else "Bengaluru"

    open_rests = (
        db.query(Restaurant)
        .filter(func.lower(Restaurant.city) == city.lower(), Restaurant.is_open.is_(True))
        .all()
    )
    rest_map = {r.id: r for r in open_rests}

    matched_dishes: List[Dict[str, Any]] = []
    seen_ids = set()
    for term in search_terms[:5]:
        rows = (
            db.query(Dish)
            .filter(
                Dish.restaurant_id.in_(list(rest_map.keys())),
                func.lower(Dish.name).contains(term.lower()),
                Dish.is_available.is_(True),
            )
            .limit(4)
            .all()
        )
        for d in rows:
            if d.id in seen_ids:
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
            seen_ids.add(d.id)
            rest = rest_map[d.restaurant_id]
            matched_dishes.append(
                {
                    "dish_id": d.id,
                    "dish_name": d.name,
                    "restaurant_name": rest.name,
                    "price": d.price,
                    "rating": d.rating,
                    "trust_status": trust.status,
                }
            )

    return {
        "vision_used": vision_used,
        "uncertainty_notice": vision_note,
        "extracted_terms": search_terms,
        "verified_catalogue_matches": matched_dishes[:8],
    }
