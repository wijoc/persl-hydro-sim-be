from enum import Enum


class SimulationStatus(str, Enum):
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    UNABLE_TO_RUN = "unable_to_run"
    
class SimulationResolution(str, Enum):
    DAILY = "daily"
    MONTHLY = "monthly"