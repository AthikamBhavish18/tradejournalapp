import enum


class AccountKind(str, enum.Enum):
    EVAL = "eval"
    FUNDED = "funded"
    LIVE = "live"
    DEMO = "demo"


class TrailingDdBasis(str, enum.Enum):
    INTRADAY = "intraday"
    EOD = "eod"


class InstrumentKind(str, enum.Enum):
    FUTURES = "futures"
    FOREX = "forex"


class Side(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class Direction(int, enum.Enum):
    LONG = 1
    SHORT = -1


class TradeStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"
    VOIDED = "voided"  # [1.1] busted fills / fat-fingered manual entries


class TagKind(str, enum.Enum):
    SETUP = "setup"
    MISTAKE = "mistake"
    CONDITION = "condition"


class AttachmentKind(str, enum.Enum):
    ENTRY = "entry"
    EXIT = "exit"
    CONTEXT = "context"


class JournalKind(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


class ImportStatus(str, enum.Enum):
    PENDING_REVIEW = "pending_review"
    IMPORTED = "imported"
    FAILED = "failed"


class EventImpact(str, enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Session(str, enum.Enum):
    ASIA = "asia"
    LONDON = "london"
    LONDON_NY_OVERLAP = "london_ny_overlap"
    NY_AM = "ny_am"
    NY_PM = "ny_pm"
