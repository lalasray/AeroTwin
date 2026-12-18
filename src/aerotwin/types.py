from dataclasses import dataclass
from typing import Protocol

from .config import Config


@dataclass(frozen=True)
class AircraftTruth:
    run_id: str
    tick: int
    t_ns: int
    altitude_m: float
    speed_mps: float
    model_id: str
    valid: bool = True


class AircraftBackend(Protocol):
    def reset(self, c: Config) -> None: ...
    def step(self, tick: int, t_ns: int) -> AircraftTruth: ...
    def close(self) -> None: ...
