from sqlalchemy import JSON, Boolean, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ConnectorType, OperatorStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Operator(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A bookmaker/operator (e.g. BetPlay, Wplay, 1xBet, Stake, Betsson, Codere).

    New operators are added as data rows here plus a connector module under
    app/connectors/operators/<slug>.py implementing the OperatorConnector
    interface — no core rebuild required (section 3/18).
    """

    __tablename__ = "operators"

    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str | None] = mapped_column(String(64))
    jurisdiction: Mapped[str | None] = mapped_column(String(128))

    status: Mapped[OperatorStatus] = mapped_column(
        Enum(OperatorStatus), default=OperatorStatus.PAUSED, nullable=False
    )
    connector_type: Mapped[ConnectorType] = mapped_column(
        Enum(ConnectorType), default=ConnectorType.SIMULATED, nullable=False
    )
    # Separate from connector_type (which only records *intent*): a human
    # sign-off that this operator's real connector — if one is even
    # registered in code — has been checked for authorization, security
    # and correctness (section 17 Fase 7). Both this flag AND a real
    # connector class must be present, AND REAL_EXECUTION_ENABLED must be
    # on, before any real connector is ever used (see connectors/*/registry.py).
    connector_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    available_sports: Mapped[list] = mapped_column(JSON, default=list)
    available_markets: Mapped[list] = mapped_column(JSON, default=list)

    max_poll_frequency_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    rate_limit_notes: Mapped[str | None] = mapped_column(String(512))

    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict)

    agents: Mapped[list["Agent"]] = relationship(back_populates="operator", cascade="all, delete-orphan")
    sessions: Mapped[list["OperatorSession"]] = relationship(
        back_populates="operator", cascade="all, delete-orphan"
    )
