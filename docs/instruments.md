# Virtual sensor measurements

Open **measurements/signals.html** inside a completed Studio flight. Choose a device and axis, then click the overview or move the slider. The top plot covers the recorded event. The other plots show a selected interval and the difference between the modeled device and its reference. Zoom ranges from half a second to ten seconds. **Video** gives the corresponding time in `flight.mp4`. The page works offline.

![The cockpit vertical accelerometer during the Honolulu takeoff roll. The reference is blue, the modeled signal is orange and their difference is green.](images/sensor-comparison.png)

## Compare the same sensor before and after liftoff

These [802 samples](examples/honolulu/sensor-comparison.csv) come from the [Honolulu recording](examples/README.md#honolulu-crew-replay-with-terrasync) with the default device profile and plan ID as the seed. The older capture supplied wheel contact and fan speed from its property snapshots. The comparison uses the vertical cockpit accelerometer and the two inclusive windows shown below.

| Time after roll trigger | Wheel state | RMS difference from reference |
| --- | --- | ---: |
| 18–20 s | Loaded | 0.336 m/s² |
| 44–46 s | Airborne | 0.0793 m/s² |

![During climb, the same cockpit device has a smaller difference from the reference. The vertical axis scales automatically.](images/sensor-climb.png)

The RMS number includes vibration, sensor response, bias and noise. It is a comparison with a simulated reference, not an accuracy rating. Each chart scales its vertical axis independently. The synthetic vibration component in the CSV is measured before device filtering. Subtract `reference_z_mps2` from `measured_z_mps2` to reproduce the lower plot.

## Which files to use

Original FlightGear and kinematic exports stay in the run root. The crew replay continues to display reference motion. For experiments with measurement error, use the following files in **measurements/**.

| File | Contents |
| --- | --- |
| `imu.csv` | 200 Hz by default. Filter by `device` for cockpit, captain or first officer and wrist side. Specific force in m/s² and angular rate in rad/s. A clipped reading reaches the configured device limit. Invalid readings are blank. |
| `vibration.csv` | Common aircraft vibration before filtering, ground speed, contact, N1 in percent and normalized turbulence when recorded. The six motion fields contain only the added vibration. |
| `pressure.csv` | 25 Hz outside and cabin pressure in Pa. Differential pressure is cabin minus outside. Missing cabin data stays blank, including on the example 777. The experimental cabin schedule never fills missing observations. |
| `probes.csv` | Native A320 departures. Total and static pressure, calibrated airspeed, angle of attack and bus voltage at the original property cadence. These are separate instrument channels. Display faults and switch states stay in the original files. |
| `gaze.csv` | Both pilots when enabled. Unit rays in the deck frame at original gaze timestamps, with angular bias, drift and jitter. Blinks retain invalid rays. Use the original `gaze.csv` for targets, evidence and labels. |
| `model.json` | Effective settings, seed, input and output hashes, source cadence, device counts, clipping and excitation source. |

Join files by device and timestamp. `event_ms` is relative to the motion trigger, `elapsed_ms` is video time and `sim_ms` is FlightGear time. The IMU and barometer cover the motion window. Gaze and probes retain their own recording windows, including pre-roll. A zero reading is distinct from a missing value.

## How the signals are generated

- **Motion.** The [reference IMU](live-capture.md#motion-and-pressure) is co-located with the simulated pose. Axes are forward, right and down. Wrist devices use each animated band's local axes. The high-rate grid uses linear interpolation only between valid adjacent samples, with a 100 ms maximum gap by default. A 200 Hz output does not recover physical detail absent from the roughly 40 Hz source.
- **Rolling and airflow.** A damped stochastic oscillator near 11 Hz grows with ground speed while the main wheels carry weight. At liftoff, a lower-frequency component near 1.6 Hz takes over. Its amplitude varies with speed and the recorded turbulence setting. Ground speed is a proxy for airflow. New native A320 flights use per-frame wheel contact and low-spool speed. Older Studio runs use property snapshots with a 1.5 s limit. Scripted aircraft use commanded height relative to the runway for contact and omit engine tones.
- **Engines and mounting.** Each recorded N1 drives its own component, nominally 52 Hz at 100%. Small rotational disturbances accompany the accelerations. The same airframe disturbance is rotated into each wrist frame and attenuated to 42% before independent device errors. No measured engine spectrum, suspension, wrist transfer function or aircraft-specific resonance calibration is available.
- **Instruments.** Independent seeded streams provide device offsets, slowly wandering bias and white noise. For a one-sided noise density the initial sample standard deviation is density times the square root of half the sample rate. Drift increments scale with the square root of elapsed time. The IMU applies a first-order 55 Hz response, 16-bit quantization and saturation. Pressure and probe channels have their own lag, resolution, bias, drift and noise. The gaze model perturbs direction and renormalizes the result.
- **Limits.** This model does not simulate hardware clock drift, communication latency, independent sensor faults, temperature compensation or camera-based eye tracking failures. It cannot correct inadequate simulator dynamics or validate absolute hardware accuracy. The added readings never drive the aircraft or the pilot decisions.

[NASA's jet transport cabin study](https://ntrs.nasa.gov/citations/19750020964) motivates varying direction and vibration by flight phase. The study measured cabin floors on other aircraft. The assumed electronic noise densities use [Bosch BMI270 specifications](https://www.bosch-sensortec.com/en/products/motion-sensors/imus/bmi270) as a consumer MEMS example. The [Kalibr IMU noise model](https://github.com/ethz-asl/kalibr/wiki/IMU-Noise-Model) explains white noise and bias random walks. All transfer amplitudes, frequencies and other device settings are adjustable engineering assumptions. For physical accuracy, calibrate against time-aligned recordings from the target device and mount.

## Reprocess a Studio capture

New Studio captures generate the comparison automatically. Older verified Studio captures need `capture.json`, `clock.txt` and the recorded source exports. The original low-rate incident launcher lacks this clock. The command below uses the [existing Python environment](setup.md) from the repository root. Set `$run` to your completed recording.

```powershell
$run = 'runs\FG-EXAMPLE'
.\.venv\Scripts\python.exe -m aerotwin.telemetry.measurements $run
```

Use a copy of [instruments.json](../aerotwin/config/instruments.json) for a different profile. For example, change the three runway amplitudes or pressure lag in the copied JSON before running the second command.

```powershell
Copy-Item .\aerotwin\config\instruments.json .\runs\my-instruments.json
.\.venv\Scripts\python.exe -m aerotwin.telemetry.measurements $run --config .\runs\my-instruments.json --seed 42
```

That creates `measurements-42/`. Repeating the same run, software, settings and seed reproduces the files. A conflicting folder is left intact. Use a new seed for another realization. Native airframe tracking and sensor reference files remain unchanged. No additional packages or downloads are required.
