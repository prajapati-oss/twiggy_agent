from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional
from sqlalchemy.orm import Session

from app.models.cart import Cart
from app.models.restaurant import Dish, Restaurant
from app.models.user import UserProfile
from app.utils.normalization import normalize_allergens, normalize_diet

TRUST_SAFE = "SAFE_AGAINST_LISTED_DATA"
TRUST_UNSAFE = "UNSAFE"
TRUST_UNVERIFIED = "UNVERIFIED"


@dataclass
class FoodTrustAssessment:
    status: str  # SAFE_AGAINST_LISTED_DATA | UNSAFE | UNVERIFIED
    allowed_for_cart: bool
    reason: str
    conflicting_allergens: List[str]
    dietary_compatible: bool
    data_limitation_note: str = (
        "Based on structured menu allergen/diet metadata; does not guarantee absence of kitchen cross-contact."
    )


def validate_dietary_compatibility(
    dish_veg_type: Optional[str],
    dish_jain_friendly: Optional[bool],
    user_diet: Optional[str],
) -> tuple[bool, str, bool]:
    """
    Returns (is_compatible, reason, is_missing_metadata).
    """
    if not user_diet:
        return True, "No dietary restriction set.", False

    diet = normalize_diet(user_diet)
    if not dish_veg_type:
        return False, "Dish dietary classification is missing (unverified).", True

    vt = dish_veg_type.strip().lower()
    if diet == "veg":
        if vt != "veg":
            return False, f"Dish is '{vt}', which violates vegetarian dietary preference.", False
    elif diet == "jain":
        if dish_jain_friendly is None:
            return False, "Jain-friendly metadata is missing (unverified).", True
        if vt != "veg" or not bool(dish_jain_friendly):
            return False, "Dish is not Jain-friendly.", False
    elif diet == "eggetarian":
        if vt not in ("veg", "egg"):
            return False, f"Dish is '{vt}', which violates eggetarian dietary preference.", False
    elif diet == "nonveg":
        if vt not in ("veg", "egg", "nonveg"):
            return False, f"Unsupported dish veg_type '{vt}'.", True

    return True, "Matches dietary preference.", False


def validate_allergens(
    dish_allergens: Optional[Iterable[str]],
    user_allergens: Optional[Iterable[str]],
) -> tuple[bool, str, List[str], bool]:
    """
    Returns (is_safe_against_listed, reason, conflicting_allergens, is_missing_metadata).
    """
    norm_user = set(normalize_allergens(user_allergens))
    if not norm_user:
        return True, "No user allergen restrictions.", [], False

    if dish_allergens is None:
        return (
            False,
            "Allergen metadata is missing or incomplete; cannot verify allergen safety.",
            [],
            True,
        )

    norm_dish = set(normalize_allergens(dish_allergens))
    conflicts = sorted(norm_user.intersection(norm_dish))
    if conflicts:
        return (
            False,
            f"Contains restricted allergen(s): {', '.join(conflicts)}.",
            conflicts,
            False,
        )

    return True, "No listed conflicting allergens found in structured menu data.", [], False


def get_food_trust_status(
    dish_veg_type: Optional[str],
    dish_jain_friendly: Optional[bool],
    dish_allergens: Optional[Iterable[str]],
    user_diet: Optional[str],
    user_allergens: Optional[Iterable[str]],
) -> FoodTrustAssessment:
    diet_ok, diet_reason, diet_missing = validate_dietary_compatibility(
        dish_veg_type, dish_jain_friendly, user_diet
    )
    allergen_ok, allergen_reason, conflicts, allergen_missing = validate_allergens(
        dish_allergens, user_allergens
    )

    if not diet_ok and not diet_missing:
        return FoodTrustAssessment(
            status=TRUST_UNSAFE,
            allowed_for_cart=False,
            reason=diet_reason,
            conflicting_allergens=conflicts,
            dietary_compatible=False,
        )

    if not allergen_ok and not allergen_missing:
        return FoodTrustAssessment(
            status=TRUST_UNSAFE,
            allowed_for_cart=False,
            reason=allergen_reason,
            conflicting_allergens=conflicts,
            dietary_compatible=diet_ok,
        )

    if diet_missing or allergen_missing:
        reason = diet_reason if diet_missing else allergen_reason
        return FoodTrustAssessment(
            status=TRUST_UNVERIFIED,
            allowed_for_cart=False,
            reason=reason,
            conflicting_allergens=[],
            dietary_compatible=diet_ok,
        )

    return FoodTrustAssessment(
        status=TRUST_SAFE,
        allowed_for_cart=True,
        reason="Passes dietary and listed allergen checks.",
        conflicting_allergens=[],
        dietary_compatible=True,
    )


def validate_cart_safety(db: Session, cart: Cart, profile: Optional[UserProfile]) -> Dict[str, Any]:
    if not cart.items:
        return {"safe": True, "status": TRUST_SAFE, "issues": []}

    issues: List[str] = []
    worst_status = TRUST_SAFE

    if cart.restaurant_id:
        rest = db.get(Restaurant, cart.restaurant_id)
        if not rest or not rest.is_open:
            issues.append("Restaurant is closed or unavailable.")
            worst_status = TRUST_UNSAFE

    for item in cart.items:
        dish = db.get(Dish, item.dish_id)
        if not dish or not dish.is_available:
            issues.append(f"Dish '{item.dish_id}' is unavailable.")
            worst_status = TRUST_UNSAFE
            continue

        assessment = get_food_trust_status(
            dish_veg_type=dish.veg_type,
            dish_jain_friendly=dish.jain_friendly,
            dish_allergens=dish.allergens,
            user_diet=profile.diet if profile else None,
            user_allergens=profile.allergens if profile else None,
        )
        if not assessment.allowed_for_cart:
            issues.append(f"{dish.name}: {assessment.reason}")
            if assessment.status == TRUST_UNSAFE:
                worst_status = TRUST_UNSAFE
            elif worst_status != TRUST_UNSAFE:
                worst_status = assessment.status

    return {
        "safe": len(issues) == 0,
        "status": worst_status,
        "issues": issues,
    }


def validate_order_safety(db: Session, cart: Cart, profile: Optional[UserProfile]) -> Dict[str, Any]:
    return validate_cart_safety(db, cart, profile)
