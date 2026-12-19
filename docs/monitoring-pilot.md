# Two-pilot A320 and 777 capture

The crew replay shows reference motion. Open [measurements/signals.html](instruments.md) in new recordings for simulated wrist devices with airframe vibration and independent measurement errors. The same folder includes gaze estimates with angular drift and jitter.

Open [Scenario Studio](setup.md#record-your-first-flight), select **Intermittent speed disagreement** in the A320 departure example and leave **Animate both pilots and record six views** checked. Select **Record this plan in FlightGear**. Keep the 2400 × 900 window visible. The browser preview shows the plan. FlightGear renders and records the crew.

![Recorded A320 departure. The two pilots share the centre cockpit view and each has a camera in the right column.](images/a320-monitoring-pilot.jpg)

Every recordable Studio plan starts with crew enabled, including custom plans, approaches and collisions. In a multi-aircraft encounter the two pilots, four wrist sensors and gaze streams belong to aircraft A. The other aircraft have motion tracks. Uncheck the crew option or append `--no-pilot` for four views. The legacy incident and manual launchers are separate.

```powershell
.\.venv\Scripts\python.exe -m aerotwin.capture.studio_capture .\docs\examples\at-1aadc24f080d5634108b.json
```

## Inspect the run

Open **crew-review.html** in the run folder. Keep the MP4 files beside it. Playback starts just before the first crew event or near the motion trigger if there are no events. Use the event buttons to jump to an incident and compare the pilots’ gaze targets and wrist angular speeds. The graphs show the most recent six seconds.

| File | What to look for |
| --- | --- |
| `flight.mp4` | Full six-view recording with event subtitles. Chase, shared cockpit and captain across the top. Left window, right window and first officer below. |
| `captain.mp4`, `first-officer.mp4` | One moving 480 × 360 crop per pilot. The tracker projects the head position into the corresponding 800 × 450 seat camera and smooths the crop over 100 ms. Use the full view to see controls or hands outside the crop. |
| `crew-cameras.csv` | Estimated head centre and crop rectangle in full-frame pixels from the upper left. Each raw frame has a row per pilot. |
| [`pilot-events.json`](examples/pilot-events.json) | Actions, actors, display evidence and transition times. Seek to `elapsed_ms / 1000` seconds in any of the videos. |
| `pilot.csv` | Both sets of joint transforms, control inputs, monitoring states, attention and startle. Original unprefixed labels refer to the first officer. `pf-` is the captain and `pm-` the first officer. |
| `wrist-imu.csv` | Four rows per simulation sample, identified by pilot and wrist. Each includes position in metres, specific force in m/s², angular velocity in rad/s and a validity flag. |
| `gaze.csv` | Two rows per sample. Modeled eye origin and unit direction, eye angles relative to the head, head angles in degrees, target, phase, evidence, startle and validity. Blink rows have blank direction and eye angles. |
| `capture.json` | File hashes, frame layout, crew summary and valid sample counts. |

All three videos share presentation timestamps. A final hold can repeat the last image. The sensor clock is independent of video frame rate. Join by `sim_ms` (simulator time), `elapsed_ms` (first image midpoint) or `event_ms` (motion trigger, with startup at negative times). See [timing and limitations](live-capture.md#timing) for camera latency.

## How the crew responds

### Live traffic encounters

After the primary controller detects a conflict, each pilot responds with a separate delay and a brief startle. They alternate between the detected aircraft, forward view and instruments. The target comes from the first conflict that triggered the controller. Look for `traffic B` or `traffic C` in `gaze.csv`. The time of the initial response in `pilot-events.json` precedes the first settled look. A controller can act without visual acquisition.

The model uses the recorded relative position and aircraft orientation. It turns the head toward traffic within 82 degrees of forward and 35 degrees of elevation. The gaze ray points from each simulated eye midpoint toward the traffic reference point. The viewing limits and reaction times are assumptions. The model has no visibility or occlusion test. The simulated crew does not override the encounter controllers or change the collision outcome.

### Other profiles

Both pilots scan their instruments and surroundings. Driven flights use the commanded heading for the wrist motion calculation and exclude startup repositioning and terminal holds from valid wrist readings. The 777 uses approximate hand positions on a centred yoke. Simulated arms do not operate the 777 controls. Scenarios without a modeled reaction retain routine scanning.

### Native A320 departures

The departure controller flies the aircraft. The left-seat captain follows its recorded sidestick and thrust commands. The right-seat first officer starts the chronometer and responds to the gear request. The gear command requires a continuing climb above the controller gate and an in-reach wrist target. FlightGear controls the actual gear travel. In `pilot.csv`, compare `pm-gear-request`, `pm-gear-action`, `pm-gear-down` and `pm-gear-pos` (nose gear extension fraction). `pm-ik-error-m` measures wrist solver error, excluding finger contact.

[Each seat runs its own scan](../aerotwin/flightgear/pilot_brain.nas) with a separate seed, dwell times and observation history. The captain looks forward more frequently. A confirmation by the first officer can redirect the captain’s scan after 480 ms. The captain must still observe the indications independently. A pilot may miss a brief fault.

- A comparison requires a settled look outside a blink, a recent look at the pilot’s own display, indications at most 300 ms old and timestamps less than 150 ms apart.
- A blank indication or a difference of at least 6 kt starts a cross-check. A brief pause, blink, head dip and upper-body recoil model surprise. The first officer’s resting hands also respond. A recurrence produces a smaller reaction. No random flight-control movements are added.
- Further evidence after at least 520 ms can confirm the fault. Agreement below 3 kt starts recovery monitoring. The model requires repeated agreement for at least ten seconds after confirmation or 1.7 seconds after suspicion. It never reads the planned event time, scenario label or raw airspeed to decide when to react.

[FAA monitoring guidance](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_120-71B.pdf), [NASA scanning research](https://ntrs.nasa.gov/citations/19870020629) and [EASA startle research](https://www.easa.europa.eu/en/document-library/research-reports/easarepresea20153) inform the design. Durations, amplitudes and thresholds are engineering assumptions. Startle is an animation parameter from zero to one. It cannot establish panic, workload or emotional state. The behavior has no airline training or human-subject validation.

## Virtual sensor model

[The arm solver](../aerotwin/flightgear/pilot_pose.nas) uses two-link inverse kinematics. The deck frame uses X aft, Y right and Z up in metres. Each band is rigidly attached to the distal forearm, 30 mm above the wrist. Its X axis runs from elbow toward wrist, Y follows the rotated right axis and Z points into the band from the housing. No independent forearm twist is modeled.

[The wearable exporter](../aerotwin/crew/wearables.py) combines aircraft attitude, velocity and the moving band offset from the aircraft reference. It differentiates on simulator time, removes gravity and resolves angular rate and specific force in the local band frame. The first and last two samples, missing inputs and derivative windows crossing gaps over 250 ms are invalid. The model excludes sensor biases, vibration, skin slip and electronic noise. Abrupt control or animation changes can produce derivative spikes.

Gaze is a synthetic ray from a modeled midpoint between the eyes toward approximate deck targets or the forward direction. It transitions ahead of the head over 95 ms after a 45 ms delay. A target can be recorded while the eyes are still shifting. Use the phase, validity and evidence fields together. There is no pupil measurement, eyelid animation, visual occlusion test or independent eye rendering. The model has rigid fingers, no speech and no physical contact solver.

The [model builder](../aerotwin/crew/pilot.py) checks the pinned FlightGear pilot mesh, texture and cockpit, then creates the two articulated figures and wristbands in an isolated aircraft copy. The repository distributes no pilot mesh or texture. Turning off the option restores the original interior in that aircraft copy at its next capture. The 777 uses its own flight deck transform for seating, camera projection, gaze and wrist acceleration. NumPy and FFmpeg come from the [existing open-source dependencies](../requirements.txt).
