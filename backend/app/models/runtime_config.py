from sqlalchemy import Boolean, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class RuntimeConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Singleton row holding the scanner's live, user-editable settings
    (section 4/14: on/off switch, scan intervals, minimum ROI filter).
    Exactly one row is expected to exist; app.services.runtime_config
    creates it on first access.
    """

    __tablename__ = "runtime_config"

    scanner_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    prematch_scan_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    live_scan_interval_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    min_roi_percent: Mapped[float] = mapped_column(Numeric(6, 3), default=0.5, nullable=False)
    # Pre-filled stake suggested in the opportunity list (section 8 Etapa 1);
    # the user can still type a different amount per opportunity before
    # executing — this only sets the starting value shown.
    default_stake_cop: Mapped[float] = mapped_column(Numeric(14, 2), default=1_000_000, nullable=False)
