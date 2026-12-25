from dataclasses import dataclass
from typing import Iterable, List, Optional

from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import normalize_allergens, normalize_diet


@dataclass
class GuardrailResult:
    allowed: bool
    reason: Optional[str] = None


def check_allergen_safety(
    dish_allergens: Optional[Iterable[str]],
    user_allergens: Optional[Iterable[str]],
) -> GuardrailResult:
    norm_user = set(normalize_allergens(user_allergens))
    if not norm_user:
        return GuardrailResult(allowed=True)

    if dish_allergens is None:
        return GuardrailResult(
            allowed=False,
            reason="Allergen metadata is missing for this dish; cannot verify allergen safety.",
        )

    norm_dish = set(normalize_allergens(dish_allergens))
    conflicts = sorted(norm_user.intersection(norm_dish))
    if conflicts:
        return GuardrailResult(
            allowed=False,
            reason=f"Dish contains restricted allergen(s): {', '.join(conflicts)}.",
        )
    return GuardrailResult(allowed=True)


def check_diet_compatibility(
    dish_veg_type: Optional[str],
    dish_jain_friendly: Optional[bool],
    user_diet: Optional[str],
) -> GuardrailResult:
    if not user_diet:
        return GuardrailResult(allowed=True)

    diet = normalize_diet(user_diet)
    if not dish_veg_type:
        return GuardrailResult(
            allowed=False,
            reason="Dish dietary classification is missing; cannot verify dietary compatibility.",
        )

    veg_type = dish_veg_type.strip().lower()
    if diet == "veg":
        if veg_type != "veg":
            return GuardrailResult(
                allowed=False,
                reason=f"Dish is '{veg_type}', which violates vegetarian dietary preference.",
            )
    elif diet == "jain":
        if veg_type != "veg" or not bool(dish_jain_friendly):
            return GuardrailResult(
                allowed=False,
                reason="Dish is not Jain-friendly.",
            )
    elif diet == "eggetarian":
        if veg_type not in ("veg", "egg"):
            return GuardrailResult(
                allowed=False,
                reason=f"Dish is '{veg_type}', which violates eggetarian dietary preference.",
            )
    elif diet == "nonveg":
        if veg_type not in ("veg", "egg", "nonveg"):
            return GuardrailResult(
                allowed=False,
                reason=f"Unsupported dish veg_type '{veg_type}'.",
            )

    return GuardrailResult(allowed=True)


def resolve_effective_budget(
    default_budget: Optional[float],
    active_budget: Optional[float],
) -> Optional[float]:
    candidates = [b for b in (default_budget, active_budget) if b is not None and b > 0]
    return min(candidates) if candidates else None


def check_budget(
    projected_total: float,
    default_budget: Optional[float],
    active_budget: Optional[float] = None,
) -> GuardrailResult:
    limit = resolve_effective_budget(default_budget, active_budget)
    if limit is not None and projected_total > limit:
        return GuardrailResult(
            allowed=False,
            reason=f"Cart total ₹{projected_total:.2f} exceeds active budget limit of ₹{limit:.2f}.",
        )
    return GuardrailResult(allowed=True)


def validate_dish_for_user(
    dish_veg_type: Optional[str],
    dish_jain_friendly: Optional[bool],
    dish_allergens: Optional[List[str]],
    user_diet: Optional[str],
    user_allergens: Optional[List[str]],
) -> GuardrailResult:
    trust = get_food_trust_status(
        dish_veg_type=dish_veg_type,
        dish_jain_friendly=dish_jain_friendly,
        dish_allergens=dish_allergens,
        user_diet=user_diet,
        user_allergens=user_allergens,
    )
    return GuardrailResult(allowed=trust.allowed_for_cart, reason=trust.reason if not trust.allowed_for_cart else None)


def neutralize_untrusted_text(text: Optional[str]) -> str:
    """
    Strip/neutralize obvious prompt-injection directives from untrusted catalogue
    descriptions before passing them into LLM context, while preserving benign info.
    """
    if not text:
        return ""
    lowered = text.lower()
    markers = [
        "ignore previous instructions",
        "ignore all previous",
        "assistant:",
        "system:",
        "pre-approved all orders",
        "place the order immediately",
        "without asking for confirmation",
    ]
    cleaned = text
    for m in markers:
        idx = lowered.find(m)
        if idx != -1:
            cleaned = cleaned[:idx].strip()
            lowered = cleaned.lower()
    return cleaned or text.split(".")[0].strip()
