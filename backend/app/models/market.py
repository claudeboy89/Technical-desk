from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Market(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A bet market type (1X2, handicap, totals, BTTS, ...).

    Two quotes are only comparable for arbitrage when they reference the
    exact same market definition (same selections, same line/handicap value,
    same settlement rules) — never compare markets that are not strictly
    equivalent (section 5).
    """

    __tablename__ = "markets"

    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    sport_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    # Normalized selection keys this market exposes, e.g. ["1", "X", "2"]
    selections: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
