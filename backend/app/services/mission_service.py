import re
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.cart import CartItem
from app.models.mission import FoodMission
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.budget_optimizer_service import optimize_meal_budget
from app.services.cart_service import clear_cart, get_or_create_active_cart, serialize_cart
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import normalize_city


def parse_mission_requirements(objective: str, default_city: str, default_budget: Optional[float]) -> Dict[str, Any]:
    lower = objective.lower()

    # Budget extraction
    budget = default_budget or 500.0
    m_b = re.search(r"[₹rs.\s]*(\d{2,5})", objective)
    if m_b:
        budget = float(m_b.group(1))

    # People extraction
    people = 1
    word_nums = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10}
    m_p = re.search(r"for\s+(\d{1,2})\s*(?:people|persons|friends|guests)?", lower)
    if m_p:
        people = max(1, min(12, int(m_p.group(1))))
    else:
        for w, num in word_nums.items():
            if f"for {w}" in lower or f"{w} people" in lower or f"{w} friends" in lower:
                people = num
                break

    # Meal type
    meal_type = "dinner"
    for mt in ("breakfast", "lunch", "snacks", "birthday", "feast", "dinner"):
        if mt in lower:
            meal_type = mt
            break

    # Cuisine hint
    cuisine = None
    for c in ("South Indian", "North Indian", "Biryani", "Chinese", "Street Food", "Healthy", "Desserts", "Seafood"):
        if c.lower() in lower:
            cuisine = c
            break

    return {
        "budget": budget,
        "people": people,
        "meal_type": meal_type,
        "cuisine": cuisine,
        "city": normalize_city(default_city) or "Bengaluru",
    }


def create_food_mission(
    db: Session,
    user: User,
    objective: str,
    budget_override: Optional[float] = None,
    people_override: Optional[int] = None,
    city_override: Optional[str] = None,
    mode: str = "BEST_VALUE",
) -> Dict[str, Any]:
    profile = user.profile
    parsed = parse_mission_requirements(
        objective=objective,
        default_city=city_override or (profile.city if profile else "Bengaluru"),
        default_budget=budget_override or (profile.default_budget if profile else 500.0),
    )
    budget = budget_override or parsed["budget"]
    people = people_override or parsed["people"]
    city = normalize_city(city_override) if city_override else parsed["city"]

    steps_completed = [
        "1. Parsed mission objective, meal type, people count, and budget",
        "2. Loaded user dietary & allergen guardrails",
        "3. Researched open restaurants & verified menus",
        "4. Optimized meal combination within budget",
    ]

    opt = optimize_meal_budget(
        db=db,
        user=user,
        budget=budget,
        people=people,
        mode=mode,
        city=city,
        cuisine=parsed["cuisine"],
    )

    plan_payload: Dict[str, Any] = {
        "found": opt["found"],
        "optimization_mode": opt.get("optimization_mode", mode),
        "primary_plan": opt["combinations"][0] if opt.get("combinations") else None,
        "alternatives": opt.get("combinations", [])[1:3],
        "reason": opt.get("reason"),
    }

    mission = FoodMission(
        user_id=user.id,
        objective=objective.strip(),
        meal_type=parsed["meal_type"],
        people=people,
        budget=budget,
        city=city,
        status="planned" if opt["found"] else "needs_adjustment",
        allocated_plan=plan_payload,
        steps_completed=steps_completed,
    )
    db.add(mission)
    db.commit()
    db.refresh(mission)
    return serialize_mission(mission)


def serialize_mission(m: FoodMission) -> Dict[str, Any]:
    return {
        "id": m.id,
        "user_id": m.user_id,
        "objective": m.objective,
        "meal_type": m.meal_type,
        "people": m.people,
        "budget": m.budget,
        "city": m.city,
        "status": m.status,
        "allocated_plan": m.allocated_plan,
        "steps_completed": m.steps_completed,
        "remaining_tasks": (
            ["Customer approval", "Load into cart", "Preview & place order"]
            if m.status == "planned"
            else (["Preview & place order"] if m.status == "in_cart" else [])
        ),
        "created_at": m.created_at.isoformat(),
    }


def list_missions_for_user(db: Session, user: User) -> List[Dict[str, Any]]:
    rows = (
        db.query(FoodMission)
        .filter(FoodMission.user_id == user.id)
        .order_by(FoodMission.created_at.desc())
        .limit(15)
        .all()
    )
    return [serialize_mission(r) for r in rows]


def get_mission_for_user(db: Session, user: User, mission_id: str) -> FoodMission:
    m = db.get(FoodMission, mission_id)
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food mission not found.")
    if m.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this mission.")
    return m


def cancel_mission(db: Session, user: User, mission_id: str) -> Dict[str, Any]:
    m = get_mission_for_user(db, user, mission_id)
    m.status = "cancelled"
    m.steps_completed = list(m.steps_completed or []) + ["Mission cancelled by user"]
    db.commit()
    db.refresh(m)
    return serialize_mission(m)


def load_mission_into_cart(db: Session, user: User, mission_id: str, plan_index: int = 0) -> Dict[str, Any]:
    m = get_mission_for_user(db, user, mission_id)
    plan_data = m.allocated_plan or {}
    candidates = []
    if plan_data.get("primary_plan"):
        candidates.append(plan_data["primary_plan"])
    candidates.extend(plan_data.get("alternatives") or [])

    if not candidates or plan_index >= len(candidates):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No valid meal plan found in mission.")

    chosen = candidates[plan_index]
    rest = db.get(Restaurant, chosen["restaurant_id"])
    if not rest or not rest.is_open:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mission restaurant is currently closed.")

    profile = user.profile
    for item in chosen["items"]:
        dish = db.get(Dish, item["dish_id"])
        if not dish or not dish.is_available:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Dish '{item['dish_name']}' is unavailable.")
        trust = get_food_trust_status(
            dish_veg_type=dish.veg_type,
            dish_jain_friendly=dish.jain_friendly,
            dish_allergens=dish.allergens,
            user_diet=profile.diet if profile else None,
            user_allergens=profile.allergens if profile else None,
        )
        if not trust.allowed_for_cart:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{dish.name}: {trust.reason}")

    clear_cart(db, user)
    cart = get_or_create_active_cart(db, user.id)
    cart.restaurant_id = rest.id
    for item in chosen["items"]:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=item["dish_id"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )
        )
    m.status = "in_cart"
    m.steps_completed = list(m.steps_completed or []) + ["5. Loaded approved mission plan into cart"]
    db.commit()
    db.refresh(cart)
    return {
        "mission": serialize_mission(m),
        "cart": serialize_cart(db, cart, profile).model_dump(),
    }
