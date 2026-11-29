from datetime import datetime

from sqlalchemy import JSON, DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class RadarAlert(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A divergence detected among INTERNATIONAL reference bookmakers (via
    The Odds API — see app/connectors/radar), never among the Colombian
    operators this project actually targets.

    This is a lead for the user to manually check against a real Colombian
    operator's own quote, never an executable opportunity: unlike
    app.models.surebet.Surebet, nothing here is backed by a verified
    Colombian quote, so it must never be surfaced next to, or confused
    with, a real surebet, and the execution engine must never read this
    table.
    """

    __tablename__ = "radar_alerts"

    sport_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    competition: Mapped[str] = mapped_column(String(255), nullable=False)
    home_team: Mapped[str] = mapped_column(String(255), nullable=False)
    away_team: Mapped[str] = mapped_column(String(255), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # [{"bookmaker": "betsson", "selection": "1", "odds": "2.02"}, ...] —
    # international bookmaker slugs (The Odds API's own), never a Colombian
    # Operator.id, so this can never be mistaken for a Surebet leg.
    legs: Mapped[list] = mapped_column(JSON, nullable=False)
    implied_probability_sum: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    roi_percent: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)

    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
