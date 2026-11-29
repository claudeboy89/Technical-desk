import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ExecutionLegStatus, ExecutionStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Execution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One semi-automatic execution of a surebet (section 8): the full
    seleccion -> validacion -> calculo -> preparacion -> autorizacion ->
    envio -> seguimiento flow for a single opportunity.
    """

    __tablename__ = "executions"

    surebet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("surebets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus), default=ExecutionStatus.SELECTED, nullable=False, index=True
    )

    requested_capital: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    revalidated_roi_percent: Mapped[float | None] = mapped_column(Numeric(10, 4))
    expected_profit: Mapped[float | None] = mapped_column(Numeric(14, 2))

    # Snapshot of the evaluate_surebet() result produced by validate():
    # [{"operator_id", "selection", "odds", "effective_odds", "stake"}, ...]
    # prepare() turns this into ExecutionLeg rows without recomputing it.
    validated_legs: Mapped[list | None] = mapped_column(JSON)
    last_error: Mapped[str | None] = mapped_column(String(1024))

    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authorized_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    surebet: Mapped["Surebet"] = relationship(back_populates="executions")
    legs: Mapped[list["ExecutionLeg"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan", order_by="ExecutionLeg.created_at"
    )


class ExecutionLeg(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One per-operator bet placement within an Execution.

    accepted_odds/accepted_stake record what the operator actually
    confirmed, which may differ from requested_odds/requested_stake — a
    submitted request is never treated as an accepted bet until confirmed
    (section 8 Etapa 6, section 9).
    """

    __tablename__ = "execution_legs"

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("executions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operators.id", ondelete="RESTRICT"), nullable=False
    )
    selection: Mapped[str] = mapped_column(String(64), nullable=False)

    requested_odds: Mapped[float] = mapped_column(Numeric(10, 3), nullable=False)
    requested_stake: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)

    accepted_odds: Mapped[float | None] = mapped_column(Numeric(10, 3))
    accepted_stake: Mapped[float | None] = mapped_column(Numeric(14, 2))

    status: Mapped[ExecutionLegStatus] = mapped_column(
        Enum(ExecutionLegStatus), default=ExecutionLegStatus.PREPARED, nullable=False, index=True
    )
    operator_bet_id: Mapped[str | None] = mapped_column(String(255))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(String(1024))

    # Idempotency key sent to the operator connector so a retry after an
    # unknown/timeout result never places a duplicate bet (section 9).
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    execution: Mapped["Execution"] = relationship(back_populates="legs")
