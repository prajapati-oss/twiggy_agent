from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import UserProfileOut, UserProfileUpdate
from app.services.auth_service import update_user_profile

router = APIRouter(prefix="/api/profile", tags=["User Profile"])


@router.get("", response_model=UserProfileOut)
def get_profile(current_user: User = Depends(get_current_user)) -> UserProfileOut:
    return UserProfileOut.model_validate(current_user.profile)


@router.put("", response_model=UserProfileOut)
def put_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    profile = update_user_profile(db, current_user, payload)
    return UserProfileOut.model_validate(profile)


@router.patch("", response_model=UserProfileOut)
def patch_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    profile = update_user_profile(db, current_user, payload)
    return UserProfileOut.model_validate(profile)
