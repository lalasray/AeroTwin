# Acceptance and reproducibility

Run from a checkout. The supported install uses Python 3.12 and editable source so the package can find versioned assets. The engineering gate logs are cumulative pytest summaries at the time of each milestone. Use git log and docs/implementation-status.md to identify incremental changes. Query aerotwin doctor to inspect the current environment.

```sh
ruff format --check .
ruff check .
pytest -q
python scripts/probe.py
python scripts/demo.py --out outputs/validation
aerotwin dashboard --dataset outputs/validation/batch
```

The demo asserts baseline vs rotated IMU trajectory equality, checks actual instrument images on both sides of onset and end, runs statistical, taxonomy and learned batches, replays accepted tasks and evaluates held-out runs. Read report.json in the chosen directory. Reusing paths fails by design. For Python network denial in that demo only set PYTHONPATH to the absolute scripts/offline directory before the demo. Unset it before running the loopback dashboard. The audit hook covers CPython socket connect, sendto and name lookup in the demo and children. It is not OS-level isolation. For air-gapped use prepare wheels and local assets before disconnecting the host.

## Evidence and limits

* The 200 Hz integer schedule triggers an AT1 state every 10 ms. The simulation checks each JSBSim clock within 10 ns. Sensor delivery timestamps may fall between ticks and only enter the observer on a decision boundary. Latency extending past run end is retained, with no future agent access.
* Repeated in-process AT1 trajectories and numerical replay require exact field equality on the same tested stack. The nominal 120 s gate allows altitude error below 2 m, speed error below 0.2 m/s and requires positive geographic progress. These are regression guards based on the original test profile. Cross-host bitwise identity and identical wall time, compressed file hashes or LLM text are outside the guarantee.
* Nominal and disturbed runs have different IDs even with the same seed. Compare physical fields, not the identifier. Two independent same-seed pairs and a third seed are exercised in tests/test_offline.py. tests/test_events.py uses paired physical and observation runs. tests/test_quality.py covers downsampling, noise spread and unexpected files.
* Recording is bounded by 120 s, 16 devices, one panel camera, fixed 640 × 480, at most 20 fps, one optional proxy group and 2,048-row buffers per table. The CLI batch limit is 1,000 runs and four workers. The disk budget is a conservative preflight reservation. It is not a hard OS quota. Worker timeout and failed/partial folders remain visible. Close the viewer with Ctrl+C. Keep diagnostics and rerun failed cases under a fresh output name. There is no mid-flight restore.
* Replay reintegrates the dynamics, verifies physical state, reconstructs delivered observations and re-executes the monitoring task record. It reads the saved simulated devices and images. The deterministic AT1 controller is independent of any inferred diagnosis. No visual or language re-rendering is needed.
* The benchmark calibrates on nominal runs only. The committed metrics illustrate code execution. They provide no evidence of generalization, true rates, sensor calibration or certification. The load tests are short. No long-duration soak testing, GPU benchmarking or separate Linux host qualification has been performed.

## Validation beyond the default demo

Actual FlightGear acceptance requires the verified asset tree, consent to the asset terms, a measured view transform, instrument response and capture timing. The transport probe is independent of the AT1 panel tests. Do not mark that gate passed based on the existence of a PNG. The optional language-model gate passed on the pinned Windows CPU build. See [reproduction steps and limitations](../models/README.md). Data-import acceptance on real records still requires a permitted export. Unit tests for F0 parsing do not clear that gate.
