# AeroTwin
## Open-source, agentic cockpit sensing and rare-event simulation laboratory
**Codex implementation specification, revision 2 — 18 December 2026**

**Status:** Engineering design and implementation plan, not an implemented or validated simulator.

**Scope correction:** The pilot is a software agent, not an embodied human. No wearable sensors, bioimpedance, impedance sensors, ECG, human physiology, human motion capture, or pilot-body simulation. All experimental sensors are physically conceptualized as mounted inside the cockpit. No data about a human pilot should be fabricated. FlightGear may display a decorative pilot avatar, but it is not a validated human model and will not be used as a sensor target.

**Research goal:** Autonomous generation of reproducible, synchronized camera and numerical cockpit-sensor datasets during nominal flights and rare simulated safety events. Events are informed by public aviation safety data, parameterized statistical models, and constrained local AI agents. Collect high-quality labels for anomaly detection, novelty detection, early warning, sensor placement and multimodal fusion research.

---

## 0. Codex operating instructions

This is the authoritative implementation contract. Read it entirely before coding. Work from an empty repository or inspect an existing one before editing. Build in verified increments, not one giant untested application.

1. Create the repository `aerotwin/`; copy this document into `docs/blueprint.md`. Create `AGENTS.md` summarizing the invariants in this section and `docs/implementation-status.md` with the milestone checklists in Section 16.
2. Inspect platform, Python, RAM, storage, graphics support, package access, and existing files. Record actual capabilities and blockers. Do not invent versions, paths or successful test outputs.
3. Verify upstream documentation and license files for exact runtime versions, aircraft packages, assets and model weights. Pin versions, asset hashes, model revisions and Git commits only after testing.
4. Implement contracts and a tiny runnable end-to-end pipeline first. Each milestone must have runnable acceptance tests, logs and example outputs. Don't leave a silent stub or report skipped tests as passed. Clearly mark fixture data as fixture data.
5. Use open-source software only, no cloud-only service, paid API, proprietary aircraft, copyrighted proprietary cockpit assets, or closed model. Run offline after approved assets and dependencies are downloaded. Never bypass the environment's permissions.
6. Do not introduce connections to real aircraft, physical actuators, real-time air traffic systems or operational flight control. Use loopback/isolated simulator interfaces only. This is an experimental simulation platform, not certified flight or safety software.
7. Use public safety data as broad evidence, not a command script for recreating specific accidents. Generate fictional, generic simulator scenarios. Do not optimize for causing harmful outcomes; focus on detection, mitigation, model robustness and benign simulation failure conditions.
8. The scenario configurator can know the fault being simulated. The pilot and anomaly-detection agents must not receive hidden event labels, simulator fault-control channels, event seeds, filenames encoding failure type, or future observations.
9. The local LLM produces structured proposals and high-level simulated tasks, not direct low-level flight commands, arbitrary Python, shell commands or property paths. Deterministic validation and controller code owns numerical execution.
10. Every generated stream has a model ID, physical assumptions, provenance, units, validity flag and clock reference. Synthetic values are not real measurements. Uncalibrated fault distributions are not real failure rates. Don't claim clinical, human, aircraft-type-specific or high-frequency physical realism without evidence.
11. Keep the repository runnable. Update status and tests at each milestone; commit when configured and appropriate. If blocked, document exact errors and continue only on independent tasks rather than switching to proprietary software.
12. Deliver reproducible installation, code, license and provenance manifests, configs, example data, test evidence, evaluation scripts, and limitations report. No fabricated results.

**Definition of done:** A user can install locally, select a simulation/scenario, run automated virtual flights without human intervention, observe a real simulator cockpit camera, configure cockpit-mounted sensors with position/orientation/noise/sample rates, record synchronized streams and private labels, evaluate a blind local agent, replay runs, and generate a seeded batch with verified data integrity. Real rendering failures must never produce invented images. No human model or human sensor data is part of this project.

## 1. Design objectives and research questions

P0: headless numerical aircraft simulation, normal closed-loop flight segments, documented disturbances and sensor anomalies, cockpit rigid-body IMU, barometer, telemetry, experiment configuration, private labels, deterministic recording and regression tests.

P1: FlightGear synchronized cockpit imagery; mount locations, calibration, multiple camera viewpoints when technically verified; model-based cockpit light, vibration and acoustic signals with explicit fidelity; public event data ingestion; data-backed and synthetic scenario generation; local LLM pilot, coverage agent, rule baseline, dataset replay, batch runner and research dashboard.

P2: more detailed aircraft-specific electrical/environmental systems and cockpit model, optional ray-based depth/proximity, simulator-rendered smoke/lighting for generic visual safety events if supported and explicitly documented, high-fidelity structural/acoustic model calibration from real measurements, multi-aircraft testing. Optional rather than a prerequisite to deliver P0/P1.

**Basic research questions**
- Can a cockpit-mounted IMU or microphone detect anomalies that are not apparent in conventional instrument readings?
- Does adding cockpit RGB imagery improve detection over numerical signals alone?
- What is the performance under sensor drift, dropped frames, latency and changed mounting pose?
- Does a local agent improve simulated anomaly interpretation over a deterministic baseline, without hidden information?
- Do public-category-informed scenarios improve coverage of rare event families?
- How robust are models under unseen scenario seeds, severities, aircraft models or sensor profiles?
- Can one distinguish simulated aircraft faults from a faulty experimental sensor?
- Can one quantify which conclusions change when sensor physics or scenario distribution assumptions change?

Non-goals: certified safety recommendations, real accident reconstruction, human simulation, physical hardware integration, live traffic, flight training certification, absolute real-world event probabilities, detailed electromagnetic/thermal/structural realism by default, or prediction of human responses.

### Model fidelity classification

Attach one fidelity label to each source/model:
- F0: mock/test fixture; excluded from research dataset.
- F1: phenomenological or illustrative synthetic model with documented assumptions.
- F2: physics-based model checked against analytical cases or upstream benchmarks.
- F3: calibrated against relevant licensed measurements, with uncertainty and independent validation.

An F2 aircraft dynamics engine does not make its aircraft model or a synthetic microphone F3. Label validity and limitations separately for each signal, not just for the entire run.

## 2. Open-source stack and decision register

Use Linux as reference (Debian stable or Ubuntu LTS); select a Python 3.11/3.12 candidate after testing wheels. Do not assume all optional engines work on all platforms.

| Layer | Technology | Purpose / decision |
|---|---|---|
| Aircraft dynamics | JSBSim (LGPL-2.1) | Headless Python flight dynamics and deterministic stepping for high-volume experiments. |
| Flight/cockpit simulator | FlightGear (GPL) | Primary visual cockpit, weather scene and aircraft instruments; optional aircraft-specific systems mode. |
| Custom original cockpit rendering, optional | Blender (GPL application) | Batch rendering/calibration of custom geometry if FlightGear integration is insufficient. Asset terms separate. |
| Optional geometric ray sensor | Trimesh / Open3D (check exact license) | Compute geometric distances on explicitly shared open meshes. |
| Local AI | Ai2 Olmo 3 7B Instruct candidate | Local openly developed language model; audit exact model card, data and training artifact availability. |
| Local inference | llama.cpp (MIT) where exact architecture supported; else Transformers (Apache-2.0) + PyTorch (BSD-style) | Local CPU or optional GPU, no paid service. |
| Agent control | Python state machines + Pydantic | Structured tools, proposals, decision validation. |
| Scientific computation | NumPy, SciPy, SymPy optional | Numerical sensor and stochastic models. |
| Data | Apache Arrow/Parquet, DuckDB, JSONL | Typed numerical streams, queries, labels, manifest. |
| Images | Pillow, OpenCV, PNG, FFmpeg (audit build) | Capture, image diagnostics, optional open-codec WebM. |
| Optional data messaging | ROS 2, MCAP | Only once in-process recording works. |
| Research | scikit-learn, PyTorch, Matplotlib | Feature extraction, baseline ML, evaluation charts. |
| Dashboard | Streamlit + Plotly | Local experiment configuration, sensor monitoring and replay. |
| Tooling | Git, venv, pytest, Ruff, mypy optional, PyYAML safe parser | Reproducible build and tests. |
| Optional native dependencies | Mesa/EGL/OSMesa, Podman | Open graphics path and container support; no proprietary driver required in the baseline. |

