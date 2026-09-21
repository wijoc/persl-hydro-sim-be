from enum import Enum


class DatasetStatus(str, Enum):
    NORMALIZED = "normalized"
    VALIDATING = "validating"
    DRAFT = "draft"
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"
    NORMALIZING = "normalizing"
    ON_QUEUE_VALIDATION = "on-queue-validation"
    ON_QUEUE_NORMALIZATION = "on-queue-normalization"
    ERROR_NORMALIZATION = "normalization-error"
    ERROR_VALIDATION = "validation-error"


class DatasetTimeSeriesStatus(str, Enum):
    MISSING = "missing"
    VALID = "valid"
    INVALID = "invalid"
    PENDING = "pending"


class ETSource(str, Enum):
    MANUAL = "manual"
    PENMAN = "penman-montheit" # Penman Montheit Equation
    PENMAN_MOD = "penman-mod" # Penman Modifikasi 


class InputResolution(str, Enum):
    DAILY = "daily" 
    BIWEEKLY = "biweekly" # 2 week
    MONTHLY = "monthly"


class NormalizationMode(str, Enum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"
