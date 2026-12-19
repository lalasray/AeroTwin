# Right-seat monitoring pilot

In [Scenario Studio](setup.md#record-your-first-flight), load the Honolulu example, leave **Animate right-seat monitoring pilot** checked and select **Record this plan in FlightGear**. The pilot appears in the top-right cockpit camera during FlightGear recording. Studio's browser preview shows the planned scenario only.

The option appears on native A320 airspeed display scenarios with the split, intermittent or outage adapter. It is enabled by default in Studio. The command line requires an explicit flag.

```powershell
.\.venv\Scripts\python.exe studio_capture.py .\docs\examples\at-4cde0290ba04d5948dcf.json --pilot
```

![FlightGear capture over Honolulu. In the top-right camera the right-seat pilot leans forward to move the gear selector.](images/a320-monitoring-pilot.jpg)

## What to watch

- **Takeoff roll.** The seated pilot looks up, reaches for the right chronometer and presses and releases its button. The timer belongs to the A320 model. The five-knot motion trigger can occur after this action.
- **Climb.** The existing departure controller flies the aircraft and requests gear retraction. The pilot looks down, leans forward and reaches for the selector. A command requires a pending request, a climb above the controller's altitude gate and a reachable wrist target. FlightGear then moves the gear. The animation introduces a delay, which can affect the subsequent flight.
- **Airspeed disagreement.** Head turns alternate between the forward view, both primary flight displays (PFDs) and central instruments. An observed discrepancy increases attention to the displays. The pilot checks for further evidence and watches recovery before returning to the usual scan. A brief or weak fault can go unnoticed.

In the [recorded example](examples/pilot-events.json), the gear request came 30.825 seconds after the roll trigger. The pilot commanded retraction at 31.950 seconds. The nose gear finished retracting at 42.450 seconds. The pilot confirmed the two discrepancies at 41.200 and 55.075 seconds and continued checking recovery when the recording ended. These times describe one run. Simulator update timing can change the scan and the outcome.

## Inspect a recording

Open the new run folder. Use the subtitles in `flight.mp4` or look up an action in `pilot-events.json` and seek to `elapsed_ms / 1000` seconds. The JSON also gives the indications at each transition. Each `pilot.csv` row comes from the FlightGear clock. Join with the other streams by time, since sampling rates differ. Rendering latency is unknown.

| Fields | Meaning |
| --- | --- |
| `sim_ms`, `elapsed_ms`, `event_ms` | Simulator clock, time from the first video midpoint and time relative to the roll trigger. Negative event times are startup. |
| `target`, `pm-settled`, `task`, `state`, `evidence` | Intended attention, head settling, hand task, monitoring state and current observation. Empty evidence means no qualifying comparison or blank reading. |
| `left_kt`, `right_kt`, `left_valid`, `right_valid` | Display values in knots and validity. An unavailable reading is empty. These are display variables, independent of whether the pilot has looked. |
| `pm-chrono-press`, `pm-chrono`, `pm-chrono-sec` | Button held, timer input and indicated elapsed seconds. |
| `pm-gear-request`, `pm-gear-action`, `pm-gear-down`, `pm-gear-pos` | Latched request and action flags, gear command and nose gear extension fraction (1 extended, 0 retracted). |
| `pm-chrono-reach`, `pm-gear-reach`, `pm-ik-error-m` | Reach fractions and distance between the left wrist and its requested position in metres. This measures only the arm solver. |
| `pm-body-*`, `pm-head-*`, `pm-lu-*`, `pm-lf-*`, `pm-lh-*`, `pm-ru-*`, `pm-rf-*`, `pm-rh-*` | Torso, head and left/right upper arm, forearm and hand transforms. X aft, Y right, Z up in deck-local metres. Pitch, yaw and roll in degrees. |

`capture.json` summarizes the observed actions and hashes the pilot files. Compare the times of the request, hand action and physical gear movement separately. The usual `timeline.json` combines planned scenario cues with measured pilot transitions.

## Model assumptions and limits

The division of duties and attention to instruments draw on [FAA AC 120-71B](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_120-71B.pdf) and [NASA flight deck scanning research](https://ntrs.nasa.gov/citations/19870020629). All numerical thresholds, scan patterns, timing and joint positions are engineering assumptions. No airline procedure or human reaction-time distribution has been validated. Use this for synthetic-data experiments only.

[The controller](../pilot_brain.nas) runs inside FlightGear. A seeded scan varies dwell times. An observation requires a settled head and display updates at most 300 ms old. Comparing speeds also requires a recent look at the right display and display timestamps within 150 ms of each other. Differences of at least 6 kt or a blank reading start a cross-check. Further evidence at least 520 ms later can confirm it. Agreement below 3 kt starts recovery monitoring. The pilot requires repeated agreement over at least ten seconds after a confirmed fault or 1.7 seconds after a suspicion. A recurrence restarts the check. No planned failure timestamp, fault label or unmodified airspeed drives the response.

[The pose solver](../pilot_pose.nas) uses smooth reach trajectories and two-link inverse kinematics. [The model builder](../pilot.py) checks the installed FlightGear pilot mesh, texture and A320 interior hashes before adapting them in the isolated experiment folder. It uses existing NumPy and FlightGear dependencies. The repository ships no pilot mesh or texture. Disabling the option restores the stock interior in that folder on the next A320 capture.

The pilot is a low-polygon figure with rigid hands. There is no finger articulation, eye tracking, speech, cloth physics, collision solver or second animated crew member. The pilot operates only the timer and gear selector. The approach models attention and confirmation during a fault. The existing controller retains the flight path. There is no corresponding Boeing rig.