**Open source is not the same as free or open weights.** Verify code, model weights, training artifacts, aircraft, fonts, textures, scenery, data and dependencies separately. Default to original code under GPL-3.0-or-later following license review, upstream license terms preserved. Keep FlightGear and other engines as separate processes where practical and comply with obligations if redistributing/modifying upstream code. No Unreal Engine, Unity, MSFS, X-Plane, restricted flight simulators, proprietary SDKs or closed LLM endpoints. Do not treat public accessibility as automatic permission to redistribute datasets. Keep unverified assets out of releases.

Maintain `THIRD_PARTY_NOTICES.md`, `licenses/`, `assets/manifest.json`, `models/manifest.json`, `data/source_manifest.json`. Each entry: origin URL, contributor/publisher, revision, checksum, license/terms URL, exact local path, scope of use, attribution, redistribution status and date checked. Public safety data should be sourced through permitted exports/downloads rather than scraping restricted access.

Offline first: no live real-world traffic/weather services, automatic unpinned scenery downloading or background network calls during experiments. Record optional GPU dependencies separately; provide CPU numerical operation and test software rendering where possible.

## 3. Architecture: one physics authority per run

FlightGear and JSBSim are not competing mandatory simulators. JSBSim is an aircraft dynamics library; FlightGear is a complete flight simulator that can use JSBSim internally. AeroTwin supports two modes, but implement Mode A first.

- **Mode A — batch-first:** standalone JSBSim owns aircraft state. FlightGear is an optional visualization client driven by an external FDM/native feed or verified property interface. No independent FlightGear dynamic integration. Cockpit instruments require explicitly mapped input properties; if a rendered instrument cannot be made to reflect authoritative state, mark it unavailable and do not label the image as a faithful instrument observation.
- **Mode B — visual/system-first:** FlightGear owns the entire flight and the chosen aircraft's implemented systems; Python sends approved simulator commands and reads telemetry through documented generic protocol/property interfaces. JSBSim may be the internal FDM; do not separately step another JSBSim in parallel. Valid only after clock, resets, property mappings and failure response are verified. Useful if a selected FlightGear aircraft already exposes the desired systems and visual failures.
- **Fixture mode:** deterministic test adapter for CI only, never identified as real flight data.

Both modes implement a common typed `AircraftBackend` contract. Choose one backend per run. Mode A scales numerics, Mode B can provide deeper aircraft-specific cockpit data. Do not promise FlightGear or JSBSim has every failure model; inspect actual aircraft XML/system definitions before enabling a scenario.

```mermaid
flowchart TB
  R[Public safety reports + permitted metadata] --> C[Event category catalog]
  C --> G[Scenario proposal agent]
  T[Seeded statistical generator] --> V[Scenario validator]
  G --> V
  V --> Q[Private scenario scheduler]
  Q --> A[Selected aircraft backend]
  D[Deterministic simulated autopilot] --> A
  A --> F[Aircraft truth: pose, forces, systems]
  F --> B[Virtual cockpit sensor layer]
  F --> K[FlightGear cockpit visualization]
  K --> J[Camera capture]
  B --> O[Observation builder]
  J --> O
  O --> L[Blind local pilot / anomaly agent]
  L --> P[Bounded task validator]
  P --> D
  F --> W[Dataset writer]
  B --> W
  J --> W
  L --> W
  Q --> W
  W --> X[Private truth + observations + replay + benchmark]
```

### Responsibilities and trust boundaries

| Component | Owns | Cannot do |
|---|---|---|
| Scenario catalog | Abstract event families, evidence metadata | Set runtime simulator state itself. |
| Scenario compiler | Validated approved models/configs | Invent arbitrary simulator properties. |
| Master clock | Tick order, deadlines, run lifecycle | Use wall time as physics truth. |
| Aircraft backend | Authoritative motion/system state | Access future scenario proposals. |
| Sensor plugins | Forward model, placement, imperfections | Receive labels unless an actual physical input is represented. |
| Pilot agent | High-level simulated tasks from delivered observations | Read private events or execute code. |
| Analysis agent | Interpret past/current observations | See labels during blind evaluation. |
| Recorder/evaluator | Truth plus observations and outcomes | Feed labels into agent observations. |
| Dashboard | Experiment setup, replay, inspection | Direct runtime mutation outside approved config/controls. |

## 4. Repository and environment

```text
aerotwin/
  AGENTS.md README.md LICENSE THIRD_PARTY_NOTICES.md
  pyproject.toml requirements.lock
  docs/blueprint.md
  docs/implementation-status.md
  docs/architecture.md
  docs/frames-and-units.md
  docs/sensor-models.md
  docs/scenario-models.md
  docs/model-cards.md
  docs/validation.md
  docs/dataset-card.md
  configs/{smoke.yaml,normal.yaml,abnormal.yaml,batch.yaml,sensors.yaml}
  assets/{manifest.json,aircraft/,flightgear/,cockpit/}
  models/{manifest.json,README.md}
  data/{source_manifest.json,raw/,normalized/,catalog/}
  src/aerotwin/
    cli.py config.py types.py clock.py seeds.py orchestrator.py
    aircraft/{base.py,jsbsim_backend.py,flightgear_backend.py,properties.py,controller.py}
    cockpit/{frames.py,mounts.py,geometry.py,renderer.py,fg_bridge.py}
    sensors/{base.py,registry.py,imu.py,barometer.py,magnetometer.py,
             vibration.py,acoustic.py,light.py,thermal.py,depth.py,camera.py,noise.py}
    sources/{manifest.py,ntsb.py,asrs.py,normalize.py,catalog.py}
    scenarios/{schema.py,generator.py,compiler.py,scheduler.py,registry.py}
    agents/{schema.py,base.py,baseline.py,local_llm.py,scenario_agent.py,
            pilot_agent.py,analysis_agent.py,observations.py}
    recording/{schema.py,writer.py,reader.py,replay.py,verify.py}
    research/{quality.py,features.py,splits.py,baselines.py,metrics.py}
    dashboard/{app.py,plots.py}
  scripts/{bootstrap.sh,doctor.sh,fetch_assets.py,fetch_models.py,run_demo.sh}
  tests/{unit/,integration/,regression/,acceptance/,fixtures/}
  licenses/ outputs/ # generated, large files gitignored
```

Target CLI contract; Codex must implement these commands, not pretend they already exist:

```bash
git init
python3 -m venv .venv
source .venv/bin/activate
# Create tested packaging metadata and lock before executing:
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
aerotwin doctor
aerotwin validate-config configs/smoke.yaml
pytest -q
aerotwin run --config configs/smoke.yaml --out outputs/smoke
aerotwin verify-run outputs/smoke
```

Dependency order: core config/synthetic fixtures → JSBSim → Arrow/Parquet → FlightGear → image capture → source adapters → local model → dashboard. Use extras/groups for heavy dependencies. `doctor` checks Python/dependencies, backends, input files, hashes, model endpoint, disk, render context and process permissions. Report missing capabilities without crashing numerical-only runs. Pin the version actually tested; never hardcode unsupported guessed dependencies. Use distro system dependencies where allowed; avoid remote shell-install scripts. Fetch scripts support dry-run and checksum verification.

Hardware planning estimates: start with 16 GB RAM, ample CPU and 30–100 GB storage, but profile actual performance; camera datasets may need hundreds of GB. A 7B LLM can be memory-intensive, especially unquantized. Baseline rule agent must run on CPU without model weights. Optional graphics and inference acceleration must be replaceable. CI uses short local simulations, no large downloads. Real rendering tests may be explicitly skipped when graphics are absent, with a separate pending acceptance gate.

## 5. Time, units, interfaces and reproducibility

### 5.1 Clock

Base rate proposed 200 Hz (5 ms tick), JSBSim 100 Hz, numeric sensors divisors of base rate, cameras 10–20 fps, agent 0.5–1 Hz or event-triggered. These are design starting values, not aircraft standards. For independent rates use rational accumulators; do not claim 1 kHz sensor physics from a 100 Hz aircraft state. High-frequency proxy models use independent substeps and explicit model provenance. Record observed rate, delays, gaps and dropped frames.

