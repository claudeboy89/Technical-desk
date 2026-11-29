from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Event(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A sporting event (match), normalized across operators.

    Operators name/identify the same real-world event differently; the
    matching/normalization step that resolves operator-specific event ids to
    one Event row belongs to the collection pipeline (Fase 6), not here.
    """

    __tablename__ = "events"

    sport_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    competition: Mapped[str] = mapped_column(String(255), nullable=False)
    home_team: Mapped[str] = mapped_column(String(255), nullable=False)
    away_team: Mapped[str] = mapped_column(String(255), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    is_live: Mapped[bool] = mapped_column(default=False, nullable=False)
    live_minute: Mapped[int | None] = mapped_column(Integer)
    live_score_home: Mapped[int | None] = mapped_column(Integer)
    live_score_away: Mapped[int | None] = mapped_column(Integer)
    live_status: Mapped[str | None] = mapped_column(String(64))
    live_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
