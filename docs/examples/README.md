# FlightGear data samples

Each example uses a FlightGear capture. Modeled IMUs add synthetic vibration and device errors to the captured motion. Both examples use the [default profile](../../aerotwin/config/instruments.json) and the plan ID as the seed. Public investigations inform the fictional scenarios. Use **Download raw file** if GitHub truncates a CSV preview.

## Honolulu crew replay with TerraSync

The [replay](../images/honolulu-crew.png) shows the second airspeed discrepancy on the [Honolulu departure](at-4cde0290ba04d5948dcf.json). This recording used TerraSync and captured 3,064 synchronized frames. The [event log](honolulu/pilot-events.json) shows the first officer starting a cross-check at 54.325 s and confirming the discrepancy at 55.825 s.

![Full six-view frame of the A320 climbing above Honolulu, with both pilots and the coast visible](../images/honolulu-climb.jpg)

Find `00126283.jpg` in the [frame readings](honolulu/alignment.csv). At **55.712 s** after the roll trigger (01:58.154 in the video), the source read **200.3 kt** and the right display showed **214.6 kt**. The CSV covers the second excursion, from 52.5 to 58.5 s.

## Earlier six-view A320 crew recording

Run `crew-airbus-01` used the [Honolulu departure plan](at-4cde0290ba04d5948dcf.json). The [crew replay screenshot](../images/crew-replay.png) shows the first officer reaching for the gear selector. The full run recorded 3,161 frames, 3,711 crew samples, 14,844 wrist records and 7,422 gaze records. Counts include invalid rows. The [event log](pilot-events.json) covers all 17 transitions.

![Airspeed error and simulated gaze from 30 to 61 seconds, with close-ups of both pilots’ modeled 200 Hz wrist gyroscopes](../images/crew-plot.svg)

The shaded intervals show the first officer just after gear selection (34.0–34.5 s) and the captain before the first cross-check (40.0–40.5 s). Each close-up uses the same 101 samples per wrist as its overview, with the vertical scale expanded to 0–0.012 rad/s.

The bottom plots show modeled speed minus reference speed for each wrist over five seconds. The plotter linearly interpolates each reference axis to the 200 Hz timestamps before taking the three-axis magnitude. The difference includes vibration, bias, drift, filtering and quantization as well as electronic noise. The smooth movement peaks come from the animated arms. The model has no independent forearm twist or hand tremor.

The reference CSVs cover **30–61 seconds after the roll trigger**. The trigger occurs 62,267 ms into the video. Convert video time to event time with `event_ms = elapsed_ms - 62267`. For example, the first officer begins a cross-check at 40,000 ms, or 01:42.267 in the video. Match streams by time because their sampling rates differ.

| File | Rows | Fields |
| --- | ---: | --- |
| [modeled-wrist-imu.csv](crew/modeled-wrist-imu.csv) | 4,004 | From `measurements/imu.csv` at 200 Hz. Both wrists of the first officer at 30–35 s and the captain at 39–44 s, inclusive. The plots show the magnitude of the three modeled angular rates in rad/s on separate scales. |
| [wrist-imu.csv](crew/wrist-imu.csv) | 4,964 | Reference motion for all four wrists at 40 Hz. Deck position in m, specific force in m/s² and angular rate in rad/s. |
| [gaze.csv](crew/gaze.csv) | 2,482 | Both pilots. Eye origin in m, unit direction, angles in degrees and intended target. The bands show targets during shifts and fixations. Blink rows have no gaze ray. |
| [pilot.csv](crew/pilot.csv) | 1,241 | Selected monitoring states, display readings in kt, gear movement and simulated reactions. The captain is `pf`. The first officer is `pm` and uses the unprefixed state fields. |
| [alignment.csv](crew/alignment.csv) | 1,058 | Selected camera timing and speed fields. The top plot subtracts `right-raw` from `right-shown` in kt. |
| [sensors.csv](crew/sensors.csv) | 62 | Aircraft specific force in m/s², angular rates in rad/s, pressure in Pa and airspeed in m/s. |
| [controls.csv](crew/controls.csv) | 62 | Selected flight, engine, brake and gear commands. |

