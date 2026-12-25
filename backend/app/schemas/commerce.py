from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_eta_minutes: Optional[int] = None
    eta_is_exact: Optional[bool] = None
    distance_km: Optional[float] = None

    model_config = {"from_attributes": True}


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: float
    prep_minutes: int
    rating: float
    is_available: bool
    trust_status: Optional[str] = None
    trust_reason: Optional[str] = None

    model_config = {"from_attributes": True}


class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)
    active_budget: Optional[float] = Field(default=None, gt=0)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=50)
    active_budget: Optional[float] = Field(default=None, gt=0)


class CartItemOut(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: List[str]
    quantity: int
    unit_price: float
    subtotal: float


class CartOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    items: List[CartItemOut]
    subtotal: float
    delivery_fee: float
    tax_amount: float
    total_amount: float
    estimated_delivery_minutes: Optional[int] = None
    eta_is_exact: Optional[bool] = None
    warnings: List[str] = Field(default_factory=list)


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    cart_id: str
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    items: List[CartItemOut]
    subtotal: float
    delivery_fee: float
    tax_amount: float
    total_amount: float
    estimated_delivery_minutes: int
    eta_is_exact: bool
    expires_at: datetime
    requires_high_value_confirmation: bool
    confirmation_instructions: str


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1, max_length=64)
    high_value_confirmed: bool = False


class OrderItemOut(BaseModel):
    id: str
    dish_id: str
    dish_name_snapshot: str
    quantity: int
    unit_price: float
    subtotal: float

    model_config = {"from_attributes": True}


class DeliveryEventOut(BaseModel):
    id: str
    status: str
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    confirmation_id: str
    subtotal: float
    delivery_fee: float
    tax_amount: float
    total_amount: float
    delivery_address: str
    order_status: str
    estimated_delivery_minutes: int
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemOut]
    events: List[DeliveryEventOut]

    model_config = {"from_attributes": True}


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)