Use integer `tick` and `t_ns` relative to run start. UTC wall-clock is metadata. Per tick:
1. Apply scheduled generic simulation event changes via approved adapter.
2. Advance authoritative aircraft controller/physics using last accepted action.
3. Capture aircraft truth at actual sample time; convert units and frames.
4. Update environment/submodels and due sensor samples.
5. Capture or enqueue real rendered images with requested and actual timestamps.
6. Release sensor samples that passed configured latency. Observe only latest delivered samples with age/quality.
7. At decision boundary, obtain bounded agent proposal, validate it, schedule next-step task; log requested/accepted/executed action separately.
8. Record events, observations and outcomes; evaluate termination, flush, advance.

With synchronous LLM inference, pause deterministic headless simulation during model execution; record wall time separately and optionally simulate an explicitly configured task delay. External FlightGear may use a different clock: measure synchronization, align on observed simulator time, and fail visibly if the selected experiment needs exact stepping not supported by the integration. Do not invent frame synchronization. A native real-time run may be less reproducible than batch numerical mode.

### 5.2 Frames and SI units

Canonical aircraft/cockpit frame x forward, y right, z down (FRD), right-handed. Define cockpit origin by documented landmark and aircraft origin separately. Store rigid transform between them and each mount. Define local navigation frame (e.g. NED), quaternion order w,x,y,z and direction of transformations. Convert JSBSim/FlightGear native units explicitly and retain source aliases. Use meters, m/s, m/s², rad/s, Pa, K, tesla, etc.; angles radians internally. Lat/lon degrees only if geographic data used. Use explicit `frame_id`, sensor-frame axis definitions and mount calibration.

For rigid sensor offset r, acceleration:
`a_sensor = a_origin + alpha × r + omega × (omega × r)`.
Specific force:
`f_sensor = R_world_to_sensor (a_sensor - g)`.
Gyro:
`omega_sensor = R_body_to_sensor omega_body`.
Test stationary gravity convention, known-axis rotation, offset centripetal acceleration, unit conversions and quaternion sign continuity. Never double-count gravity. Aircraft truth acceleration may use distinct frame/sign conventions; inspect exact property source before use.

### 5.3 Typed interfaces (illustrative contracts to implement)

```python
class AircraftBackend(Protocol):
    def reset(self, config, seed: int) -> AircraftTruth: ...
    def apply_simulated_event(self, event: CompiledEvent) -> None: ...
    def set_control(self, action: ValidatedControl) -> None: ...
    def step(self, dt_s: float) -> AircraftTruth: ...
    def capabilities(self) -> BackendCapabilities: ...
    def close(self) -> None: ...


class SensorPlugin(Protocol):
    def reset(self, config, mount, rng) -> None: ...
    def sample(self, snapshot: PhysicalInputs, t_ns: int) -> SensorPacket: ...
    def schema(self) -> SensorSchema: ...


class PilotPolicy(Protocol):
    def decide(self, observation: PilotObservation) -> PilotTask: ...
```

Core dataclasses/Pydantic schemas:
- AircraftTruth: run_id, tick, t_ns, pose, body velocity/acceleration, angular rate, engine/system fields (only verified capabilities), instrument state, units validity.
- PhysicalInputs: sensor-specific subset of truth + environment + geometric model. No private labels.
- SensorPacket: run_id, sensor_id, seq, sample_t_ns, available_t_ns, frame_id, typed values, model_id, schema_id, quality flags.
- CameraFrameRecord: camera_id, frame_seq, expected_t_ns, capture_t_ns, timestamp uncertainty, file/hash, resolution, intrinsics/extrinsics, validity.
- PilotObservation: delivered readings, their ages, allowed context, camera-derived features, task history, current simulated objective.
- PilotTask: enum, optional target from allowed IDs, bounded duration, uncertainty flag, short explanation.
- EventRecord: truth-only event family, source/proposal ID, scheduled and applied time, actual parameter change, configured model fidelity, end time, status.
- RunResult: completed/terminated/error, simulated outcome, data-quality stats, configuration and manifests.

Do not pass `AircraftTruth` or `EventRecord` into LLM. Keep typed data columns for numerical values rather than dumping all samples to text.

### 5.4 Seeds and replay

Spawn independent NumPy SeedSequence random streams for scenario, aircraft disturbances, each sensor, controller and agent when supported. Derive from stable run index and IDs, not Python salted hash. Save seed tree, resolved config hash, version lock hash, code commit, assets, model revision and backend settings. Same seeded deterministic backend should repeat within specified tolerance. Do not promise identical outputs across CPU/GPU or nondeterministic LLM backends. Log accepted tasks and replay them without invoking LLM. Preserve exact source data hashes and scenario catalog version.

## 6. Aircraft and cockpit visualization implementation

### 6.1 JSBSim first

Read installed JSBSim Python docs/actual examples. Write a small probe with FGFDMExec, model loading, fixed timestep, initial conditions, run initialization and stepping; check property catalog and supported controls/output. Choose an open well-documented single light-aircraft model initially (e.g. a suitable bundled C172-like model if availability/license confirmed); not a commercial airliner clone. Store model ID, origin, license and parameters. Establish a reproducible steady baseline segment before full flight. Do not assume that setting a property automatically produces flight behaviour; test observable consequences. Use a deterministic controller/trim procedure supported by the model, verify normal flight stays in a configured safe numerical envelope. Expand climb, cruise, descent and landing phases only if implemented and validated; if a controller cannot complete them, label segment-only runs and leave full-flight acceptance pending.

Adapter registers normalized telemetry mapped to upstream properties with units, required/optional flags and access mode. Probe all required fields at reset and reject missing ones. Use verified initial conditions, reset engine and control state per run, monitor finite values and stop on numerical divergence. Tests: successful baseline step, clock advance, reinitialization, data schema, units conversion, controlled response; no fabricated position or instrument values.

### 6.2 FlightGear

Install approved open FlightGear build and data. Read matching README.IO and property-tree documentation. Explore the selected aircraft property tree locally; generic properties differ per aircraft. Use a versioned aircraft-specific XML protocol file with fields and explicit types, direction, units, packet sequence. For visualization-only, use documented external-FDM/FGNetFDM or supported generic feed; verify aircraft pose aligns across modes via a test trajectory, that no independent physics drifts and that required instrument display values respond. For FlightGear-authoritative mode, negotiate real sim time and expose only local simulator ports. No remote cockpit interfaces. Use UDP only with sequence/gap detection; commands requiring reliability need acknowledgements/readback where supported. Bound timeouts, close all processes cleanly. Store actual command line, version, aircraft package and property map.

Start with original or properly licensed existing cockpit asset; no proprietary aircraft textures. Include a forward-looking cockpit camera and fixed panel-facing camera. Configure view transforms through version-specific documented camera/view interfaces. If simultaneous cameras are not feasible, use distinct runs or sequential viewpoints with honest per-frame timestamps; do not label sequential frames as simultaneous. Only use multiple render workers after verifying state synchronization and resource budget.

Capture actual rendered pixels via supported framebuffer or controlled local window capture; record actual capture time and corresponding simulator state, resolution, frame sequence, view name and validity. Avoid screenshots of unrelated windows/menu overlays. Lock FOV, exposure/weather where supported, cockpit camera pose, instrument calibration; vary these under explicitly seeded experiments. Camera metadata should include intrinsics (fx, fy, cx, cy) calculated from verified projection settings, distortion model, mount extrinsic, clip parameters when available, and uncertainty when unavailable. No synthetic frame replacements. A renderer failure causes a missing frame record and may fail the run depending on config. A camera-only screen recording does not provide ground-truth depth/segmentation; add such modalities separately only when rendered by a validated geometry backend.

### 6.3 Optional shared cockpit mesh

Model a generic original cockpit in Blender or use specifically licensed open geometry. Define origin, mount landmarks and collision-free positions. Export mesh and transform metadata. A geometry raycast can calculate distances to the model but is not automatically aligned to FlightGear visuals; compare landmarks and ray projections before joint label use. Keep separate camera-source IDs. Prioritize actual FlightGear imagery over building a second 3D engine for P1.