[Record this plan](../setup.md#record-your-first-flight) with both pilots enabled to generate the full files, six-view video and local replay. [Crew model assumptions](../monitoring-pilot.md) explain gaze, startle, wearable axes and invalid measurements. The pilots are animated and the sensor readings are synthetic.

## Earlier four-view A320 departure from Honolulu

Run `live-airbus-01` in the [capture report](../../catalog/live-coverage.json) used the [intermittent airspeed disagreement plan](at-4cde0290ba04d5948dcf.json). [Load the plan in Studio](../setup.md#record-your-first-flight) to generate a new recording.

![Right display versus source airspeed, forward specific force and pressure during the simulated A320 departure](../images/departure-plot.svg)

The [ATSB report on VH-FNP near Perth](https://www.atsb.gov.au/investigations/ao-2015-107) informed the airspeed disagreement theme. AeroTwin chose the Honolulu departure, the affected side and the error waveform. Each peak label is the largest observed difference between `right-shown` and `right-raw` during that excursion. The pressure plot converts pascals to hectopascals by dividing by 100.

![Throttle command decreases during climb and the gear-down switch changes from 1 to 0 at 31.3 seconds](../images/controls-plot.svg)

The gear-down switch first reads zero at **31.3 s**. It records the command. The gear mechanism can take longer to move.

| File | What to look for |
| --- | --- |
| [alignment.csv](a320/alignment.csv) | Selected columns from all 643 frames between 38 and 61 seconds after the trigger. Compare the source and displayed speeds in knots when the validity flag is 1. |
| [sensors.csv](a320/sensors.csv) | All 263 property samples. Acceleration is in m/s², rotation rate in rad/s, pressure in Pa and display speeds in m/s. Blanks indicate unavailable values. |
| [controls.csv](a320/controls.csv) | Selected flight, throttle, gear and brake controls across the same 263 samples. |
| [timeline.json](a320/timeline.json) | Planned event captions in milliseconds from the video start. The roll trigger is at 66,380 ms. |

For the [pictured frame](../images/a320-departure.jpg), find `event_ms = 42516` in the alignment table. The source reads 197.2 kt and the right display reads 218.6 kt. Its video time is `elapsed_ms = 108896` (01:48.896). The nearest cockpit sample is at 108880 ms. Use that value in the `elapsed_ms` column of both sensors and controls.

## San Francisco approach with TerraSync

The [three-777 plan](at-1aadc24f080d5634108b.json) places both pilots and all six cameras on aircraft A. [Load this case in Studio](../setup.md#try-a-multi-aircraft-encounter).

In the [six-view recording](../images/sfo-crew.jpg), A detects the conflict at 7.000 s. The [crew log](sfo/pilot-events.json) records a response from the first officer at 7.275 s and the captain at 7.400 s. Their first settled looks toward B occur at 8.100 s and 8.150 s respectively. The [gaze](sfo/gaze.csv) and [four wrist IMU](sfo/wrist-imu.csv) excerpts cover 7–10 s. These are simulated reference channels before added device noise.

The [modeled IMU sample](sfo/modeled-wrist-imu.csv) contains 601 readings from the first officer’s left wrist over the same 7–10 s. It preserves all six axes from `measurements/imu.csv` and adds `reference_gyro_y_radps` by linearly interpolating the 40 Hz reference onto the 200 Hz grid.

To reproduce the [README close-up](../images/sfo-gyro-closeup.png) in `measurements/signals.html`, select **First officer left**, **Angular rate Y**, **0.5 s** and center the slider at **8.75 s**. Across the 101 readings from 8,500 to 9,000 ms inclusive, the RMS difference between `gyro_y_radps` and `reference_gyro_y_radps` is **0.000986 rad/s**. This includes all [modeled effects](../instruments.md). The values have no physical calibration against a 777 wrist sensor.

![Crew replay at 8.24 seconds. The captain and first officer both fixate on traffic B. The lower panels show reference wrist motion.](../images/sfo-crew-watch.png)

The six-view frames at 20.712 s and [23.037 s](../images/sfo-crew-contact.jpg) correspond to 50.845 s and 53.170 s of video. The software tracks the first detected conflict. It does not simulate a second crew aboard B or C.

### Earlier four-view recording

In the [original frame](../images/sfo-encounter.jpg) at 20.712 s, the two other aircraft are approaching each other. The tracks and frame timing below come from that earlier recording.

![FlightGear frame at modeled contact. Both 777s are visible in the lower-left window above San Francisco Bay.](../images/sfo-contact.jpg)

The [recorded tracks](sfo/live-tracks.csv) show A and B detecting the conflict at **7.0 s** and C at **8.4 s**. B and C reach the model’s contact boundary at **23.035 s**, when their reference points are 62.9 m apart. The orange load warning is from aircraft A. It does not determine the collision outcome. The simulation ends at contact without modeling damage.

![Separation between the two 777s, with the three detection times and contact marked](../images/sfo-plot.svg)

The [video timeline](sfo/timeline.json) starts 31.126 s before the encounter. In the [frame timing excerpt](sfo/alignment.csv), the midpoint of frame `00058058.jpg` is 23.037 s after the trigger, 2 ms after modeled contact. Rendering latency is unknown.

## Earlier three-aircraft encounter

![Simulated separation between B and C with all three detection times and the contact boundary](../images/encounter-plot.svg)

The [AAIB report on Edinburgh runway separation](https://www.gov.uk/aaib-reports/aaib-investigation-to-boeing-737-800-ei-fjw-and-airbus-a320-214-oe-ivc) was one of the topic references for this design. The simulated encounter uses three aircraft on converging tracks. The graph uses the three-dimensional distance between B and C at each shared timestamp. Their modeled envelopes touch when their reference points are still 45.9 m apart.

Run `live-contact-01` is a different case from the first browser preview. The [recorded tracks](encounter/live-tracks.csv) contain one row per participant per simulator sample. Filter by `participant` and look for the first nonblank `detected_ms`. Aircraft A and B detected the conflict at 7,600 ms and C at 9,800 ms. The model registered contact between B and C at 24,441 ms.

These times start at the encounter trigger. Add 30,759 ms to locate the same events in the [video timeline](encounter/timeline.json). A detection records the simulated controller's decision. The encounter stops at modeled contact.

## Reproduce the plots

From the repository root, run `python docs/plot_samples.py` with Python 3.12 to rebuild the SVGs from the checked-in CSVs and timeline. Run `python docs/plot_samples.py --check` to verify them without writing files. The [plot script](../plot_samples.py) uses only the standard library. Lines connect consecutive samples, with a step for the discrete gear switch. No smoothing is applied.
