import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

ID = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class Backend(Strict):
    kind: Literal["fixture", "jsbsim"]
    aircraft_id: Literal["test_only", "AT1"]
    physics_rate_hz: Literal[100] = 100


class Simulation(Strict):
    base_rate_hz: Literal[200] = 200
    duration_s: int = Field(ge=1, le=120)
    segment: Literal["nominal_stabilized"] = "nominal_stabilized"
    terminate_on_invalid: Literal[True] = True


class Config(Strict):
    schema_version: Literal[1]
    experiment_id: ID
    seed: int = Field(ge=0, lt=2**63)
    index: int = Field(default=0, ge=0, lt=2**32)
    backend: Backend
    simulation: Simulation

    @model_validator(mode="after")
    def compatible(self):
        if (self.backend.kind == "fixture") != (
            self.backend.aircraft_id == "test_only"
        ):
            raise ValueError("incompatible aircraft")
        return self

    @property
    def run_id(self):
        return digest(self.model_dump())[:24]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def load(path):
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
    return Config.model_validate(raw)