## 7. Custom cockpit-mounted sensor framework

Core design: each custom sensor is software-defined and has a mount transform, field of view or axes, sampling schedule, forward model, electrical/signal imperfections, calibration and declared fidelity. A sensor may be numerical only initially; display its mount marker in the cockpit visualization or placement dashboard. These are virtual devices, not real hardware or human wearables. Impedance and all wearable sensors are explicitly excluded.

### 7.1 Sensor inventory and implementation priority

| Sensor | Suggested placement | Model inputs and outputs | Priority / fidelity target |
|---|---|---|---|
| 6-axis IMU | Rigid center console, instrument panel, overhead panel | Aircraft linear/angular kinematics → tri-axis specific force and angular rate | P0 / F2 rigid-body |
| Barometer | Panel enclosure or sidewall | Cabin pressure model → Pa, derived relative pressure | P0 / F1 or F2 (depending on cabin model) |
| RGB panel camera | Rear cockpit wall or fixed mount | Real rendered cockpit frames, instrument visual state | P1 / renderer-derived |
| Forward camera | Glare shield | Window/runway/sky view and visibility | P1 / renderer-derived |
| Overhead camera | Upper panel | Actual rendered switches/indicators; no person tracking | P1 / renderer-derived |
| Light sensor / photodiode | Near panel and window | Render luminance or validated lighting model → relative light; lux only if calibrated | P1 / F1 |
| Piezoelectric vibration sensor | Panel/console structural attachment | Physics or modal vibration proxy → acceleration/voltage spectra | P1 / F1 initially |
| Acoustic microphone | Fixed cockpit mount | Synthetic engine/hum/audio sources + cabin transfer model or simulator audio → PCM | P1 / F1 |
| Magnetometer | Panel mount | Earth field model plus explicitly simulated local interference → 3-axis magnetic field | P2 / F1–F2 |
| Temperature sensor / thermal array | Panel enclosure | Cockpit heat/airflow proxy → temperature or spatial grid | P2 / F1 |
| Optical time-of-flight/depth | Panel-facing mount | Actual shared cockpit geometry → ray distances and confidence | P2 / geometric F2 if validated |
| CO₂/VOC/particulate proxy | Vent/sidewall | Explicit cabin airflow/concentration model → estimated concentrations | P2 / F1; not human-derived |
| Differential pressure / airflow | Vent | Explicit cabin ventilation model → pressure/flow | P2 / F1 |

No unsupported signal should be created purely by converting a failure label into a sinusoid or flag. If the backend does not provide a causal input or a declared proxy submodel, mark sensor unavailable. Some cockpit hazards cannot be represented faithfully; treat them as future modeling work, not fabricated evidence. Sensors at different locations on a rigid aircraft can differ mechanically through lever arm and orientation, but local structural vibration differences require a separate validated structural model.

### 7.2 Placement manifest

Use human-editable YAML with stable location IDs. Coordinates below are illustrative, not measured cockpit dimensions; adjust to selected open asset via explicit calibration. The cockpit origin and dimensions must be defined before assigning positions.

```yaml
schema_version: 1
cockpit_frame: cockpit_frd
mounts:
  - id: panel_center
    xyz_m: [0.0, 0.0, 0.0]
    quat_wxyz: [1, 0, 0, 0]
    geometry_ref: "panel_center_landmark"
  - id: overhead
    xyz_m: [-0.2, 0.0, -0.6]
    quat_wxyz: [1, 0, 0, 0]
    geometry_ref: "overhead_landmark"
  - id: forward_view
    xyz_m: [0.2, 0.0, -0.2]
    quat_wxyz: [1, 0, 0, 0]
    geometry_ref: "glare_shield"
sensors:
  - id: imu_panel
    plugin: imu6
    mount: panel_center
    sample_hz: 100
    params:
      accel_noise_std_mps2: 0.025
      gyro_noise_std_radps: 0.002
      latency_ms: 10
      dropout_p: 0.0
      calibration_id: demo_uncalibrated_v1
  - id: imu_overhead
    plugin: imu6
    mount: overhead
    sample_hz: 100
    params:
      accel_noise_std_mps2: 0.04
      gyro_noise_std_radps: 0.003
      latency_ms: 10
  - id: cabin_baro
    plugin: barometer
    mount: panel_center
    sample_hz: 10
    params: {model: unpressurized_cabin_proxy}
  - id: camera_forward
    plugin: rgb_camera
    mount: forward_view
    sample_hz: 10
    params: {width: 640, height: 480, view_id: pilot_forward}
```

These noise values are synthetic starting parameters, not specifications of a commercial sensor. Validate positive rates, normalized quaternion, finite positions, unique IDs, referenced mount exists, requested camera geometry compatible with renderer, feasible sampling and backend capability. Document mount uncertainty. Make mounting orientation, offset and environmental sensitivity configurable for placement studies.

### 7.3 Common device signal chain

`physical state → mount transform → ideal signal → transducer/transfer function → calibration/gain/cross-axis → bias/drift/noise → quantization/saturation → latency/dropout → recorded observation`.

For scalar/vector ideal input x:
`y = Q(clip(M x + b0 + b(t) + n(t), lo, hi))`.
M is calibration/cross-axis matrix; b(t) can be a seeded random walk; `b[k+1] = b[k] + sigma_rw * sqrt(dt) * N(0,1)`. Quantization Q uses declared step; latency is a timestamped FIFO; dropout is explicit record with missing flag. Use per-sensor RNG, independent streams by default; correlated noise only with documented covariance. Distinguish always-present sensor imperfection from intentionally injected sensor anomaly. Record both ideal/private signal and delivered measurement if research requires them, separate from agent observations. Anti-alias filter before downsampling; do not interpolate fake high-frequency information from slow samples. Unit tests: zero noise identity, bias, reproducibility, saturation, quantization, delayed delivery, missing sample and filter response.

### 7.4 IMU implementation

Implement the equations in Section 5 for each mount from verified aircraft kinematic state. Use appropriate frame conversion. If angular acceleration unavailable, estimate causally from timestamped angular rate and document filtering/error. Avoid repeated current state for multiple nominal samples in past time. Apply noise model separately to accel and gyro; output accel_x/y/z_mps2 and gyro_x/y/z_radps with quality, seq and timestamps. Also store ideal signal in private table when enabled. Validate three stationary orientations, controlled acceleration/rotation, two different mount lever arms, drift injection, and mounting misalignment. Model an ordinary aircraft rigid-body signal; do not infer high-frequency panel vibrations from IMU alone unless separate modal response included.

### 7.5 Barometer and environmental sensors

For an unpressurized demonstration cabin, define ambient pressure from verified aircraft atmosphere and a first-order cabin lag:
`dp_c/dt = (p_ambient - p_c) / tau`.
Choose a positive declared time constant as an F1 assumption; solve stably or use exact discrete step. For pressurized aircraft, model cabin controller only when explicitly supported/tested; do not equate cabin with outside static pressure. Apply sensor lag, noise, offsets, dropouts. Bench test constant ambient and step response. Thermal proxy can use `C dT/dt = k(T_env - T) + Q` with declared thermal capacity, heat source and transfer coefficient; no real temperature claim without calibration. Airflow and gas concentration models require defined independent source and ventilation variables; skip if unavailable. No physiological or human-emitted data. Light sensor may calculate relative linear luminance from measured rendered pixel ROI, with exposure documented; cannot infer calibrated lux from arbitrary rendered RGB.

### 7.6 Vibration and microphone

Aircraft FDM is a low-frequency rigid-body model, not a structural finite element or full acoustic solver. Start with a transparent modal vibration proxy driven by observable, physically meaningful states (e.g. available propulsion speed, airframe acceleration and disturbance magnitude), with mount-dependent parameters. One damped mode:
`x'' + 2*zeta*omega_n*x' + omega_n^2*x = k*u(t)`.
Sum modes with documented resonances; integrate at sufficiently small dt; output acceleration or voltage through declared transfer sensitivity. Separate low-frequency rigid-body motion from modelled local vibration. No high-frequency physical validation unless calibrated. An acoustic plugin uses oscillator/noise source envelopes driven by simulated physical inputs, filtered by an explicit cabin transfer function, with amplitude and units labeled as normalized synthetic PCM unless calibrated SPL. Record WAV/FLAC or approved lossless format, rate and sample-start time. Optionally capture actual FlightGear application audio in a dedicated local channel; label sound as renderer audio rather than measured sound. Never capture unrelated microphone/host audio. Test silence, deterministic waveform, spectral peak at chosen synthetic test frequency, anti-aliasing, audio buffer clock, clipping and dropout. High audio sample rate changes time resolution, not fidelity.

