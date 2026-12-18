import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

ID = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", validate_default=True, allow_inf_nan=False, strict=True
    )


class Backend(Strict):
    kind: Literal["fixture", "jsbsim"]
    aircraft_id: Literal["test_only", "AT1"]
    physics_rate_hz: Literal[100] = 100


class Simulation(Strict):
    base_rate_hz: Literal[200] = 200
    duration_s: int = Field(ge=1, le=120)
    segment: Literal["nominal_stabilized", "profile"] = "nominal_stabilized"
    terminate_on_invalid: Literal[True] = True


Vec = Annotated[
    list[Annotated[float, Field(ge=-3, le=3)]], Field(min_length=3, max_length=3)
]


class Mount(Strict):
    id: ID
    xyz_m: Vec
    quat_wxyz: list[float] = Field(min_length=4, max_length=4)

    @model_validator(mode="after")
    def unit(self):
        if abs(sum(x * x for x in self.quat_wxyz) - 1) > 1e-6:
            raise ValueError("non-unit quaternion")
        return self


class Params(Strict):
    calibration_id: ID = "uncalibrated_v1"
    latency_ms: int = Field(default=0, ge=0, le=5000)
    dropout_p: float = Field(default=0, ge=0, le=1)
    gain: float = Field(default=1, gt=0, le=10)
    bias: float = Field(default=0, ge=-1e5, le=1e5)
    walk_std: float = Field(default=0, ge=0, le=1000)
    noise_std: float = Field(default=0, ge=0, le=1000)
    gyro_noise_std: float = Field(default=0, ge=0, le=10)
    limit: float = Field(default=1e6, gt=0, le=1e9)
    quantum: float = Field(default=0, ge=0, le=100)
    tau_s: float = Field(default=1, gt=0, le=100)


class Device(Strict):
    id: ID
    mount: ID
    plugin: Literal["imu6", "barometer"]
    sample_hz: int = Field(ge=1, le=100)
    params: Params = Params()


class Suite(Strict):
    schema_version: Literal[1]
    cockpit_frame: Literal["cockpit_frd"]
    origin_m: Vec
    mounts: list[Mount] = Field(min_length=1, max_length=16)
    sensors: list[Device] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def refs(self):
        for items in (self.mounts, self.sensors):
            if len({a.id for a in items}) != len(items):
                raise ValueError("duplicate id")
        for s in self.sensors:
            if s.mount not in {a.id for a in self.mounts}:
                raise ValueError("unknown mount")
        return self


class Event(Strict):
    family: Literal["vertical_wind", "instrument_offset", "pressure_offset"]
    start_s: int = Field(ge=1)
    end_s: int
    delta: float


class Camera(Strict):
    backend: Literal["at1_panel", "flightgear"]
    xyz_m: Vec = [-0.8, 0.0, 0.0]
    sample_hz: Literal[1, 2, 5, 10, 20] = 5
    fov_deg: float = Field(default=70, ge=50, le=90)

    @model_validator(mode="after")
    def compatible(self):
        if self.backend == "flightgear":
            raise ValueError(
                "FlightGear pose and image synchronization not certified by integration tests"
            )
        x, y, z = self.xyz_m
        if not -0.95 <= x <= -0.6 or abs(y) > 0.1 or abs(z) > 0.1:
            raise ValueError("panel view outside geometry")
        return self


class Proxies(Strict):
    resonance_hz: float = Field(default=90, ge=30, le=120)


class Scenario(Strict):
    source_kind: Literal[
        "manual", "statistical", "public_informed", "agent_proposed"
    ] = "manual"
    generator: Literal["manual", "coverage_v1"] = "manual"
    evidence: str | None = None
    proposal_hash: str | None = None
    model: str | None = None
    target: (
        Annotated[
            list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=3, max_length=3)
        ]
        | None
    ) = None
    proposal: dict | None = None

    @model_serializer(mode="wrap")
    def compact(self, serialize):
        obj = serialize(self)
        return {
            k: v
            for k, v in obj.items()
            if k not in ("target", "proposal") or v is not None
        }


