from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.commerce import AddToCartRequest, CartOut, UpdateCartItemRequest
from app.services.cart_service import (
    add_to_cart,
    clear_cart,
    get_or_create_active_cart,
    remove_cart_item,
    serialize_cart,
    update_cart_item,
)

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartOut)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = get_or_create_active_cart(db, current_user.id)
    return serialize_cart(db, cart, current_user.profile)


@router.post("/items", response_model=CartOut)
def add_item(
    payload: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return add_to_cart(
        db=db,
        user=current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        active_budget=payload.active_budget,
    )


@router.put("/items/{dish_id}", response_model=CartOut)
def update_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return update_cart_item(
        db=db,
        user=current_user,
        dish_id=dish_id,
        quantity=payload.quantity,
        active_budget=payload.active_budget,
    )


@router.delete("/items/{dish_id}", response_model=CartOut)
def delete_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return remove_cart_item(db=db, user=current_user, dish_id=dish_id)


@router.delete("", response_model=CartOut)
def empty_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return clear_cart(db=db, user=current_user)
