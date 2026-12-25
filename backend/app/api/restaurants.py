from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.database.session import get_db
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.commerce import DishOut, RestaurantOut
from app.services.menu_service import get_restaurant_menu
from app.services.restaurant_service import search_restaurants

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants & Menus"])


@router.get("", response_model=List[RestaurantOut])
def list_restaurants(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    vegetarian: Optional[bool] = Query(default=None),
    max_budget: Optional[float] = Query(default=None, gt=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, gt=0),
    query: Optional[str] = Query(default=None),
    only_open: Optional[bool] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=120),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> List[RestaurantOut]:
    profile = current_user.profile if current_user else None
    return search_restaurants(
        db=db,
        user_profile=profile,
        city=city,
        cuisine=cuisine,
        vegetarian=vegetarian,
        max_budget=max_budget,
        min_rating=min_rating,
        max_eta=max_eta,
        query=query,
        only_open=only_open,
        limit=limit,
    )


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
) -> RestaurantOut:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    return RestaurantOut.model_validate(restaurant)


@router.get("/{restaurant_id}/menu", response_model=List[DishOut])
def get_menu(
    restaurant_id: str,
    query: Optional[str] = Query(default=None),
    veg_only: Optional[bool] = Query(default=None),
    jain_only: Optional[bool] = Query(default=None),
    max_price: Optional[float] = Query(default=None, gt=0),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    safe_only: bool = Query(default=False),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> List[DishOut]:
    profile = current_user.profile if current_user else None
    return get_restaurant_menu(
        db=db,
        restaurant_id=restaurant_id,
        user_profile=profile,
        query=query,
        veg_only=veg_only,
        jain_only=jain_only,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        safe_only=safe_only,
    )
