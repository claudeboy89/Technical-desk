import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base
from app.models.enums import TransactionType
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Bankroll(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-user capital ledger summary. Row totals are derived from
    Transaction history and must only be mutated via bankroll service
    functions (never directly), so available/committed/reserved always
    reconcile with the transaction log.
    """

    __tablename__ = "bankrolls"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(8), default="COP", nullable=False)
    available_capital: Mapped[float] = mapped_column(
        Numeric(16, 2), default=lambda: get_settings().default_bankroll_cop, nullable=False
    )
    committed_capital: Mapped[float] = mapped_column(Numeric(16, 2), default=0, nullable=False)
    reserved_capital: Mapped[float] = mapped_column(Numeric(16, 2), default=0, nullable=False)
    realized_profit: Mapped[float] = mapped_column(Numeric(16, 2), default=0, nullable=False)
    realized_loss: Mapped[float] = mapped_column(Numeric(16, 2), default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="bankroll")
    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="bankroll", cascade="all, delete-orphan", order_by="Transaction.created_at"
    )


class Transaction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Append-only ledger entry. A bet is never counted as profit until its
    settlement produces a PAYOUT transaction (section 10).
    """

    __tablename__ = "transactions"

    bankroll_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bankrolls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("executions.id", ondelete="SET NULL")
    )
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String(512))

    bankroll: Mapped["Bankroll"] = relationship(back_populates="transactions")
