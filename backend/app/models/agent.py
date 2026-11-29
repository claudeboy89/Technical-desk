import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import AgentStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Agent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One independent collector agent per operator (section 3/4).

    If an operator's agent fails, the others must keep running — agents are
    modeled and scheduled independently, never as a shared process.
    """

    __tablename__ = "agents"

    operator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operators.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[AgentStatus] = mapped_column(
        Enum(AgentStatus), default=AgentStatus.STOPPED, nullable=False
    )
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(1024))
    consecutive_errors: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    operator: Mapped["Operator"] = relationship(back_populates="agents")
    configuration: Mapped["AgentConfiguration"] = relationship(
        back_populates="agent", uselist=False, cascade="all, delete-orphan"
    )


class AgentConfiguration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-agent settings: polling interval, schedule, sports/markets scope."""

    __tablename__ = "agent_configurations"

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    enabled: Mapped[bool] = mapped_column(default=True, nullable=False)
    active_days: Mapped[list] = mapped_column(JSON, default=lambda: list(range(7)))
    active_from: Mapped[str | None] = mapped_column(String(5))  # "HH:MM"
    active_to: Mapped[str | None] = mapped_column(String(5))
    sport_slugs: Mapped[list] = mapped_column(JSON, default=list)
    market_slugs: Mapped[list] = mapped_column(JSON, default=list)
    max_quote_age_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    agent: Mapped["Agent"] = relationship(back_populates="configuration")
