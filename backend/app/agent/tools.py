from collections import Counter
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.user import User
from app.services import (
    budget_optimizer_service,
    cart_service,
    confirmation_service,
    craving_service,
    decision_passport_service,
    food_dna_service,
    group_consensus_service,
    guardrail_service,
    menu_service,
    mission_service,
    order_service,
    recommendation_service,
    restaurant_service,
    substitution_service,
    what_if_service,
)


def get_user_preference_memory(db: Session, user_id: str) -> Dict[str, Any]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user_id, Order.order_status != "CANCELLED")
        .order_by(Order.created_at.desc())
        .limit(20)
        .all()
    )
    rest_counts: Counter[str] = Counter()
    dish_counts: Counter[str] = Counter()
    for o in orders:
        if o.restaurant:
            rest_counts[o.restaurant.name] += 1
        for item in o.items:
            dish_counts[item.dish_name_snapshot] += item.quantity

    return {
        "favorite_restaurants": [name for name, _ in rest_counts.most_common(3)],
        "favorite_dishes": [name for name, _ in dish_counts.most_common(5)],
    }


def build_agent_tools(db: Session, user: User, active_budget: Optional[float] = None) -> List[Any]:
    """Bind all 8 commerce tools + cart item update to the authenticated user & DB session."""

    @tool
    def search_restaurants(
        city: Optional[str] = None,
        cuisine: Optional[str] = None,
        vegetarian: Optional[bool] = None,
        max_budget: Optional[float] = None,
        min_rating: Optional[float] = None,
        max_eta: Optional[int] = None,
        query: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Search open restaurants by city, cuisine, vegetarian availability, budget, rating, max ETA, or keyword."""
        rows = restaurant_service.search_restaurants(
            db=db,
            user_profile=user.profile,
            city=city,
            cuisine=cuisine,
            vegetarian=vegetarian,
            max_budget=max_budget,
            min_rating=min_rating,
            max_eta=max_eta,
            query=query,
            only_open=True,
            limit=5,
        )
        cleaned = []
        for r in rows:
            cleaned.append(
                {
                    "id": r.id,
                    "name": r.name,
                    "city": r.city,
                    "cuisine": r.cuisine,
                    "rating": r.rating,
                    "eta_mins": r.estimated_eta_minutes,
                    "price_band": r.price_band,
                    "description": guardrail_service.neutralize_untrusted_text(r.description),
                }
            )
        return {"count": len(cleaned), "restaurants": cleaned}

    @tool
    def get_menu(
        restaurant_id: str,
        query: Optional[str] = None,
        veg_only: Optional[bool] = None,
        jain_only: Optional[bool] = None,
        max_price: Optional[float] = None,
        min_spice: Optional[int] = None,
        max_spice: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Get safe dishes for a restaurant filtered by user diet/allergens and optional spice/price/query."""
        try:
            dishes = menu_service.get_restaurant_menu(
                db=db,
                restaurant_id=restaurant_id,
                user_profile=user.profile,
                query=query,
                veg_only=veg_only,
                jain_only=jain_only,
                max_price=max_price,
                min_spice=min_spice,
                max_spice=max_spice,
                safe_only=True,
            )
            compact_dishes = [
                {
                    "id": d.id,
                    "name": d.name,
                    "price": d.price,
                    "veg_type": d.veg_type,
                    "jain": d.jain_friendly,
                    "spice": d.spice_level,
                    "allergens": d.allergens,
                    "prep_mins": d.prep_minutes,
                    "rating": d.rating,
                }
                for d in dishes[:8]
            ]
            return {"restaurant_id": restaurant_id, "count": len(compact_dishes), "dishes": compact_dishes}
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def add_to_cart(dish_id: str, quantity: int = 1) -> Dict[str, Any]:
        """Add a dish to the user's cart after backend diet, allergen, restaurant, and budget validation."""
        try:
            cart = cart_service.add_to_cart(
                db=db, user=user, dish_id=dish_id, quantity=quantity, active_budget=active_budget
            )
            return cart.model_dump()
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def update_cart_item(dish_id: str, quantity: int) -> Dict[str, Any]:
        """Update quantity of a dish in the cart (set quantity=0 to remove)."""
        try:
            cart = cart_service.update_cart_item(
                db=db, user=user, dish_id=dish_id, quantity=quantity, active_budget=active_budget
            )
            return cart.model_dump()
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def view_cart() -> Dict[str, Any]:
        """View the user's current cart items, prices, total, ETA, and warnings."""
        cart = cart_service.get_or_create_active_cart(db, user.id)
        return cart_service.serialize_cart(db, cart, user.profile).model_dump()

    @tool
    def preview_order() -> Dict[str, Any]:
        """Generate an order preview and confirmation_id. Does NOT place the order."""
        try:
            prev = confirmation_service.preview_order(db=db, user=user, active_budget=active_budget)
            return prev.model_dump(mode="json")
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def place_order(confirmation_id: str, high_value_confirmed: bool = False) -> Dict[str, Any]:
        """Place an order using a valid confirmation_id after explicit user confirmation."""
        try:
            order = order_service.place_order(
                db=db,
                user=user,
                confirmation_id=confirmation_id,
                high_value_confirmed=high_value_confirmed,
                active_budget=active_budget,
            )
            return order.model_dump(mode="json")
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def track_order(order_id: Optional[str] = None) -> Dict[str, Any]:
        """Track the current status and delivery events of an order. If order_id is omitted, tracks the user's latest order."""
        try:
            if not order_id or not order_id.strip():
                orders = order_service.list_orders_for_user(db=db, user=user)
                if not orders:
                    return {"error": True, "message": "You have no orders yet."}
                order = orders[0]
            else:
                cleaned_id = order_id.strip().upper()
                try:
                    order = order_service.get_order_for_user(db=db, user=user, order_id=cleaned_id)
                except HTTPException:
                    if not cleaned_id.startswith("ORD-"):
                        order = order_service.get_order_for_user(db=db, user=user, order_id=f"ORD-{cleaned_id}")
                    else:
                        raise
            return {
                "id": order.id,
                "restaurant_name": order.restaurant_name,
                "order_status": order.order_status,
                "total_amount": order.total_amount,
                "estimated_delivery_minutes": order.estimated_delivery_minutes,
                "delivery_address": order.delivery_address,
                "items": [
                    {"name": it.dish_name_snapshot, "qty": it.quantity, "subtotal": it.subtotal}
                    for it in order.items
                ],
                "events": [
                    {"status": ev.status, "message": ev.message}
                    for ev in order.events
                ],
            }
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def cancel_order(order_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Cancel an order if it is still in PLACED or ACCEPTED status."""
        try:
            order = order_service.cancel_order_for_user(db=db, user=user, order_id=order_id, reason=reason)
            return order.model_dump(mode="json")
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def get_food_dna() -> Dict[str, Any]:
        """Retrieve the user's persistent Food DNA (cuisines, spice preference, disliked ingredients, budget, history)."""
        return food_dna_service.build_food_dna_summary(db, user)

    @tool
    def save_food_preference(category: str, value: str) -> Dict[str, Any]:
        """Save an explicit food preference to the user's Food DNA. Category: cuisine, dish, ingredient_like, ingredient_dislike, spice_level, price_range."""
        try:
            pref = food_dna_service.upsert_preference(
                db=db, user_id=user.id, category=category, value=value, source="explicit", confidence=1.0
            )
            return {"saved": True, "id": pref.id, "category": pref.category, "value": pref.value}
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def optimize_meal_budget(
        budget: float,
        people: int = 1,
        mode: str = "BEST_VALUE",
        cuisine: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Optimize a meal combination for N people within budget using mode CHEAPEST, BEST_VALUE, or BEST_RATED."""
        return budget_optimizer_service.optimize_meal_budget(
            db=db, user=user, budget=budget, people=people, mode=mode, cuisine=cuisine
        )

    @tool
    def recommend_dishes_explained(
        cuisine: Optional[str] = None,
        max_budget: Optional[float] = None,
        desired_spice: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Recommend safe dishes ranked by Food DNA, rating, ETA, and budget with transparent explanations."""
        recs = recommendation_service.recommend_dishes_explained(
            db=db, user=user, cuisine=cuisine, max_budget=max_budget, desired_spice=desired_spice, limit=5
        )
        return {"count": len(recs), "recommendations": recs}

    @tool
    def find_substitutions(
        target_dish_id: Optional[str] = None,
        cheaper: bool = False,
        less_spicy: bool = False,
    ) -> Dict[str, Any]:
        """Find safe alternative dishes for an item currently in the user's cart."""
        try:
            return substitution_service.find_substitutions_for_cart_item(
                db=db, user=user, target_dish_id=target_dish_id, cheaper=cheaper, less_spicy=less_spicy
            )
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def replace_cart_item(old_dish_id: str, new_dish_id: str) -> Dict[str, Any]:
        """Replace an existing dish in the cart with a safer/cheaper/milder dish without creating duplicates."""
        try:
            return substitution_service.replace_cart_item(
                db=db, user=user, old_dish_id=old_dish_id, new_dish_id=new_dish_id
            )
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def plan_group_order(
        members: List[Dict[str, Any]],
        total_budget: Optional[float] = None,
        title: str = "Group Meal",
    ) -> Dict[str, Any]:
        """Plan a group order accommodating independent dietary & allergen restrictions for multiple members."""
        try:
            return group_consensus_service.create_group_consensus_plan(
                db=db, owner=user, title=title, city=None, total_budget=total_budget, members_input=members
            )
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    @tool
    def run_food_mission(objective: str, budget: Optional[float] = None, people: Optional[int] = None) -> Dict[str, Any]:
        """Plan an end-to-end food mission (e.g. '₹700 dinner for 4 people') and return primary & alternative meal plans."""
        return mission_service.create_food_mission(
            db=db, user=user, objective=objective, budget_override=budget, people_override=people
        )

    @tool
    def simulate_what_if(
        baseline_budget: float,
        baseline_people: int,
        new_budget: Optional[float] = None,
        new_people: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Simulate a What-If meal scenario (e.g. increasing budget or changing people count) without changing the cart."""
        return what_if_service.simulate_what_if(
            db=db,
            user=user,
            baseline_budget=baseline_budget,
            baseline_people=baseline_people,
            new_budget=new_budget,
            new_people=new_people,
        )

    @tool
    def interpret_craving(craving_text: str, max_budget: Optional[float] = None) -> Dict[str, Any]:
        """Match sensory/texture/mood cravings (e.g. 'crispy, cheesy and spicy') to safe catalogue dishes."""
        return craving_service.interpret_craving(
            db=db, user=user, craving_text=craving_text, max_budget=max_budget
        )

    @tool
    def get_decision_passport(dish_id: str) -> Dict[str, Any]:
        """Generate an evidence-backed Decision Passport for a dish showing verified data vs unverified fields."""
        try:
            return decision_passport_service.generate_decision_passport(db=db, user=user, dish_id=dish_id)
        except HTTPException as exc:
            return {"error": True, "message": exc.detail}

    return [
        search_restaurants,
        get_menu,
        add_to_cart,
        update_cart_item,
        view_cart,
        preview_order,
        place_order,
        track_order,
        cancel_order,
        get_food_dna,
        save_food_preference,
        optimize_meal_budget,
        recommend_dishes_explained,
        find_substitutions,
        replace_cart_item,
        plan_group_order,
        run_food_mission,
        simulate_what_if,
        interpret_craving,
        get_decision_passport,
    ]