class Agent(Strict):
    kind: Literal["baseline", "local-llm"] = "baseline"
    decision_rate_hz: Literal[1] = 1
    blinded: Literal[True] = True
    timeout_s: float = Field(default=30, gt=0, le=120)


class Config(Strict):
    schema_version: Literal[1]
    experiment_id: ID
    seed: int = Field(ge=0, lt=2**63)
    index: int = Field(default=0, ge=0, lt=2**32)
    backend: Backend
    simulation: Simulation
    suite: Suite | None = None
    scenario: Scenario = Scenario()
    agent: Agent = Agent()
    proxies: Proxies | None = None
    camera: Camera | None = None
    events: list[Event] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def compatible(self):
        if (self.backend.kind == "fixture") != (
            self.backend.aircraft_id == "test_only"
        ):
            raise ValueError("incompatible aircraft")
        if (self.suite is None) != (self.backend.kind == "fixture"):
            raise ValueError("JSBSim requires sensor suite, fixtures forbid it")
        if self.proxies and (
            not self.suite
            or "panel_center" not in [m.id for m in self.suite.mounts]
            or any(s.id in ("panel_mode", "panel_light") for s in self.suite.sensors)
        ):
            raise ValueError("proxies require panel_center and reserved IDs")
        if self.camera and not self.suite:
            raise ValueError("camera requires AT1")
        if self.simulation.segment == "profile" and (
            not self.suite
            or self.simulation.duration_s != 120
            or self.events
            or self.agent.kind != "baseline"
        ):
            raise ValueError("profile requires 120 s AT1 baseline without anomalies")
        from .events import CATALOG

        sc = self.scenario
        if sc.source_kind == "public_informed":
            from .scenarios import evidence_for

            if (
                not sc.evidence
                or len(self.events) != 1
                or evidence_for(sc.evidence) != self.events[0].family
            ):
                raise ValueError("missing or incompatible source")
        elif sc.evidence is not None:
            raise ValueError("unexpected evidence")
        if sc.source_kind != "manual" and (
            not sc.proposal_hash or sc.generator == "manual"
        ):
            raise ValueError("missing proposal provenance")
        if sc.proposal is not None:
            from .scenarios import Proposal

            p = Proposal.model_validate(sc.proposal)
            if (
                digest(sc.proposal) != sc.proposal_hash
                or p.duration_s != self.simulation.duration_s
                or (self.events[0].family if self.events else "normal") != p.family
            ):
                raise ValueError("inconsistent proposal")
        if sc.source_kind == "manual" and any(
            (sc.proposal, sc.proposal_hash, sc.model, sc.target)
        ):
            raise ValueError("unexpected manual provenance")
        if sc.source_kind == "agent_proposed":
            import re

            from .agents import MODEL

            if sc.model != MODEL and not re.fullmatch(
                r"inverse-rbf-v1/[0-9a-f]{64}", sc.model or ""
            ):
                raise ValueError("unsupported agent")
            if sc.proposal is None or (sc.model != MODEL) != (sc.target is not None):
                raise ValueError("missing agent proposal or learned target")

        if len(set(e.family for e in self.events)) != len(self.events):
            raise ValueError("duplicate event family")
        for e in self.events:
            if (
                not self.suite
                or not e.start_s < e.end_s <= self.simulation.duration_s
                or not 0.1 <= abs(e.delta) <= CATALOG[e.family][2]
            ):
                raise ValueError("unsupported schedule or intensity")
            if e.family == "pressure_offset" and not any(
                s.plugin == "barometer" for s in self.suite.sensors
            ):
                raise ValueError("missing barometer")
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
    if not isinstance(raw, dict):
        raise ValueError("expected configuration mapping")
    if "sensors_config" in raw:
        ref = (Path(path).resolve().parent / raw.pop("sensors_config")).resolve()
        if (
            ref.parent != Path(path).resolve().parent
            or ref.suffix != ".yaml"
            or "suite" in raw
        ):
            raise ValueError("invalid sensor config")
        raw["suite"] = yaml.safe_load(ref.read_text(encoding="utf-8-sig"))
    return Config.model_validate(raw)
