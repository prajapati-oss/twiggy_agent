import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.user import User, UserProfile
from app.schemas.auth import EvalTokenRequest, RegisterRequest, UserProfileUpdate
from app.utils.normalization import CITY_CENTER_COORDS, normalize_allergens, normalize_city, normalize_diet

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(user_id: str, expires_minutes: Optional[int] = None) -> str:
    settings = get_settings()
    expire_delta = timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> str:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: Optional[str] = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )
        return user_id
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, str]:
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    city = normalize_city(payload.city) or "Bengaluru"
    coords = CITY_CENTER_COORDS.get(city, (None, None))
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        is_eval=False,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        address=payload.address.strip(),
        city=city,
        latitude=coords[0],
        longitude=coords[1],
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergens(payload.allergens),
        default_budget=payload.default_budget,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)
    return user, token


def authenticate_user(db: Session, email: str, password: str) -> tuple[User, str]:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user.id)
    return user, token


def create_eval_user_and_token(db: Session, payload: EvalTokenRequest) -> str:
    unique_suffix = secrets.token_hex(8)
    city = normalize_city(payload.city) or "Bengaluru"
    coords = CITY_CENTER_COORDS.get(city, (None, None))
    lat = payload.latitude if payload.latitude is not None else coords[0]
    lng = payload.longitude if payload.longitude is not None else coords[1]

    user = User(
        name=f"Eval User {unique_suffix[:6]}",
        email=f"eval_{unique_suffix}@eval.twiggy.local",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        is_eval=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        address=payload.address or f"Eval Address, {city}",
        city=city,
        latitude=lat,
        longitude=lng,
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergens(payload.allergens),
        default_budget=payload.budget,
    )
    db.add(profile)
    db.commit()
    return create_access_token(user.id)


def get_user_or_401(db: Session, token: str) -> User:
    user_id = decode_access_token(token)
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
        )
    return user


def update_user_profile(db: Session, user: User, payload: UserProfileUpdate) -> UserProfile:
    profile = user.profile
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)

    data = payload.model_dump(exclude_unset=True)
    if "city" in data and data["city"]:
        data["city"] = normalize_city(data["city"])
        if "latitude" not in data and "longitude" not in data:
            coords = CITY_CENTER_COORDS.get(data["city"])
            if coords:
                profile.latitude, profile.longitude = coords
    if "diet" in data and data["diet"]:
        data["diet"] = normalize_diet(data["diet"])
    if "allergens" in data and data["allergens"] is not None:
        data["allergens"] = normalize_allergens(data["allergens"])

    for k, v in data.items():
        setattr(profile, k, v)

    db.commit()
    db.refresh(profile)
    return profile
