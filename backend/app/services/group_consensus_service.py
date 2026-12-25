from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.cart import Cart, CartItem
from app.models.group_order import GroupCartItem, GroupMember, GroupOrder
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.cart_service import clear_cart, get_or_create_active_cart, serialize_cart
from app.services.food_trust_service import get_food_trust_status
from app.utils.normalization import normalize_allergens, normalize_city, normalize_diet


def create_group_consensus_plan(
    db: Session,
    owner: User,
    title: str,
    city: Optional[str],
    total_budget: Optional[float],
    members_input: List[Dict[str, Any]],
) -> Dict[str, Any]:
    if not members_input:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Group order requires at least one member.",
        )

    target_city = normalize_city(city) if city else (normalize_city(owner.profile.city) if owner.profile else "Bengaluru")

    group = GroupOrder(
        owner_user_id=owner.id,
        title=title.strip() or "Group Meal",
        city=target_city,
        total_budget=total_budget,
        status="planning",
    )
    db.add(group)
    db.flush()

    member_rows: List[GroupMember] = []
    for m in members_input:
        gm = GroupMember(
            group_id=group.id,
            name=str(m.get("name") or "Member").strip(),
            diet=normalize_diet(str(m.get("diet") or "veg")),
            allergens=normalize_allergens(m.get("allergens") or []),
            spice_preference=m.get("spice_preference"),
            notes=m.get("notes"),
        )
        db.add(gm)
        member_rows.append(gm)
    db.flush()

    # Find an open restaurant in target_city that can accommodate EVERY member safely
    open_restaurants = (
        db.query(Restaurant)
        .filter(func.lower(Restaurant.city) == target_city.lower(), Restaurant.is_open.is_(True))
        .order_by(Restaurant.rating.desc())
        .all()
    )

    chosen_restaurant: Optional[Restaurant] = None
    chosen_allocations: List[Dict[str, Any]] = []
    incompatible_reasons: List[str] = []

    for rest in open_restaurants:
        dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id, Dish.is_available.is_(True)).all()
        if not dishes:
            continue

        temp_alloc: List[Dict[str, Any]] = []
        running_total = 0.0
        all_ok = True

        for gm in member_rows:
            eligible = []
            for d in dishes:
                trust = get_food_trust_status(
                    dish_veg_type=d.veg_type,
                    dish_jain_friendly=d.jain_friendly,
                    dish_allergens=d.allergens,
                    user_diet=gm.diet,
                    user_allergens=gm.allergens,
                )
                if trust.allowed_for_cart:
                    eligible.append((d, trust))

            if not eligible:
                all_ok = False
                break

            # Prefer matching spice preference if specified, and fit within budget
            def _rank_key(pair):
                d_obj = pair[0]
                spice_diff = abs(d_obj.spice_level - gm.spice_preference) if gm.spice_preference is not None else 0
                return (spice_diff, d_obj.price if total_budget else -d_obj.rating, -d_obj.rating)

            eligible.sort(key=_rank_key)
            picked_dish, picked_trust = eligible[0]
            running_total = round(running_total + picked_dish.price, 2)
            temp_alloc.append(
                {
                    "member": gm,
                    "dish": picked_dish,
                    "note": (
                        f"Matches {gm.diet} diet"
                        + (f", no {', '.join(gm.allergens)}" if gm.allergens else "")
                        + f" ({picked_trust.status})."
                    ),
                }
            )

        if not all_ok:
            continue

        if total_budget is not None and running_total > total_budget:
            incompatible_reasons.append(
                f"{rest.name} accommodates all diets/allergens but cheapest combination is ₹{running_total:.2f} (> ₹{total_budget:.2f})."
            )
            continue

        chosen_restaurant = rest
        chosen_allocations = temp_alloc
        break

    if not chosen_restaurant:
        group.status = "no_match"
        db.commit()
        return {
            "found": False,
            "group_id": group.id,
            "reason": (
                f"Could not find a single open restaurant in {target_city} that satisfies all {len(member_rows)} "
                f"members' dietary/allergen restrictions"
                + (f" within ₹{total_budget:.2f}" if total_budget else "")
                + "."
            ),
            "details": incompatible_reasons[:3],
            "group": serialize_group(db, group),
        }

    group.restaurant_id = chosen_restaurant.id
    group.status = "proposed"
    for alloc in chosen_allocations:
        db.add(
            GroupCartItem(
                group_id=group.id,
                member_id=alloc["member"].id,
                dish_id=alloc["dish"].id,
                quantity=1,
                unit_price=alloc["dish"].price,
                approved=False,
                compatibility_note=alloc["note"],
            )
        )
    db.commit()
    db.refresh(group)

    return {
        "found": True,
        "group_id": group.id,
        "explanation": (
            f"Selected {chosen_restaurant.name} ({chosen_restaurant.cuisine}, {chosen_restaurant.rating}★) "
            f"because it has verified dishes for all {len(member_rows)} group members"
            + (f" within your ₹{total_budget:.0f} group budget." if total_budget else ".")
        ),
        "group": serialize_group(db, group),
    }


