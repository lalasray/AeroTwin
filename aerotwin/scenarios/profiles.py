"""Fictional observation windows. Each row describes a cue and a second signal to inspect."""

from typing import NamedTuple


class Profile(NamedTuple):
    name: str
    phases: str
    cue: str
    comparison: str
    adapter: str = ""
    constraint: str = ""


# Ground, departure, cruise, descent, approach and landing. These are design
# constraints for synthetic cases, not conclusions about the linked reports.
PHASES = dict(
    zip(
        "GDCXAL",
        ("ground", "departure", "cruise", "descent", "approach", "landing"),
        strict=True,
    )
)
# Alternative secondary observations are hypotheses. They never drive the aircraft.
SECONDARY = {
    "Air data": (
        "A second sensor reports a validity change",
        "The standby indication stays stable",
        "The data quality flag toggles",
    ),
    "Attitude and navigation": (
        "A position quality flag changes",
        "The map overlay lags behind",
        "The independent reference remains stable",
    ),
    "Displays and automation": (
        "The standby display keeps updating",
        "A symbol disappears from the other display",
        "A display source flag changes",
    ),
    "Pressure and oxygen": (
        "A cabin pressure advisory appears",
        "The independent pressure trend remains steady",
        "A system status indicator changes",
    ),
    "Smoke and fire": (
        "A second detector changes state",
        "The temperature trend remains flat",
        "A ventilation status indication changes",
    ),
    "Electrical": (
        "A second bus registers a transient",
        "A display restarts",
        "The backup supply stays stable",
    ),
    "Flight controls": (
        "An actuator status flag changes",
        "The second position sensor remains steady",
        "A surface monitor reports a mismatch",
    ),
    "Propulsion": (
        "An engine status message appears",
        "The opposite engine trend remains steady",
        "A fuel flow fluctuation appears",
    ),
    "Hydraulics": (
        "A pump status message appears",
        "A neighboring circuit stays steady",
        "A second pressure indication changes",
    ),
    "Gear and braking": (
        "The ground contact flag changes",
        "A wheel status message appears",
        "The second sensor reports no change",
    ),
    "Fuel": (
        "A supply status flag changes",
        "The totalizer continues its prior trend",
        "A second quantity reading fluctuates",
    ),
    "Weather": (
        "The wind estimate changes",
        "The horizon becomes harder to distinguish",
        "An acceleration transient appears",
    ),
    "Wildlife": (
        "A second exterior camera shows movement",
        "The acoustic channel registers a short pulse",
        "The vibration monitor remains quiet",
    ),
    "Runway events": (
        "An exterior camera shows a lateral change",
        "The track monitor issues a cue",
        "The ground speed trend changes",
    ),
    "Traffic and separation": (
        "A second target label appears",
        "The bearing trend reverses",
        "A traffic display symbol changes",
    ),
    "Contact and collision": (
        "An exterior camera records a clearance change",
        "A vibration pulse appears",
        "The proximity monitor changes state",
    ),
    "Structure": (
        "A vibration channel changes",
        "The independent strain reading remains steady",
        "A second sensor validity flag changes",
    ),
}
P = Profile
PROFILES = {
    "Air data": (
        P(
            "Sustained speed disagreement",
            "D",
            "The left speed tape rises above its source",
            "Right speed tape and unmodified inputs",
            "split",
        ),
        P(
            "Intermittent speed disagreement",
            "D",
            "Two speed offsets affect a single display",
            "Unaffected display and source speeds",
            "intermittent",
        ),
        P(
            "Pressure altitude mismatch",
            "DCXA",
            "One indicated altitude separates from its peers",
            "Independent altitude channel and static pressure",
        ),
        P(
            "Angle of attack disagreement",
            "DCXA",
            "The angle channels start to diverge",
            "Pitch trend and second angle channel",
        ),
    ),
    "Attitude and navigation": (
        P(
            "Heading drift",
            "DCXA",
            "One heading indication moves off the common trend",
            "Other heading source and track",
        ),
        P(
            "Position jump",
            "DCXA",
            "The map position shifts relative to the inertial track",
            "Independent position estimate",
        ),
        P(
            "Roll indication mismatch",
            "DCXA",
            "The bank indications separate",
            "Roll rate and second attitude display",
        ),
        P(
            "Satellite reception loss",
            "GDCXA",
            "Navigation quality begins to degrade",
            "Inertial position and receiver status",
        ),
    ),
    "Displays and automation": (
        P(
            "Speed readout outage",
            "D",
            "One speed value disappears twice",
            "Continuously updating opposite readout",
            "outage",
        ),
        P(
            "Mode annunciation lag",
            "DCXA",
            "The displayed mode trails a simulated mode transition",
            "Mode state and annunciator timestamp",
        ),
        P(
            "Flight director disagreement",
            "DCXA",
            "The two guidance cues diverge",
            "Paired flight director outputs",
        ),
        P(
            "Map refresh interruption",
            "GDCXA",
            "One navigation display stops updating normally",
            "Map update age and independent display",
        ),
    ),
    "Pressure and oxygen": (
        P(
            "Cabin altitude excursion",
            "DCX",
            "Cabin altitude departs from the scheduled trend",
            "Pressure differential and aircraft altitude",
        ),
        P(
            "Oxygen pressure indication loss",
            "GDCXA",
            "The supply pressure indication becomes unreliable",
            "Sensor validity and supply indication",
        ),
        P(
            "Outflow position discrepancy",
            "DCX",
            "The indicated valve motion lags the command",
            "Cabin rate and command feedback",
        ),
        P(
            "Cabin rate oscillation",
            "DCX",
            "The cabin rate varies unexpectedly",
            "Cabin altitude and differential pressure",
        ),
    ),
    "Smoke and fire": (
        P(
            "Cargo detector alert",
            "GDCXA",
            "A cargo detection channel indicates smoke",
            "Second detector and compartment temperature",
        ),
        P(
            "Avionics bay temperature rise",
            "GDCXA",
            "A cooling temperature indication trends high",
            "Cooling flow and electrical load",
        ),
        P(
            "Ventilation contamination cue",
            "GDCXA",
            "A synthetic air quality sensor registers a change",
            "Ventilation source and second air quality channel",
        ),
        P(
            "Engine fire loop discrepancy",
            "GDCXA",
            "One detection loop changes state",
            "Other loop and nacelle temperature",
        ),
    ),
    "Electrical": (
        P(
            "AC bus voltage sag",
            "GDCXA",
            "Bus voltage drops below its prior trend",
            "Generator load and frequency",
        ),
        P(
            "Battery temperature rise",
            "GDCXA",
            "The battery thermal reading trends upward",
            "Charging current and neighboring temperature",
        ),
        P(
            "Generator frequency drift",
            "DCXA",
            "One frequency indication drifts",
            "Other generator and bus voltage",
        ),
        P(
            "DC distribution interruption",
            "GDCXA",
            "A branch supply indication changes state",
            "Upstream voltage and downstream device availability",
        ),
    ),
    "Flight controls": (
        P(
            "Flap position disagreement",
            "DAL",
            "The two flap position signals disagree",
            "Command history and paired feedback",
        ),
        P(
            "Spoiler indication mismatch",
            "XAL",
            "Spoiler position feedback deviates from demand",
            "Panel feedback and roll response",
        ),
        P(
            "Trim response lag",
            "DCXA",
            "Trim feedback trails a trim demand",
            "Position trend and pitch response",
        ),
        P(
            "Rudder feedback bias",
            "DCXAL",
            "One rudder feedback channel shows an offset",
            "Second channel and yaw rate",
        ),
    ),
    "Propulsion": (
        P(
            "Fan speed asymmetry",
            "DCXAL",
            "Fan speed trends separate between engines",
            "Thrust demand and paired engine history",
        ),
        P(
            "Exhaust temperature excursion",
            "GDCXA",
            "One exhaust temperature rises unexpectedly",
            "Fuel flow and shaft speed",
        ),
        P(
            "Engine vibration increase",
            "DCXA",
            "Vibration amplitude rises on one engine",
            "Rotor speeds and opposite engine",
        ),
        P(
            "Oil pressure anomaly",
            "GDCXA",
            "An oil pressure indication drops",
            "Oil temperature and quantity",
        ),
    ),
    "Hydraulics": (
        P(
            "Circuit pressure decay",
            "GDCXAL",
            "One hydraulic pressure trends low",
            "Reservoir quantity and pump state",
        ),
        P(
            "Reservoir level mismatch",
            "GDCXA",
            "Quantity indications become inconsistent",
            "Pressure and actuator activity",
        ),
        P(
            "Pump thermal indication",
            "GDCXA",
            "A pump temperature channel trends high",
            "Circuit temperature and pump load",
        ),
        P(
            "Pressure switch chatter",
            "GDCXAL",
            "A low pressure discrete changes state repeatedly",
            "Continuous pressure reading",
        ),
    ),
    "Gear and braking": (
        P(
            "Gear indication delay",
            "DA",
            "A position light lags the other indications",
            "Leg position and door state",
        ),
        P(
            "Brake heat asymmetry",
            "GL",
            "Wheel temperatures separate across an axle",
            "Brake pressure and wheel speeds",
        ),
        P(
            "Wheel speed dropout",
            "GDL",
            "A wheel speed signal becomes intermittent",
            "Adjacent wheel and ground speed",
        ),
        P(
            "Steering feedback offset",
            "GL",
            "Steering position differs from demand",
            "Heading change and steering angle",
        ),
    ),
    "Fuel": (
        P(
            "Tank imbalance indication",
            "DCXA",
            "The difference between tank readings grows",
            "Consumption estimate and paired tank quantities",
        ),
        P(
            "Fuel flow disagreement",
            "DCXA",
            "Flow readings and quantity trend disagree",
            "Integrated fuel flow and indicated mass change",
        ),
        P(
            "Feed pressure dip",
            "GDCXA",
            "A feed pressure signal trends low",
            "Pump indication and downstream flow",
        ),
        P(
            "Quantity sensor discontinuity",
            "GDCXA",
            "The indicated fuel mass shifts abruptly",
            "Totalizer and individual tank measurements",
        ),
    ),
    "Weather": (
        P(
            "Reduced visibility",
            "GDAL",
            "Contrast between distant scene features decreases",
            "Visibility estimate and horizon contrast",
            constraint="haze",
        ),
        P(
            "Headwind variation",
            "DXAL",
            "Along-track wind deviates from the initial condition",
            "Ground speed and indicated airspeed",
            constraint="wind",
        ),
        P(
            "Turbulence encounter",
            "DCXA",
            "Short vertical acceleration excursions appear",
            "Vertical speed and pitch rate",
            constraint="gusts",
        ),
        P(
            "Rain band",
            "GDAL",
            "Precipitation intensity rises within the scene",
            "Visibility and precipitation channels",
            constraint="rain",
        ),
    ),
    "Wildlife": (
        P(
            "Bird group crossing",
            "DAL",
            "A group enters the exterior field of view",
            "Second exterior view and track geometry",
        ),
        P(
            "Possible bird contact",
            "DAL",
            "A brief exterior contact cue precedes a vibration change",
            "Engine vibration and exterior video",
        ),
        P(
            "Animal near pavement",
            "GDL",
            "A moving object is detected near the pavement edge",
            "Ground view and object track",
        ),
        P(
            "Probe obstruction after parking",
            "D",
            "A speed channel responds slowly after a synthetic insect obstruction",
            "Other air data channels and independent speed trend",
        ),
    ),
    "Runway events": (
        P(
            "Runway occupancy conflict",
            "DAL",
            "An additional aircraft track overlaps the runway area",
            "Traffic track and runway occupancy flag",
            constraint="traffic",
        ),
        P(
            "Lateral tracking excursion",
            "DL",
            "The centerline offset increases",
            "Heading, ground track and runway geometry",
        ),
        P(
            "Uneven braking response",
            "L",
            "A lateral acceleration cue appears during deceleration",
            "Paired wheel speeds and yaw rate",
        ),
        P(
            "Touchdown load excursion",
            "L",
            "A touchdown acceleration peak initiates a load alert",
            "Vertical rate and gear compression",
        ),
    ),
    "Traffic and separation": (
        P(
            "Converging tracks",
            "DCXA",
            "The projected spacing between two tracks decreases",
            "Relative bearing and range history",
            constraint="traffic",
        ),
        P(
            "Altitude report discrepancy",
            "DCXA",
            "A traffic altitude tag departs from its earlier trend",
            "Relative altitude and independent track estimate",
            constraint="traffic",
        ),
        P(
            "Traffic track dropout",
            "DCXA",
            "One tracked target becomes intermittent",
            "Track age and last valid position",
            constraint="traffic",
        ),
        P(
            "Parallel approach proximity",
            "A",
            "An adjacent track moves closer to the approach corridor",
            "Track spacing and closure trend",
            constraint="parallel",
        ),
    ),
    "Contact and collision": (
        P(
            "Wingtip clearance alert",
            "G",
            "Lateral clearance to an adjacent aircraft decreases",
            "Exterior view and wingtip separation",
            constraint="traffic",
        ),
        P(
            "Ground equipment proximity",
            "G",
            "The clearance estimate to parked equipment narrows",
            "Ground camera and relative position",
        ),
        P(
            "Tail clearance excursion",
            "DL",
            "The modeled tail clearance falls near the surface",
            "Pitch trend and gear compression",
        ),
        P(
            "Debris contact cue",
            "GDL",
            "A surface impact cue precedes an abnormal wheel vibration",
            "Ground view and wheel speed",
        ),
    ),
    "Structure": (
        P(
            "Windscreen anomaly",
            "DCXA",
            "A local area of the windscreen loses clarity",
            "Independent exterior view and heating indication",
        ),
        P(
            "Door sensor disagreement",
            "GDCXA",
            "Door position and latch indications disagree",
            "Pressure differential and second sensor",
        ),
        P(
            "Panel vibration",
            "DCXA",
            "A localized structural vibration signal increases",
            "Nearby accelerometer and engine vibration",
        ),
        P(
            "Wing load imbalance",
            "DCXA",
            "Wing strain measurements diverge",
            "Bank angle and paired load measurements",
        ),
    ),
}
