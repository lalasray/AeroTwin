# AeroTwin v1 synthetic dataset card

Intended for pipeline testing, synthetic anomaly detection, placement studies and reproducibility research. Exclude operational use, accident reconstruction, certification, real incidence inference, human sensing or biometric claims. There are no physical measurements. Training distributions deliberately enrich discrepancies. This prototype uses one fictional aircraft with a short stabilized segment, fixed initial conditions, identical underlying nominal dynamics, simple synthetic sensor imperfections and idealized instruments. Results do not transfer automatically to other models, flight phases or devices.

## Run contents

| Path | Meaning |
|---|---|
| manifest.json, status.json, resolved_config.json | Private run identity, capability and provenance, checksums, config and schedule |
| truth/aircraft.parquet | JSBSim state at 100 Hz, SI suffixes, FRD, geodetic coordinates in degrees |
| truth/events.parquet | Exclusive-end event intervals, applied delta, unit and validation |
| truth/ideal_sensors/*.parquet | Per-device noiseless forward output, kept separate by shape |
| observations/instruments.parquet | Kinematic altitude and true airspeed readouts, 100 Hz |
| observations/sensors/*.parquet | Mounted specific force and angular rate, pressure and optional proxy tables |
| observations/cameras/frames.parquet and panel/*.png | AT1 projection and simulation timestamps, PNG digest and source |
| observations/audio/blocks.parquet and panel.wav | 10 ms block index and 16 kHz mono PCM16 |
| agents/decisions.jsonl, agents/executed_tasks.parquet | Delivered input, request hash, policy, fallback, accepted and executed monitoring tasks |
| quality/summary.json | Measured sample counts per second, dropouts, timing and process memory |

The modalities share a run directory and integer nanoseconds from reset. A reading becomes available at available_t_ns. Do not join future or private data into a prediction. Missing readings retain their expected sequence and carry null values. See [frames](frames-and-units.md), [sensor models](sensor-models.md), [visuals](visuals.md), [aircraft](model-cards.md) and [scenario definitions](scenario-models.md). F1 is the overall fidelity including the assumed airframe, cameras and proxy devices. Only the ideal rigid-body transform has analytic F2 checks. F0 smoke runs have a separate fixture.json and cannot enter research batches.

## Evaluation

Split complete runs ordered by seed and index at the midpoint. Reject duplicate groups and mixed channel sets. Training and test share templates and the same AT1 dynamics. The demonstration is a within-template smoke benchmark. It provides no held-out-aircraft or unseen-family evidence. The feature vector contains per-channel absolute changes from the first delivered sample and mean absolute RGB change from the first image. Calibration takes 1.1 times each maximum training-normal response with a numerical floor. Numerical and camera fusion use any threshold crossing. The agent baseline scores executed cross-checks. Raw names, timestamps, seeds, events and paths are excluded from scores.

A hit requires a crossing within the private event window. Report the first in-window delay among hits and count misses separately. False positives and specificity are scored on nominal runs. Consecutive crossings no more than one second apart form one alert episode. The hourly figure scales a very short nominal exposure. Precision here uses detected event runs and false-positive nominal runs. Out-of-window alerts on positive runs do not count toward that denominator. Threshold baselines yield binary alarms. No calibrated probabilities or operational precision claims. Intervals use 1,000 whole-run resamples within class and can collapse at 0 or 1 for tiny groups. Read counts before interpreting rates. Failed runs are listed separately.

Output folders are immutable by convention. Creation refuses an existing run or batch path. Preserve the source commit, lock, manifests and versioned copies. Hashes detect corruption but are unsigned and do not authenticate a malicious dataset. Use trusted local artifacts. The viewer's mode toggle separates displays. It is not an access-control boundary.
