# FlightGear data samples

Click a CSV to preview it on GitHub. Use **Download raw file** to open it in a spreadsheet. These are samples from two separate FlightGear runs in the [capture report](../../catalog/live-coverage.json). The full video and image sequences stay in the local recording folders.

## A320 departure from Honolulu

Run `live-airbus-01` used the [intermittent airspeed disagreement plan](at-4cde0290ba04d5948dcf.json). [Load the plan in Studio](../setup.md#record-your-first-flight) to generate a new recording.

| File | What to look for |
| --- | --- |
| [alignment.csv](a320/alignment.csv) | Selected columns from all 643 frames between 38 and 61 seconds after the trigger. Compare the source and displayed speeds in knots when the validity flag is 1. |
| [sensors.csv](a320/sensors.csv) | All 263 property samples. Acceleration is in m/s², rotation rate in rad/s, pressure in Pa and display speeds in m/s. Blanks indicate unavailable values. |
| [controls.csv](a320/controls.csv) | Selected flight, throttle, gear and brake controls across the same 263 samples. |
| [timeline.json](a320/timeline.json) | Planned event captions in milliseconds from the video start. The roll trigger is at 66,380 ms. |

For the [pictured frame](../images/a320-departure.jpg), find `event_ms = 42516` in the alignment table. Its video time is `elapsed_ms = 108896` (01:48.896). The nearest cockpit sample is at 108880 ms. Use that value in the `elapsed_ms` column of both sensors and controls.

## Three-aircraft encounter

Run `live-contact-01` is a different case from the first browser preview. The [recorded tracks](encounter/live-tracks.csv) contain one row per participant per simulator sample. Filter by `participant` and look for the first nonblank `detected_ms`. Aircraft A and B detected the conflict at 7,600 ms and C at 9,800 ms. The model registered contact between B and C at 24,441 ms.

These times start at the encounter trigger. Add 30,759 ms to locate the same events in the [video timeline](encounter/timeline.json). A detection records the simulated controller's decision. The encounter stops at modeled contact.
