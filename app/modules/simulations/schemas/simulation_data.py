from enum import Enum


class SimulationStatus(str, Enum):
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    UNABLE_TO_RUN = "unable_to_run"

class SimulationRunMode(str, Enum):
    AUTOMATIC = "automatic"
    MANUAL = "manual"

class SimulationHistoryStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"

class SimulationResolution(str, Enum):
    DAILY = "daily"
    MONTHLY = "monthly"

class ComparisonMethod(str, Enum):
    BETWEEN_METHOD = "betweenmethod"
    BETWEEN_PROJECTS = "betweenprojects"
    BETWEEN_PROJECT_CALIBRATION = "betweenprojectcalibration"
    BETWEEN_SIMULATIONS = "betweensimulations"