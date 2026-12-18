"""No truth, config paths or private labels cross the policy boundary."""

import hashlib
import json
import subprocess
import time
from collections import deque
from functools import lru_cache
from typing import Literal

from pydantic import Field

from .aircraft import ROOT
from .config import Strict, canonical, digest
from .sensors import FIELDS

TASKS = "agents/executed_tasks.parquet"
LOG = "agents/decisions.jsonl"
MODEL = "allenai_Olmo-3-7B-Instruct-Q4_K_M@0d00999146ae9606a15cf049858a2ccf46fe0706"
TASK_SCHEMA = dict(t_ns=int, action=str, checked=bool, discrepancy=bool)


class Task(Strict):
    action: Literal["maintain", "cross_check", "request_evidence"]
    confidence: float = Field(ge=0, le=1)
    uncertain: bool
    summary: str = Field(min_length=1, max_length=160)


class Inbox:
    def __init__(self):
        self.pending = {}
        self.latest = {}

    def queue(self, row):
        self.pending.setdefault(row["sensor_id"], deque()).append(row)

    def snapshot(self, panel, previous):
        now = panel["t_ns"]
        for key, q in self.pending.items():
            while q and q[0]["available_t_ns"] <= now:
                self.latest[key] = q.popleft()
        readings = []
        for r in self.latest.values():
            plugin = r["model_id"].removesuffix("_v1")
            readings.append(
                dict(
                    kind=plugin,
                    age_ns=now - r["sample_t_ns"],
                    valid=r["valid"],
                    values={k: r[k] for k in FIELDS[plugin]},
                )
            )
        return dict(
            objective="stabilized",
            altitude_m=panel["altitude_m"],
            speed_mps=panel["speed_mps"],
            readings=readings,
            previous=previous,
        )


def deviations(obs):
    """Dimensionless magnitudes relative to synthetic stabilized-flight bands."""
    ratios = {
        "altitude": abs(obs["altitude_m"] - 914.4) / 5,
        "speed": abs(obs["speed_mps"] - 48.768) / 2,
    }
    missing = not obs["readings"]
    for r in obs["readings"]:
        if not r["valid"] or r["age_ns"] > 1_000_000_000:
            missing = True
        elif r["kind"] == "barometer":
            ratios["pressure"] = max(
                ratios.get("pressure", 0), abs(r["values"]["pressure_pa"] - 90814) / 55
            )
        else:
            ratios["acceleration"] = max(
                ratios.get("acceleration", 0),
                abs(r["values"]["accel_z_mps2"] + 9.78) / 0.23,
            )
    return ratios, missing


def rule(obs):
    ratios, missing = deviations(obs)
    if max(ratios.values()) > 1:
        return Task(
            action="cross_check",
            confidence=0.8,
            uncertain=True,
            summary="Discrepancy in observed readings.",
        )
    if missing:
        return Task(
            action="request_evidence",
            confidence=0.4,
            uncertain=True,
            summary="Missing or stale evidence.",
        )
    return Task(
        action="maintain",
        confidence=0.7,
        uncertain=False,
        summary="Within synthetic reference bands.",
    )


@lru_cache(maxsize=2)
def checked(path, mtime, checksum):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != checksum:
            raise ValueError("model runtime checksum mismatch")


def local(prompt, cls, timeout):
    weights = ROOT / "models/olmo.gguf"
    binary = ROOT / "outputs/llama/llama-completion.exe"
    for path, h in [
        (weights, "f20a42d5d72d467c11aebd2de940389c4ad9511febf14957dbcfd3789bedf3bf"),
        (binary, "9e5a3ad06f4858e07951362772338c3ac3af5b3f912e9bf09de4caa3058ffa04"),
    ]:
        checked(path, path.stat().st_mtime_ns, h)
    args = [
        str(binary),
        "--offline",
        "-m",
        str(weights),
        "-ngl",
        "0",
        "-t",
        "8",
        "-c",
        "2048",
        "-n",
        "140",
        "--temp",
        "0",
        "--seed",
        "42",
        "--no-display-prompt",
        "--conversation",
        "--single-turn",
        "-j",
        canonical(cls.model_json_schema()),
        "-p",
        prompt,
    ]
    result = subprocess.run(
        args, capture_output=True, timeout=timeout, check=True, stdin=subprocess.DEVNULL
    )
    return parse_completion(cls, result.stdout)


def parse_completion(cls, stdout):
    # llama-completion b13435 prints a fixed EOS marker on its output stream.
    payload = stdout.decode("utf8").strip().removesuffix(" [end of text]")
    return cls.model_validate_json(payload)


def decide(obs, agent):
    ratios, missing = deviations(obs)
    prompt = (
        "Choose a simulated monitoring task. These deviation ratios have already been computed. "
        "If the largest ratio exceeds 1.0 choose cross_check. Otherwise if missing is true choose request_evidence. "
        "Otherwise choose maintain. Output JSON with action, confidence (0 to 1), uncertain (boolean), "
        "summary (one short sentence without numbers). "
        + canonical(dict(ratios=ratios, largest=max(ratios.values()), missing=missing))
    )
    start = time.monotonic()
    error = None
    requested = None
    if agent.kind == "local-llm":
        try:
            requested = local(prompt, Task, agent.timeout_s)
        except (subprocess.SubprocessError, OSError, ValueError, RuntimeError) as exc:
            error = type(exc).__name__
    else:
        requested = rule(obs)
    task = requested or rule(obs)
    return dict(
        prompt_version=2,
        request_hash=digest(prompt),
        observation=obs,
        model=MODEL if agent.kind == "local-llm" else "rule_v1",
        requested=requested.model_dump() if requested else None,
        accepted=task.model_dump(),
        fallback=error,
        wall_s=time.monotonic() - start,
    )


def execute(action, obs, t):
    checked = action != "maintain"
    return dict(
        t_ns=t,
        action=action,
        checked=checked,
        discrepancy=checked and rule(obs).action == "cross_check",
    )


class Monitor:
    def __init__(self, c, path, stack):
        self.agent = c.agent
        self.end = c.simulation.duration_s * 10**9
        self.inbox = Inbox()
        self.previous = "none"
        self.pending = None
        self.log = stack.enter_context((path / LOG).open("w", encoding="utf8"))

    def tick(self, w, panel):
        t = panel["t_ns"]
        if self.pending:
            action = self.pending["accepted"]["action"]
            task = execute(action, self.inbox.snapshot(panel, self.previous), t)
            w.add(TASKS, task)
            self.log.write(canonical(self.pending | {"executed": task}) + "\n")
            self.pending = None
            self.previous = action
        if t % 10**9 == 0 and t < self.end:
            self.pending = decide(
                self.inbox.snapshot(panel, self.previous), self.agent
            ) | {"t_ns": t}


def verify_log(path, c, tasks):
    lines = (path / LOG).read_text(encoding="utf8").splitlines()
    for i, (line, task) in enumerate(zip(lines, tasks, strict=True), 1):
        record = json.loads(line)
        proposal = Task.model_validate(record["accepted"])
        if (
            task != record["executed"]
            or record["t_ns"] != i * 10**9
            or task["t_ns"] != i * 10**9 + 10**7
            or task["action"] != proposal.action
        ):
            raise ValueError("invalid action log")
    if len(lines) != c.simulation.duration_s - 1:
        raise ValueError("missing decision")
