from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services import (
    budget_optimizer_service,
    group_consensus_service,
    recommendation_service,
    substitution_service,
)

router = APIRouter(tags=["Concierge Intelligence"])


class BudgetOptimizeRequest(BaseModel):
    budget: float = Field(..., gt=0)
    people: int = Field(default=1, ge=1, le=10)
    mode: str = Field(default="BEST_VALUE")
    city: Optional[str] = None
    cuisine: Optional[str] = None


class FindSubRequest(BaseModel):
    target_dish_id: Optional[str] = None
    cheaper: bool = False
    less_spicy: bool = False
    same_restaurant: bool = True


class ApplySubRequest(BaseModel):
    old_dish_id: str
    new_dish_id: str


class GroupMemberInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    diet: str = Field(default="veg")
    allergens: List[str] = Field(default_factory=list)
    spice_preference: Optional[int] = Field(default=None, ge=0, le=5)
    notes: Optional[str] = None


class CreateGroupRequest(BaseModel):
    title: str = Field(default="Group Meal", max_length=160)
    city: Optional[str] = None
    total_budget: Optional[float] = Field(default=None, gt=0)
    members: List[GroupMemberInput] = Field(..., min_length=1, max_length=12)


class ApproveItemRequest(BaseModel):
    approved: bool = True


@router.post("/api/concierge/optimize-budget")
def optimize_budget(
    payload: BudgetOptimizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return budget_optimizer_service.optimize_meal_budget(
        db=db,
        user=current_user,
        budget=payload.budget,
        people=payload.people,
        mode=payload.mode,
        city=payload.city,
        cuisine=payload.cuisine,
    )


@router.get("/api/concierge/recommendations")
def get_explained_recommendations(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    max_budget: Optional[float] = Query(default=None, gt=0),
    desired_spice: Optional[int] = Query(default=None, ge=0, le=5),
    limit: int = Query(default=6, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    recs = recommendation_service.recommend_dishes_explained(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        max_budget=max_budget,
        desired_spice=desired_spice,
        limit=limit,
    )
    return {"count": len(recs), "recommendations": recs}


@router.post("/api/concierge/substitute/find")
def find_substitutions(
    payload: FindSubRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return substitution_service.find_substitutions_for_cart_item(
        db=db,
        user=current_user,
        target_dish_id=payload.target_dish_id,
        cheaper=payload.cheaper,
        less_spicy=payload.less_spicy,
        same_restaurant=payload.same_restaurant,
    )


@router.post("/api/concierge/substitute/apply")
def apply_substitution(
    payload: ApplySubRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return substitution_service.replace_cart_item(
        db=db,
        user=current_user,
        old_dish_id=payload.old_dish_id,
        new_dish_id=payload.new_dish_id,
    )


@router.post("/api/groups", status_code=status.HTTP_201_CREATED)
def create_group(
    payload: CreateGroupRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return group_consensus_service.create_group_consensus_plan(
        db=db,
        owner=current_user,
        title=payload.title,
        city=payload.city,
        total_budget=payload.total_budget,
        members_input=[m.model_dump() for m in payload.members],
    )


@router.get("/api/groups/{group_id}")
def get_group(
    group_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    group = group_consensus_service.get_group_for_owner(db, current_user, group_id)
    return group_consensus_service.serialize_group(db, group)


@router.post("/api/groups/{group_id}/items/{item_id}/approve")
def approve_group_item(
    group_id: str,
    item_id: str,
    payload: ApproveItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return group_consensus_service.approve_group_item(
        db=db,
        owner=current_user,
        group_id=group_id,
        item_id=item_id,
        approved=payload.approved,
    )


@router.post("/api/groups/{group_id}/load-cart")
def load_group_to_cart(
    group_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return group_consensus_service.load_group_into_owner_cart(db, current_user, group_id)
