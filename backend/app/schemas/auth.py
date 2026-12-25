from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.utils.normalization import normalize_allergens, normalize_city, normalize_diet


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    city: str = Field(default="Bengaluru", min_length=1, max_length=100)
    address: str = Field(default="Default Address", min_length=1, max_length=500)
    diet: str = Field(default="veg")
    allergens: List[str] = Field(default_factory=list)
    default_budget: Optional[float] = Field(default=None, gt=0)

    @field_validator("city")
    @classmethod
    def _city(cls, v: str) -> str:
        return normalize_city(v) or "Bengaluru"

    @field_validator("diet")
    @classmethod
    def _diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="veg")
    allergens: List[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru")
    budget: Optional[float] = Field(default=None, gt=0)
    address: Optional[str] = Field(default=None, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @field_validator("diet")
    @classmethod
    def _diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)

    @field_validator("city")
    @classmethod
    def _city(cls, v: str) -> str:
        return normalize_city(v) or "Bengaluru"


class EvalTokenResponse(BaseModel):
    token: str


class UserProfileOut(BaseModel):
    user_id: str
    address: str
    city: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    diet: str
    allergens: List[str]
    default_budget: Optional[float] = None

    model_config = {"from_attributes": True}


class UserProfileUpdate(BaseModel):
    address: Optional[str] = Field(default=None, min_length=1, max_length=500)
    city: Optional[str] = Field(default=None, min_length=1, max_length=100)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[float] = Field(default=None, gt=0)

    @field_validator("city")
    @classmethod
    def _city(cls, v: Optional[str]) -> Optional[str]:
        return normalize_city(v) if v is not None else None

    @field_validator("diet")
    @classmethod
    def _diet(cls, v: Optional[str]) -> Optional[str]:
        return normalize_diet(v) if v is not None else None

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return normalize_allergens(v) if v is not None else None


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    is_eval: bool
    created_at: datetime
    profile: Optional[UserProfileOut] = None

    model_config = {"from_attributes": True}
