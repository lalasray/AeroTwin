# FlightGear data samples

These plots use two FlightGear runs in the [capture report](../../catalog/live-coverage.json). Public investigations supply context for the fictional scenarios. The plotted values come from simulator logs. Click any CSV to preview it on GitHub or use **Download raw file** to open it in a spreadsheet.

## A320 departure from Honolulu

Run `live-airbus-01` used the [intermittent airspeed disagreement plan](at-4cde0290ba04d5948dcf.json). [Load the plan in Studio](../setup.md#record-your-first-flight) to generate a new recording.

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

## Three-aircraft encounter

![Simulated separation between B and C with all three detection times and the contact boundary](../images/encounter-plot.svg)

The [AAIB report on Edinburgh runway separation](https://www.gov.uk/aaib-reports/aaib-investigation-to-boeing-737-800-ei-fjw-and-airbus-a320-214-oe-ivc) was one of the topic references for this design. The simulated encounter uses three aircraft on converging tracks. The graph uses the three-dimensional distance between B and C at each shared timestamp. Their modeled envelopes touch when their reference points are still 45.9 m apart.

Run `live-contact-01` is a different case from the first browser preview. The [recorded tracks](encounter/live-tracks.csv) contain one row per participant per simulator sample. Filter by `participant` and look for the first nonblank `detected_ms`. Aircraft A and B detected the conflict at 7,600 ms and C at 9,800 ms. The model registered contact between B and C at 24,441 ms.

These times start at the encounter trigger. Add 30,759 ms to locate the same events in the [video timeline](encounter/timeline.json). A detection records the simulated controller's decision. The encounter stops at modeled contact.

## Reproduce the plots

From the repository root, run `python docs/plot_samples.py` with Python 3.12 to rebuild the SVGs from the checked-in CSVs and timeline. Run `python docs/plot_samples.py --check` to verify them without writing files. The [plot script](../plot_samples.py) uses only the standard library. Lines connect consecutive samples, with a step for the discrete gear switch. No smoothing is applied.
