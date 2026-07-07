from enum import Enum

class MethodFilter(str, Enum):
    FJ_MOCK = "fj-mock"
    NRECA = "nreca"

class OutputResolution(str, Enum):
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