### 7.7 Advanced sensors

- Magnetometer: use a documented open geomagnetic model or a constant test field with frame rotation. Local electromagnetic effects are separate modeled inputs; no implication that FlightGear simulates them natively.
- Depth/proximity: only if real geometry/renderer depth available. Store measured along-ray distance, camera intrinsics, coordinate frame, invalid range mask. A known plane and cube fixture must yield expected distances. Do not estimate depth from RGB and call it ground truth.
- Thermal/air-quality proxy: use explicit heat and concentration dynamics, independently variable nuisance parameters and defined uncertainty. Do not label colorized RGB as thermal measurements. Optional F3 path requires experimental calibration.
- Extend sensors by registry: create new plugin, config schema, forward model, fidelity statement, tests and data dictionary entry. No changes to orchestrator needed.

### 7.8 Camera data contract

RGB image recording uses exact captured pixels; PNG by default or selected lossless codec. Distinguish pilot-view, panel-view and overhead-view camera. Record file/hash, camera_id, run_id, frame_seq, capture time, requested time, dimensions, projection, mount, render backend/settings and uncertainty. Label visibility conditions as simulator config, not inferred human perception. OCR instrument reading is optional derived data, separate from true simulated instrument state. Evaluate OCR error on licensed/generic rendered gauges. No human pose, face or gaze datasets. For panel camera validate known gauge movement visually against reported instrument properties; if the mapping is unsupported, disable that gauge label.

## 8. Rare-event knowledge and public data ingestion

### 8.1 Three sources, different scientific meanings

1. **Public-data-informed:** Use broad event taxonomy and documented factors from public aviation safety records and aggregate safety publications. Examples: NTSB downloadable US civil aviation accident data and selected incidents; NASA ASRS de-identified voluntary incident reports. They provide context and categories, not necessarily cockpit sensor traces, validated parameters or complete exposure denominators.
2. **Statistical:** A seeded generator samples from configured experimental distributions over supported generic event categories, initial conditions, severity, sensor degradation and environment. These are design distributions unless actually estimated from compatible data.
3. **Agent-generated:** A local LLM proposes novel combinations using the curated taxonomy, supported simulation capability registry and coverage gaps. It proposes, never executes, and never supplies authoritative real rates or missing physics.

Public-data categories can guide research without reproducing specific accident sequences. Do not replay real-world accident timelines or provide incident-specific operational instructions. Use fictional identifiers and generic simulated outcomes. Make each scenario's parent categories, data snapshot, mapping confidence, assumptions and provenance visible.

### 8.2 Source registry and downloads

Use these official sources where permitted; verify current availability and terms on execution:

- NTSB Accident Data: https://www.ntsb.gov/safety/data/pages/Data_Stats.aspx — downloadable census, definitions and coding manuals.
- NTSB CAROL: https://my.ntsb.gov/home — public investigation search and exports where available.
- NASA ASRS Database: https://asrs.arc.nasa.gov/search/database.html — de-identified reports and coded fields; may be unavailable periodically.
- NASA ASRS limitations: https://asrs.arc.nasa.gov/search/dbol/aboutdata.html — voluntary self-reporting and verification limitations.
- FAA public data/statistics: https://www.faa.gov/data_research — find definitions/denominators only where appropriate; verify population compatibility before using rates.
- Optional public flight-performance datasets for calibration, only after separate license and methodology review; nothing is automatically required.

Implement `aerotwin data import --source ntsb --input path` and `--source asrs` for user-provided approved CSV/JSON exports, with source manifest and checksum. A downloader is optional where the publisher explicitly permits automated downloads. Preserve raw files read-only and gitignored. If upstream format changes or uses Access DB, support documented open conversion tools (e.g. mdbtools where compatible) or use permitted CSV exports; don't require proprietary database software. Fail with a clear schema mapping error. Do not bypass maintenance/access controls. Include a tiny original fictional fixture for CI, not copied public record contents without terms review.

Normalization schema:
```text
source_id, source_record_key, source_snapshot_sha256, broad_event_category,
reported_flight_phase_category, reported_aircraft_class, environment_category,
broad_contributing_factor_tags, report_status, mapping_confidence,
evidence_reference, missingness_flags, terms_reference
```
Normalize only needed fields. No identities, private information, tail numbers, detailed event chronology, exact incident locations or narrative copies in training outputs. Maintain a versioned mapping dictionary and human review queue. Treat unknown category distinctly from normal. Dedupe report keys; multiple records may describe one incident. Report ingestion coverage and missingness, not inferred incident prevalence.

### 8.3 Capability-aware event catalog

Represent each supported event with a generic model family, eligible backend/aircraft, required physical inputs, broad origin categories, allowed parameter range for experimental tests, observables, validation test and fidelity. Use physically appropriate broad categories such as atmospheric disturbance, instrument reading anomaly, propulsion-performance variation, display unavailability, communication/measurement interruption, cabin-environment anomaly if a model exists, and experimental sensor degradation. A public report may mention a system that the aircraft cannot simulate; catalog it as unsupported and do not silently turn it into an unrelated fault. No synthetic dataset from unsupported methods.

Suggested normalized catalog fields:
```yaml
catalog_version: 1
family: instrument_measurement_anomaly
origin_category: public_taxonomy_informed
source_snapshot_ids: []
backend_capability: instrument_observation_modifier
parameter_schema_id: bounded_observation_anomaly_v1
fidelity: F1
verification: tests/integration/test_instrument_observation.py
notes: "Generic synthetic measurement anomaly; no incident replay."
```
The empty source IDs in this example mean no public import has yet occurred; do not tag it as evidence-backed until actual records and approved mapping exist.

### 8.4 Statistical rarity and dataset balance

Maintain two independent sampling profiles:
- **Coverage mode:** deliberately oversample abnormal conditions for training. Illustrative planned allocation: 70% nominal, 20% simulated single anomalies, 10% sensor/observation nuisance or combined safe test scenarios. Ratios are experimental knobs, NOT real-world rates.
- **Rate-study mode:** only if independently validated occurrence rates and exposure are available for the relevant population. For a simple Poisson process, event probability over duration T is (1-exp(-lambda*T)), with compatible units. Do not estimate lambda from reported categories divided by number of reports; accident counts alone are not exposure. ASRS reports are voluntary and cannot establish prevalence. Document uncertainty and applicability. If no adequate exposure, disable rate-study mode or label purely hypothetical.

Use seeded categorical/stratified sampling and bounded parameter ranges, per-family coverage counts and scenario deduplication. Keep normal scenarios with nuisance noise/visibility/temperature so anomaly models cannot simply identify a pristine versus noisy domain. Vary nuisance variables independently of event class. Record sampling probability/design weights where meaningful, and never report realistic accident probability from an enriched synthetic dataset.

### 8.5 Agent generation and validation

Scenario agent input: approved event catalog (abstract categories only), aircraft capability report, allowed schemas and broad coverage statistics. Output a JSON `ScenarioProposal` containing scenario family, candidate parameter profile IDs, sensor suite, weather class, duration, source tags and one-sentence rationale. No executable code, raw simulator property names, detailed real event references, or directives to maximize harmful outcomes. A deterministic compiler validates fields, allowed numeric envelopes, compatibility, source provenance, reproducibility, bounded run duration and expected observable mechanism. Reject invalid proposals; record rejection reasons. Proposals may inform new cases, not invent unsupported physics or percentages. Human review required for entirely new physical model families before registry promotion.

