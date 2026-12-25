from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.budget_optimizer_service import optimize_meal_budget


def simulate_what_if(
    db: Session,
    user: User,
    baseline_budget: float,
    baseline_people: int,
    new_budget: Optional[float] = None,
    new_people: Optional[int] = None,
    new_mode: Optional[str] = None,
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compare a baseline meal plan against a simulated 'What-If' scenario
    without modifying the user's active cart or saved profile.
    """
    sim_budget = new_budget if new_budget is not None else baseline_budget
    sim_people = new_people if new_people is not None else baseline_people
    sim_mode = new_mode or "BEST_VALUE"

    baseline = optimize_meal_budget(
        db=db,
        user=user,
        budget=baseline_budget,
        people=baseline_people,
        mode="BEST_VALUE",
        city=city,
        cuisine=cuisine,
    )
    simulated = optimize_meal_budget(
        db=db,
        user=user,
        budget=sim_budget,
        people=sim_people,
        mode=sim_mode,
        city=city,
        cuisine=cuisine,
    )

    base_plan = baseline["combinations"][0] if baseline.get("combinations") else None
    sim_plan = simulated["combinations"][0] if simulated.get("combinations") else None

    deltas: Dict[str, Any] = {
        "budget_change": round(sim_budget - baseline_budget, 2),
        "people_change": sim_people - baseline_people,
    }
    benefits: list[str] = []

    if base_plan and sim_plan:
        cost_diff = round(sim_plan["estimated_total"] - base_plan["estimated_total"], 2)
        rating_diff = round(sim_plan["avg_dish_rating"] - base_plan["avg_dish_rating"], 2)
        deltas["estimated_total_change"] = cost_diff
        deltas["avg_rating_change"] = rating_diff

        if rating_diff > 0:
            benefits.append(f"Average dish rating improves by +{rating_diff}★ ({sim_plan['avg_dish_rating']}★).")
        if sim_plan["restaurant_id"] != base_plan["restaurant_id"]:
            benefits.append(f"Unlocks {sim_plan['restaurant_name']} ({sim_plan['restaurant_rating']}★).")
        if sim_people > baseline_people:
            benefits.append(f"Accommodates {sim_people} people instead of {baseline_people}.")
        if cost_diff < 0:
            benefits.append(f"Saves ₹{abs(cost_diff):.2f} compared to baseline.")
        elif cost_diff > 0:
            benefits.append(f"Additional spend of ₹{cost_diff:.2f} for the upgraded configuration.")
    elif not base_plan and sim_plan:
        benefits.append(
            f"Increasing budget/adjusting parameters unlocks a valid meal at {sim_plan['restaurant_name']} for ₹{sim_plan['estimated_total']:.2f}."
        )
    elif base_plan and not sim_plan:
        benefits.append("The simulated constraint is too tight; no qualifying combination was found.")

    return {
        "baseline": base_plan,
        "simulated": sim_plan,
        "baseline_found": bool(base_plan),
        "simulated_found": bool(sim_plan),
        "deltas": deltas,
        "benefits": benefits,
        "simulated_reason": simulated.get("reason"),
    }
