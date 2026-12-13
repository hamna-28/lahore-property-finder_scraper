from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.search_run import SearchRun


class Property(Base):
    """A property result with its normalized fields and original API source in data."""

    __tablename__ = "properties"
    __table_args__ = (UniqueConstraint("search_run_id", "listing_id", name="uq_properties_search_listing"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    search_run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    listing_id: Mapped[str] = mapped_column(String, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    search_run: Mapped["SearchRun"] = relationship(back_populates="properties")