The final scenario has `source_kind` (manual_fixture, public_informed, statistical, agent_proposed, hybrid), source evidence IDs, generator/model version, exact config hash and seed, private event schedule, approved test outcome criterion. Keep a coverage-driven queue, not a search for extreme harmful outcomes. A safe coverage agent selects underserved valid categories and parameter bins, not outcomes ranked by damage.

### 8.6 Event execution and outcome labeling

A registry maps approved experiment event families to tested backend adapters. The scheduler only invokes known symbolic methods. It records configured onset, actual application, observed verification and end, plus unsupported/no-effect errors. Distinguish fault in physical truth, simulated instrument discrepancy, sensor measurement corruption and rendering failure. For safety-oriented research record simulated stable/completed, recovery-to-configured-envelope, controller fallback, unresolved anomaly, model invalid/out-of-envelope, or timeout. Actual simulation physics may lead to a simulated loss-of-control or ground-impact termination; record only generic outcome flags, not a recipe for producing it, and do not reward agents for these outcomes. Stop invalid numerical trajectories; avoid treating crashes of software as simulated accidents.

## 9. Agentic layer: local, bounded and blinded

Different agents are logical policies sharing an open model runtime, not autonomous unsupervised processes.

| Role | Inputs | Outputs |
|---|---|---|
| Scenario proposal agent | Abstract public taxonomy, capabilities, coverage | Candidate configurations, validated before simulation |
| Simulated pilot agent | Delivered instruments/sensors, task objective, history | Bounded simulated high-level tasks |
| Sensor analysis agent | Delivered experimental sensor streams/features, camera observations | Anomaly category hypothesis, confidence, uncertainty, request additional observations |
| Evaluation agent (optional) | Completed run summaries and private labels only after execution | Human-readable explanation; deterministic metrics remain authoritative |
| Rule baseline | Same allowed observations | Deterministic task choices and anomaly decisions |

LLM not a human pilot; it has no body, physiological response or human operational expertise. Use a deterministic flight controller for all low-level controls, model-supported autopilot modes, actuator limits and numerical stability. For this simulator, permissible high-level task examples: maintain current simulated objective, request instrument cross-check, request more sensor evidence, hold configured baseline profile, switch to prevalidated generic recovery-mode test, terminate simulation safely. Do not expose operational aircraft instructions or real-world interface.

JSON schema strict: task type enum, target ID restricted to configured test objectives, optional duration within run bounds, confidence [0,1], uncertainty flag, summary <=512 chars. Reject unknown keys, out-of-range values, arbitrary function names/paths or unsupported capabilities. Do not execute generated code. Allow at most one retry for malformed output; deterministic fallback if model timeout/unavailable. Log request hash, model/revision, prompt version, structured output, validation results, response time, accepted action and eventual execution. Avoid collecting private reasoning traces; short decision summaries suffice. Use local model only.

Model setup: choose exact Ai2 Olmo Instruct checkpoint with verified license and availability. Test local inference via Transformers or compatible llama.cpp build. Pin model revision and tokenizer; if quantized, document conversion source, revision and method. Keep large weights ignored by Git, checksum and fetch manifest. No external inference required. Local server loopback only and no generic tool access. Set temperature, max output and time budget; deterministic seed when supported, but log outputs for replay. Build baseline first. For videos, initial LLM can receive numerical observations, OCR results or documented derived image features. Never claim a text LLM sees raw images. Optional local openly documented image/vision model after verifying license and image-interface capability; store encoder output model/version and evaluate separately. Raw images are recorded regardless of whether model consumes them.

### Observation blindness test

Construct two runs with identical delivered observations and different hidden event labels/filenames. Assert serialized agent inputs are identical. Ensure prompt does not include config/event IDs encoding class, future timestamps, parent report ID, hidden truth or ideal noise-free data. The evaluator joins predictions to truth after simulation. Agent can honestly report unknown when signals do not support diagnosis.

## 10. Configuration and orchestration

Example configuration (a contract to implement; values synthetic and illustrative):
```yaml
schema_version: 1
experiment_id: demo_cockpit_v1
seed: 2026
backend:
  kind: jsbsim
  aircraft_id: approved_demo_aircraft
  physics_rate_hz: 100
simulation:
  base_rate_hz: 200
  duration_s: 120
  segment: nominal_stabilized
  terminate_on_invalid: true
scenario:
  mode: coverage
  source_kind: statistical
  catalog_version: 1
  profile: demo_mixed
  allow_unsupported: false
sensors_config: configs/sensors.yaml
camera:
  backend: flightgear
  enabled: false
  required: false
agent:
  kind: baseline
  decision_rate_hz: 1
  timeout_s: 30
  blinded: true
recording:
  output_format: parquet
  private_ground_truth: true
  frame_format: png
  compression: zstd
  flush_rows: 10000
```

No actual aircraft ID called approved_demo_aircraft is assumed. Replace with verified local identifier. Validate all references before running. For visual acceptance use dedicated config with camera enabled/required; missing FlightGear should fail that config, not silently turn on mock. Config resolve to canonical sorted JSON, save copy before execution. Scenario compiler generates private resolved events file with protected visibility from agent. Support CLI:
```bash
aerotwin data import --source ntsb --input data/raw/approved_export.csv
aerotwin catalog build --sources data/normalized --out data/catalog
aerotwin scenarios generate --config configs/batch.yaml --count 20 --generator statistical
aerotwin scenarios generate --config configs/batch.yaml --count 20 --generator local-llm
aerotwin run --config configs/normal.yaml --out outputs/normal
aerotwin run --config configs/abnormal.yaml --out outputs/abnormal
aerotwin batch --config configs/batch.yaml --runs 100 --workers 2
aerotwin verify-run outputs/normal
aerotwin replay outputs/normal
aerotwin evaluate --dataset outputs/batch --out outputs/benchmark
aerotwin dashboard --dataset outputs/batch
```
Implement subprocess lifecycle management, signal handling, deterministic cleanup, no leaked simulator/model workers. Atomic output directories: write partial run plus status, flush and rename/mark complete only after verification. A batch manifest records every requested run including failures; do not drop inconvenient outcomes.

## 11. Dataset design and recording

Per-run folder:
```text
outputs/<experiment>/<run_id>/
  manifest.json resolved_config.json status.json
  truth/aircraft.parquet
  truth/events.parquet
  truth/ideal_sensors.parquet
  observations/instruments.parquet
  observations/sensors/imu_panel.parquet
  observations/sensors/cabin_baro.parquet
  observations/sensors/vibration_panel.parquet
  observations/cameras/frames.parquet
  observations/cameras/camera_forward/00000000.png
  observations/audio/microphone_cabin.wav
  agents/decisions.jsonl
  agents/executed_tasks.parquet
  quality/summary.json
  logs/run.log
```
Separate truth from observations; use independent access interface. Do not store every frame in memory. Write bounded chunks and flush row groups; explicit `status` for interruption. Parquet schema per modality (avoid wide sparse union). Global IDs: experiment_id, run_id, aircraft_profile_id, sensor_profile_id, sensor_id, source_model_id; stable sample sequence and integer nanoseconds. Use units metadata in schema and manifest. Missing samples include null value, reason flag, expected position or sequence gap. Avoid silently upsampling. For audio blocks record first sample index, timestamp, exact rate, length and gaps. Store derived features in separate versioned tables.

Required metadata:
- experiment/run IDs; scenario source and generator; config hash; model/asset/dependency revisions; seed hierarchy;
- hardware/OS/rendering backend; backend property map; units; mount frames; sample rates and actual measured rates;
- camera calibration, encoding settings, capture sync uncertainty; audio fidelity;
- source snapshots and licensing references; simulation assumptions and model fidelity;
- termination reason, accepted action history, data quality and limitations.

Manifest lists expected and actual streams, bytes, row counts, start/end, hashes and completeness. `verify-run` verifies expected files and hashes, unique sample IDs, monotonically increasing times, allowed nulls, schema, unit and mount IDs, private labels not in observation files, camera paths exist, image decoding/dimensions, audio duration, event times in run interval and status consistency. Do not hash a self-referential manifest; hash data files and optionally separate manifest signature/checksum.

### Storage planning

