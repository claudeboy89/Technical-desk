import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import MatchPhase, SurebetStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Surebet(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A detected arbitrage opportunity across two or more operators for the
    same normalized market of the same event.

    `legs` holds a snapshot per selection: [{"operator_id", "selection",
    "odds", "quote_id", "fetched_at"}, ...] — the authoritative numbers used
    to compute roi/implied_probability_sum at detection time. Re-validation
    before execution (Fase 4, section 8 Etapa 2) re-queries live odds rather
    than trusting this snapshot.
    """

    __tablename__ = "surebets"

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sport_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    market_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    match_phase: Mapped[MatchPhase] = mapped_column(Enum(MatchPhase), nullable=False, index=True)

    legs: Mapped[list] = mapped_column(JSON, nullable=False)
    implied_probability_sum: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    roi_percent: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)

    status: Mapped[SurebetStatus] = mapped_column(
        Enum(SurebetStatus), default=SurebetStatus.DETECTED, nullable=False, index=True
    )
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_quote_age_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)

    executions: Mapped[list["Execution"]] = relationship(back_populates="surebet")
    event: Mapped["Event"] = relationship()
