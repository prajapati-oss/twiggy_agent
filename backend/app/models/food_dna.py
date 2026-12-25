import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utc_now


class UserFoodPreference(Base):
    __tablename__ = "user_food_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # category: cuisine | dish | ingredient_like | ingredient_dislike | spice_level | price_range | group_size
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    value: Mapped[str] = mapped_column(String(120), nullable=False)
    # source: explicit | inferred
    source: Mapped[str] = mapped_column(String(24), default="explicit", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    # status: active | suggested | rejected
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("user_id", "category", "value", name="uq_user_pref_cat_val"),
    )


class UserTasteHistory(Base):
    __tablename__ = "user_taste_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dish_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("dishes.id", ondelete="SET NULL"), nullable=True
    )
    dish_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # sentiment: liked | disliked
    sentiment: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