640×480 RGB uint8 raw frame = 921,600 bytes. At 10 fps, one camera produces about 9.22 MB/s or 33.18 GB/hour uncompressed; two cameras ~66.36 GB/hour. PNG sizes vary by image; benchmark sample output rather than promise compression. 100 runs × two minutes × one camera ≈110.6 GB raw before overhead. Numeric example: 24 float32 values × 100 Hz × 3600 ≈34.56 MB/hour, excluding timestamps/metadata. Audio 16 kHz mono int16 ≈115.2 MB/hour. Camera data dominates. Start with short 640×480 or smaller visual experiments, headless numerical-only bulk runs, then stratified video subset. Disk quota and preflight estimate; halt cleanly before exhaustion, preserve completed data, never silently reduce rate.

Split by run and scenario template/family where appropriate; never random row split adjacent samples from the same run. Keep related camera/telemetry data together.

## 12. Research experiments and evaluation

First implement classical anomaly baselines (feature thresholds calibrated on synthetic train nominal, Isolation Forest or suitable supervised classifier), then multimodal fusion, then local LLM decisions. All offline. Features: IMU moments and spectral power where resolved, pressure residual, signal quality, vibration/acoustic spectral features, image-derived instrument reading/brightness/visibility, cross-modal residual. Avoid label leakage via timestamps, filenames, model IDs or scenario-specific sampling settings. Fit normalization and feature selection on training data only.

Experiment matrix:
A. conventional simulated instrument signals;
B. experimental cockpit sensors only;
C. cameras only;
D. instrument + experimental sensors;
E. instrument + sensors + images;
F. deterministic agent vs local LLM with identical available observations;
G. sensor placement and noise sensitivity (same run seeds across alternatives);
H. held-out scenarios/aircraft profiles, missing modalities and rendering lag;
I. public-informed versus purely statistical versus agent-proposed coverage, using balanced evaluation sets.

Report PR-AUC/ROC-AUC where appropriate, precision, recall, specificity, false alarm rate per simulated hour, missed-event fraction, detection delay (only detected events; separately report misses), calibration where meaningful, runtime and memory, frame loss/sync error, sensor validity and scenario coverage. For enriched data report prevalence and PR-AUC context; do not generalize to real-world prevalence. Bootstrap confidence intervals by whole run, not each autocorrelated sample. Record repeated seeds and algorithm versions. Evaluate action validity, fallback rate and simulated objective compliance, not real pilot skill. Treat model invalidity as separate outcome and do not filter it without reporting.

The dashboard should show:
- health/installed backends / open asset provenance;
- experiment setup and coverage distribution, not false real-world accident rates;
- cockpit image viewer with camera identifier/timing;
- mount placement view with coordinates/axes;
- synchronized sensor charts, run status and time cursor;
- agent decision history and uncertainty;
- mode switch between blind pilot view and evaluator-only ground truth with conspicuous labeling;
- batch progress, disk consumption, quality warnings, failed runs and dataset export;
- benchmark comparison plots with labels and caveats.

The UI is a local research interface; no public dashboard or live hardware controls. Backend remains testable via CLI independent of UI. Use simple local Streamlit or equivalent open framework; run heavy simulations as controlled worker jobs, not inside rerender loop. Use lazy frame loading, downsampling for plots, no massive read into memory.

## 13. Testing, verification and modeling trust

### Unit test inventory

- Seed independence and repeatability; integer schedule event order; timing/latency queue, sample count, non-divisor rational scheduler.
- Configuration/schema validation, unknown keys, unsupported capabilities, invalid paths, duplicate IDs.
- Transform and units: identity/90-degree rotations, quaternion normalization, FRD conversion, accelerometer stationary gravity, offset acceleration and gyro signs.
- Sensor perturbations: bias, noise statistics over sufficient independent samples, quantization, clipping, delay, dropout, deterministic reset, no label in inputs.
- Barometer/thermal step response; vibration modes and sample-rate limits; acoustic waveform/spectral sanity; light ROI bounds; depth known geometry.
- Data source parser malformed/missing columns, duplicate, unknown category, terms manifest; synthetic fixture marked F0.
- Scenario validator rejects arbitrary property names, unsupported systems, unsourced public-informed label and out-of-range config; reproducible generation.
- Agent strict JSON parsing, invalid task fallback, timeout, no arbitrary code, blind observation equality.
- Parquet typed schemas, timestamp order, data lineage, camera index and hash mismatch handling, partial run recovery.

### Integration tests

1. JSBSim approved model resets and advances finite state; controller baseline segment repeats within defined tolerances.
2. Selected generic instrument anomaly modifies only observed channel when appropriate; aircraft physical truth unaffected for pure sensor faults. Disturbance backend must exhibit observable causal effect.
3. A complete 30-second numerical run produces correct expected sample counts and run verification passes.
4. Mounted IMU signals match independently computed analytical test trajectory. Actual JSBSim telemetry feeds plugin, not fixture.
5. Actual FlightGear starts offline, uses correct backend ownership, feeds/receives verified states. Capture real cockpit frame and verify it decodes and documented instrument/pose changes align. If graphics unavailable mark pending, not pass.
6. Public import fixture and one approved actual source snapshot if available; if unavailable document and leave live-data acceptance pending.
7. Local model returns valid schema or fallback, logs decisions and completes a small run without network; same observation passed to rule baseline.
8. Concurrent numerical batch runs isolate state and outputs; worker failure visible, completed runs intact.
9. Replay joins streams without future leakage; synchronized known artificial timestamp test.
10. Evaluate minimal dataset, produce metrics with class counts and data card; test no leakage across split IDs.

### Reproducibility and performance gates

At least two same-seed baseline runs and two different-seed runs. Compare numerical tolerance defined per field and justify; no bitwise guarantee across environments. Record measured simulation-real-time factor, peak memory, throughput, event count, rows and bytes. Use an acceptance config with duration, seed, required streams. Example target synchronization: numerical streams within one base tick; camera time uncertainty explicitly measured and an experiment-specific maximum (e.g. one frame period plus verified transport uncertainty). If not met flag unsuitable rather than adjust timestamps to look aligned. Report skipped tests. Benchmark CPU/graphics/LLM separately.

### Empirical validation path

For F3 claims, conduct independent safe laboratory calibration for the actual intended cockpit device/signal, e.g. known IMU test motion or recorded benign acoustic/vibration conditions from a permitted setup, characterize noise/transfer functions and fit on one dataset then test on held-out data. Publish parameters and uncertainty where rights allow. Do not collect human or identify individuals; this project's sensors are cockpit mounted. Calibration of one device does not validate all fault scenarios. Without measurements, release as synthetic experimental benchmark only.

## 14. Security, licensing and operations

- Simulator subprocesses bound to local process/loopback, no routes to physical devices. Sanitize config paths; no arbitrary executable config or shell evaluation. Validate source files, prevent archive traversal; safe YAML parsing. Data reports/model outputs are untrusted content, never instructions.
- Apply bounded timeouts and memory/disk limits. Use graceful cancellation, atomic writes, checkpoint status and process cleanup. Track failures in batch summary, retain diagnostic logs.
- No secret API keys. Disable outbound network in experiments after dependencies/assets fetched. Avoid dynamically executing downloaded model code; prefer audited standard loaders.
- Review source and data terms separately; distribute only approved open/redistributable components and references. Do not automatically redistribute raw source reports. Keep private ground truth separate from blind evaluation.
- Keep a changelog and explicit versioned schemas. Re-run validation before promoting model or dataset revision. Never overwrite a released dataset without manifest version change.

## 15. Project interfaces and completion demonstration

Reference demo sequence:
1. Open original cockpit view in FlightGear; show three fixed camera/IMU locations as labeled mount coordinates.
2. Start verified normal simulation segment with deterministic agent; record actual motion, panel IMU, cabin pressure proxy and camera images.
3. Run a generic public-category-informed or statistical abnormal scenario from supported catalog. Show observation discrepancy, agent detection and bounded simulated response. Display private event band only in evaluator view.
4. Modify IMU orientation/noise config; repeat same seed and compare signals.
5. Generate an approved agent-proposed scenario, show compiler validation and source provenance.
6. Run small batch, inspect completed versus failed runs, export Parquet and frame index.
7. Compare baseline anomaly detector with fused data and agent, inspect data quality, caveats and reproducible command.
8. Re-run with no network and verify report; publish a dataset card indicating synthetic-only and fidelity of each stream.

