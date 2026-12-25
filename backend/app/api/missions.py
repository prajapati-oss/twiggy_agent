from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services import (
    craving_service,
    decision_passport_service,
    menu_vision_service,
    mission_service,
    what_if_service,
)

router = APIRouter(prefix="/api/missions", tags=["Food Missions & Intelligence"])


class CreateMissionRequest(BaseModel):
    objective: str = Field(..., min_length=3, max_length=1000)
    budget: Optional[float] = Field(default=None, gt=0)
    people: Optional[int] = Field(default=None, ge=1, le=12)
    city: Optional[str] = None
    mode: str = Field(default="BEST_VALUE")


class WhatIfRequest(BaseModel):
    baseline_budget: float = Field(..., gt=0)
    baseline_people: int = Field(default=1, ge=1, le=12)
    new_budget: Optional[float] = Field(default=None, gt=0)
    new_people: Optional[int] = Field(default=None, ge=1, le=12)
    new_mode: Optional[str] = None
    cuisine: Optional[str] = None
    city: Optional[str] = None


class CravingRequest(BaseModel):
    craving: str = Field(..., min_length=2, max_length=500)
    max_budget: Optional[float] = Field(default=None, gt=0)
    city: Optional[str] = None


class MenuVisionRequest(BaseModel):
    image_base64: str = Field(default="")
    hint_text: str = Field(default="")


@router.get("")
def list_missions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return mission_service.list_missions_for_user(db, current_user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_mission(
    payload: CreateMissionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return mission_service.create_food_mission(
        db=db,
        user=current_user,
        objective=payload.objective,
        budget_override=payload.budget,
        people_override=payload.people,
        city_override=payload.city,
        mode=payload.mode,
    )


@router.post("/{mission_id}/load-cart")
def load_mission_cart(
    mission_id: str,
    plan_index: int = Query(default=0, ge=0, le=5),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return mission_service.load_mission_into_cart(db, current_user, mission_id, plan_index=plan_index)


@router.post("/{mission_id}/cancel")
def cancel_mission(
    mission_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return mission_service.cancel_mission(db, current_user, mission_id)


@router.post("/what-if")
def run_what_if(
    payload: WhatIfRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return what_if_service.simulate_what_if(
        db=db,
        user=current_user,
        baseline_budget=payload.baseline_budget,
        baseline_people=payload.baseline_people,
        new_budget=payload.new_budget,
        new_people=payload.new_people,
        new_mode=payload.new_mode,
        cuisine=payload.cuisine,
        city=payload.city,
    )


@router.post("/craving")
def analyze_craving(
    payload: CravingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return craving_service.interpret_craving(
        db=db,
        user=current_user,
        craving_text=payload.craving,
        max_budget=payload.max_budget,
        city=payload.city,
    )


@router.get("/passport/{dish_id}")
def get_decision_passport(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return decision_passport_service.generate_decision_passport(db, current_user, dish_id)


@router.post("/menu-vision")
def analyze_menu_vision(
    payload: MenuVisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return menu_vision_service.analyze_menu_image(
        db=db,
        user=current_user,
        image_base64=payload.image_base64,
        hint_text=payload.hint_text,
    )
