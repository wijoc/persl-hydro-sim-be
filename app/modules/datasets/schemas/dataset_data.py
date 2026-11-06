from datetime import date
from enum import Enum


MAX_DATASET_YEARS = 10


def is_whole_years_range(start: date, end: date) -> bool:
    """A dataset covers whole calendar years: 1 January of the start year to 31 December of the end year,
    at most MAX_DATASET_YEARS years.

    Normalization stores one annual row per year and dependable flow ranks per period across years,
    so partial years would distort both. See docs/dataset_period_rule.md.
    """
    return (
        (start.month, start.day) == (1, 1)
        and (end.month, end.day) == (12, 31)
        and 1 <= end.year - start.year + 1 <= MAX_DATASET_YEARS
    )


class DatasetStatus(str, Enum):
    NORMALIZED = "normalized"
    DRAFT = "draft"
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"
    NORMALIZING = "normalizing"
    ON_QUEUE_NORMALIZATION = "on-queue-normalization"
    ERROR_NORMALIZATION = "normalization-error"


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