Do not claim full takeoff-to-landing or detailed airliner systems if only stabilized flight segment has passed. The complete project target expands flight phases where the chosen aircraft/controller supports them, and the implementation status must disclose unsupported portions. No avatar, wearable or physiological sensing should appear even in the final demo.

## 16. Milestone-by-milestone implementation backlog

Use these as ordered Codex tasks. Each gate requires actual tests and documented artifacts before marking complete.

| Milestone | Work items | Acceptance criteria |
|---|---|---|
| M0 — bootstrap | Inspect environment; repo, AGENTS, package lock, licenses registry, doctor; unit test harness | Fresh install core, doctor output, lint and basic test; open-source policy recorded |
| M1 — kernel | Tick clock, typed schemas, config validation, seed tree, fixture backend and orchestrator | Deterministic 30 s fixture run, schedule and gap tests; fixture clearly F0 |
| M2 — aircraft | Probe JSBSim, select approved model, property map, reset, fixed-step dynamics, deterministic baseline controller | Real backend advances finite state, stable defined segment, repeatability report |
| M3 — cockpit sensor core | Frame contract, mount registry, IMU, pressure, noise, calibration config | Stationary, rotation, lever-arm, pressure and delay tests; actual backend streams |
| M4 — storage | Parquet, JSON manifest, labels separation, partial/atomic writer, verification, reader | Complete run passes integrity checks; corrupt/missing file tests fail |
| M5 — event modeling | Capabilities registry, generic disturbance/observation/sensor anomaly adapters, scheduler, outcome taxonomy | Supported test events verified causal; unsupported rejected; baseline unchanged |
| M6 — actual cockpit visuals | Install FlightGear, adapter and local interfaces, verified aircraft model, camera capture and mount metadata | Real cockpit images, pose/clock sync measured, instrument display check; no fake output |
| M7 — new sensor plugins | Vibration proxy, acoustic proxy/audio capture, relative light; additional optional plugins | Forward-model docs, declared fidelity, causal input tests and spectral/calibration tests |
| M8 — public sources | Manifest, NTSB/ASRS import and taxonomy mapper, missingness/coverage, source license review | Fixture parser + approved real export if available; unsupported categories tracked |
| M9 — scenario generation | Stratified statistical generator, catalog compiler, provenance, dedupe, coverage configs | Repeatable scenario set, invalid proposals rejected, no false real rates |
| M10 — local agents | Rule baseline, Olmo local inference, scenario proposal, blind pilot/anomaly agent, action schema | Offline local model demo, fallback tests, blindness tests and full decision log |
| M11 — batch and replay | Worker isolation, quotas, run manifests, reader, deterministic action replay | 10–100 short runs depending on compute, no invisible failures, replay checks |
| M12 — dashboard | Local UI for setup, camera frames, mounts, timeseries, agent logs and truth-mode toggle | Usable playback and batch summaries, all loaded from artifacts, no placeholder claims |
| M13 — evaluation | Feature extraction, group splits, numerical/camera/fusion baselines, metrics | Held-out run evaluation with declared prevalence and confidence limits |
| M14 — optional full flight/more fidelity | Add validated phases/systems/advanced geometry sensor as feasible; improve coupling and calibration | Documented per-phase and per-model acceptance; unsupported items remain explicit |
| M15 — release | Offline demo, docs, data card, license audit, test suite, reproducibility and known limitations | Another machine can follow installation; verified outputs and honest final status |

### Detailed execution prompts to use with Codex

**Prompt 1 (M0–M1):** Read blueprint and existing files. Create package skeleton and AGENTS.md. Implement clock/config/seed/contracts and a deterministic synthetic fixture. Make `doctor`, `validate-config`, and `run` work on tiny smoke config. Establish unit tests and report limitations. No LLM, camera or unsupported physics yet.

**Prompt 2 (M2–M4):** Install/pin verified JSBSim, inspect property catalog, choose approved model, implement backend/normal segment controller, coordinate and sensor models, then Parquet writer/verification. Run actual JSBSim demo and analytic IMU tests. Ensure no fixture data mislabeled.

**Prompt 3 (M5–M7):** Implement only verified generic event adapters and scheduler. Integrate actual FlightGear cockpit rendering with one physics authority; configure camera, timestamps, pose and image validity. Add modeled vibration/acoustics/light with honest fidelity. If visualization fails, keep headless working and detail blocker.

**Prompt 4 (M8–M9):** Implement public data ingest using documented user-approved exports, preserved terms and hashes; normalize broad categories and unsupported flags. Implement seeded statistical scenario generation, provenance and compiler checks. Do not replay named accidents or invent real prevalence.

**Prompt 5 (M10):** Integrate local fully open model candidate with baseline policy, strict scenario/pilot schemas, observation isolation, timeouts and fallback. Test offline with one valid local model run and replay log. Never give LLM uncontrolled simulator property or code access.

**Prompt 6 (M11–M15):** Implement batch/replay, dashboard, research splits and metrics, full demo docs and completion report. Verify actual streams and test logs. Report model fidelity, missing features, graphics constraints, public data availability, and unsupported flight phases. Do not state complete until corresponding gates pass.

At every prompt: inspect current state, use existing code rather than overwrite, run relevant tests and update implementation-status. Stop and explain specific blocker if required capability unavailable. The release report should distinguish passed, failed and skipped acceptance tests, and provide actual commands to reproduce.

## 17. Upstream references and evidence

These authoritative pages informed the blueprint. Recheck matching installed releases and exact API details during implementation. This report does not certify compatibility or independently validate any simulator.

- JSBSim upstream source and licensing (LGPL 2.1): https://github.com/JSBSim-Team/jsbsim
- JSBSim technical documentation: https://jsbsim-team.github.io/jsbsim/
- FlightGear project and GPL: https://www.flightgear.org/about/ and https://www.flightgear.org/about/license/
- FlightGear source: https://github.com/FlightGear/flightgear
- FlightGear supported interface overview: https://wiki.flightgear.org/Interfacing_FlightGear
- FlightGear configurable I/O protocol: https://wiki.flightgear.org/Generic_Protocol
- FlightGear aircraft-specific property reference: https://wiki.flightgear.org/Property_Tree/Reference
- Blender open source project: https://www.blender.org/
- Ai2 Olmo fully open model family: https://allenai.org/olmo
- Olmo 3 training and model artifacts: https://github.com/allenai/Olmo-core/tree/main/src/scripts/official/OLMo3
- llama.cpp local inference and license: https://github.com/ggml-org/llama.cpp
- NTSB public aviation data and definitions: https://www.ntsb.gov/safety/data/pages/Data_Stats.aspx
- CAROL public investigation query: https://my.ntsb.gov/home
- NASA ASRS database: https://asrs.arc.nasa.gov/search/database.html
- NASA ASRS data limitations: https://asrs.arc.nasa.gov/search/dbol/aboutdata.html

## 18. Final implementation deliverables checklist

- [ ] Open-source dependency lock and license/asset/model/data manifests.
- [ ] Runnable headless numerical flight simulator, approved physical model and deterministic controller.
- [ ] Verified FlightGear cockpit camera frame capture, synchronization and explicit instrument capability map.
- [ ] Configurable cockpit-mounted sensors, documented forward model per device, calibration and mount frames (no human/wearable/impedance).
- [ ] Generic event scheduler, source catalog and public/statistical/AI scenario compiler with provenance.
- [ ] Local blind agent plus deterministic baseline, bounded simulated actions, logs and offline operation.
- [ ] Structured dataset, quality verifier, actual example artifacts, private truth and observed streams.
- [ ] Batch generator, replay, dashboard, evaluation scripts and group-wise splits.
- [ ] Reproducibility/test evidence, dataset card, sensor fidelity/model cards and limitations.
- [ ] Completed or explicitly pending flight-phase expansion, empirical calibration, optional sensors and graphics features.

**End of blueprint.** Treat this as a specification, not an assertion that the system already exists. The first command to Codex should be to implement M0–M1, with subsequent milestones gated on verified progress.
