import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Quote(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A single odds quote for one selection of one market, from one operator,
    at one point in time. Quotes are append-only snapshots — never mutated —
    so staleness/age can always be computed from fetched_at.
    """

    __tablename__ = "quotes"

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    market_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    selection: Mapped[str] = mapped_column(String(64), nullable=False)
    odds: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    is_live: Mapped[bool] = mapped_column(default=False, nullable=False)