def serialize_group(db: Session, group: GroupOrder) -> Dict[str, Any]:
    rest = db.get(Restaurant, group.restaurant_id) if group.restaurant_id else None
    items_out: List[Dict[str, Any]] = []
    total_cost = 0.0
    for item in group.items:
        dish = item.dish or db.get(Dish, item.dish_id)
        member = item.member or db.get(GroupMember, item.member_id)
        line_sub = round(item.unit_price * item.quantity, 2)
        total_cost = round(total_cost + line_sub, 2)
        items_out.append(
            {
                "id": item.id,
                "member_id": item.member_id,
                "member_name": member.name if member else "Member",
                "member_diet": member.diet if member else "veg",
                "member_allergens": member.allergens if member else [],
                "dish_id": item.dish_id,
                "dish_name": dish.name if dish else item.dish_id,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": line_sub,
                "approved": item.approved,
                "compatibility_note": item.compatibility_note,
            }
        )

    return {
        "id": group.id,
        "owner_user_id": group.owner_user_id,
        "title": group.title,
        "city": group.city,
        "total_budget": group.total_budget,
        "restaurant_id": group.restaurant_id,
        "restaurant_name": rest.name if rest else None,
        "status": group.status,
        "total_cost": total_cost,
        "remaining_budget": round(group.total_budget - total_cost, 2) if group.total_budget is not None else None,
        "all_approved": bool(items_out) and all(i["approved"] for i in items_out),
        "members": [
            {
                "id": m.id,
                "name": m.name,
                "diet": m.diet,
                "allergens": m.allergens,
                "spice_preference": m.spice_preference,
            }
            for m in group.members
        ],
        "items": items_out,
    }


def get_group_for_owner(db: Session, owner: User, group_id: str) -> GroupOrder:
    group = db.get(GroupOrder, group_id)
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group order not found.")
    if group.owner_user_id != owner.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this group order.")
    return group


def approve_group_item(db: Session, owner: User, group_id: str, item_id: str, approved: bool = True) -> Dict[str, Any]:
    group = get_group_for_owner(db, owner, group_id)
    item = db.get(GroupCartItem, item_id)
    if not item or item.group_id != group.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group cart item not found.")
    item.approved = approved
    db.commit()
    db.refresh(group)
    return serialize_group(db, group)


def load_group_into_owner_cart(db: Session, owner: User, group_id: str) -> Dict[str, Any]:
    group = get_group_for_owner(db, owner, group_id)
    if not group.items or not group.restaurant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Group order has no items.")

    rest = db.get(Restaurant, group.restaurant_id)
    if not rest or not rest.is_open:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Group restaurant is currently closed.")

    # Revalidate every member's dish against that member's restrictions
    for item in group.items:
        dish = db.get(Dish, item.dish_id)
        member = db.get(GroupMember, item.member_id)
        if not dish or not dish.is_available:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Dish '{item.dish_id}' is unavailable.")
        if member:
            trust = get_food_trust_status(
                dish_veg_type=dish.veg_type,
                dish_jain_friendly=dish.jain_friendly,
                dish_allergens=dish.allergens,
                user_diet=member.diet,
                user_allergens=member.allergens,
            )
            if not trust.allowed_for_cart:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dish '{dish.name}' violates {member.name}'s restrictions: {trust.reason}",
                )

    clear_cart(db, owner)
    cart = get_or_create_active_cart(db, owner.id)
    cart.restaurant_id = group.restaurant_id
    merged: Dict[str, Dict[str, Any]] = {}
    for item in group.items:
        if item.dish_id in merged:
            merged[item.dish_id]["quantity"] += item.quantity
        else:
            merged[item.dish_id] = {"quantity": item.quantity, "unit_price": item.unit_price}

    for dish_id, info in merged.items():
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish_id,
                quantity=info["quantity"],
                unit_price=info["unit_price"],
            )
        )
    group.status = "in_cart"
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, owner.profile).model_dump()
