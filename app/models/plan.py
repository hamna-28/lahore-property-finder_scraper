from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.subscription import Subscription

PLAN_CATALOG = (
    {"id": "free", "name": "Free", "price": 0, "credits": 5, "duration_days": 30, "available": True},
    {"id": "basic", "name": "Basic", "price": None, "credits": None, "duration_days": None, "available": False},
    {"id": "standard", "name": "Standard", "price": None, "credits": None, "duration_days": None, "available": False},
    {"id": "premium", "name": "Premium", "price": None, "credits": None, "duration_days": None, "available": False},
)


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    price: Mapped[int | None] = mapped_column(Integer)
    credits: Mapped[int | None] = mapped_column(Integer)
    duration_days: Mapped[int | None] = mapped_column(Integer)
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="plan")
