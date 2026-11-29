import enum


class OperatorStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    DISABLED = "disabled"
    ERROR = "error"


class ConnectorType(str, enum.Enum):
    OFFICIAL_API = "official_api"
    AUTHORIZED_FEED = "authorized_feed"
    PUBLIC_SOURCE = "public_source"
    BROWSER_AUTOMATION = "browser_automation"
    SIMULATED = "simulated"


class AgentStatus(str, enum.Enum):
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class MatchPhase(str, enum.Enum):
    PREMATCH = "prematch"
    LIVE = "live"


class SurebetStatus(str, enum.Enum):
    DETECTED = "detected"
    STALE = "stale"
    INVALIDATED = "invalidated"
    EXPIRED = "expired"


class ExecutionStatus(str, enum.Enum):
    SELECTED = "selected"
    VALIDATING = "validating"
    PREPARED = "prepared"
    AUTHORIZED = "authorized"
    SUBMITTING = "submitting"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"
    CLOSED_WITH_EXPOSURE = "closed_with_exposure"


class ExecutionLegStatus(str, enum.Enum):
    PREPARED = "prepared"
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PENDING = "pending"
    UNKNOWN = "unknown"
    VOIDED = "voided"
    SETTLED = "settled"


class TransactionType(str, enum.Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    STAKE_RESERVED = "stake_reserved"
    STAKE_RELEASED = "stake_released"
    PAYOUT = "payout"
    ADJUSTMENT = "adjustment"


class NotificationChannel(str, enum.Enum):
    IN_APP = "in_app"
    TELEGRAM = "telegram"
    EMAIL = "email"
