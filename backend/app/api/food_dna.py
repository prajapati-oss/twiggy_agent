from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services import food_dna_service

router = APIRouter(prefix="/api/food-dna", tags=["Food DNA"])


class CreatePreferenceRequest(BaseModel):
    category: str = Field(..., min_length=1, max_length=48)
    value: str = Field(..., min_length=1, max_length=120)
    source: str = Field(default="explicit")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class UpdatePreferenceRequest(BaseModel):
    value: Optional[str] = Field(default=None, min_length=1, max_length=120)
    status: Optional[str] = Field(default=None)
    source: Optional[str] = Field(default=None)


class TasteFeedbackRequest(BaseModel):
    dish_id: Optional[str] = None
    dish_name: str = Field(..., min_length=1, max_length=200)
    sentiment: str = Field(..., pattern="^(liked|disliked)$")
    notes: Optional[str] = Field(default=None, max_length=500)


@router.get("")
def get_food_dna(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return food_dna_service.build_food_dna_summary(db, current_user)


@router.post("/preferences", status_code=status.HTTP_201_CREATED)
def add_preference(
    payload: CreatePreferenceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    pref = food_dna_service.upsert_preference(
        db=db,
        user_id=current_user.id,
        category=payload.category,
        value=payload.value,
        source=payload.source,
        confidence=payload.confidence,
    )
    return {
        "id": pref.id,
        "category": pref.category,
        "value": pref.value,
        "source": pref.source,
        "confidence": pref.confidence,
        "status": pref.status,
    }


@router.put("/preferences/{pref_id}")
def edit_preference(
    pref_id: str,
    payload: UpdatePreferenceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    pref = food_dna_service.update_preference(
        db=db,
        user_id=current_user.id,
        pref_id=pref_id,
        value=payload.value,
        status_val=payload.status,
        source=payload.source,
    )
    return {
        "id": pref.id,
        "category": pref.category,
        "value": pref.value,
        "source": pref.source,
        "confidence": pref.confidence,
        "status": pref.status,
    }


@router.delete("/preferences/{pref_id}")
def remove_preference(
    pref_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    food_dna_service.delete_preference(db, current_user.id, pref_id)
    return {"deleted": True, "id": pref_id}


@router.post("/taste", status_code=status.HTTP_201_CREATED)
def add_taste_feedback(
    payload: TasteFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    row = food_dna_service.record_taste_feedback(
        db=db,
        user_id=current_user.id,
        dish_name=payload.dish_name,
        sentiment=payload.sentiment,
        dish_id=payload.dish_id,
        notes=payload.notes,
    )
    return {
        "id": row.id,
        "dish_id": row.dish_id,
        "dish_name": row.dish_name,
        "sentiment": row.sentiment,
    }
