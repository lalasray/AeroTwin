"""Allowlisted simulator effects. Virtual channels never replace native readings."""

from aerotwin.capture import supplemental

# Absolute peak bias at strength 5, in the source property's own units.
# These are experiment settings, not incident estimates or calibration data.
CHANNELS = {
    "Pressure altitude mismatch": ("/position/altitude-ft", 250),
    "Angle of attack disagreement": ("/orientation/alpha-deg", 5),
    "Heading drift": ("/orientation/heading-deg", 8),
    "Position jump": ("/position/latitude-deg", 0.008),
    "Roll indication mismatch": ("/orientation/roll-deg", 6),
    "Flight director disagreement": ("/orientation/pitch-deg", 4),
    "Flap position disagreement": ("/surface-positions/flap-pos-norm", 0.15),
    "Spoiler indication mismatch": ("/surface-positions/speedbrake-pos-norm", 0.12),
    "Rudder feedback bias": ("/surface-positions/rudder-pos-norm", 0.15),
    "Fan speed asymmetry": ("/engines/engine/n1", 10),
    "Exhaust temperature excursion": ("/engines/engine/egt-degf", 90),
    "Oil pressure anomaly": ("/engines/engine/oil-pressure-psi", -10),
    "Steering feedback offset": ("/gear/gear/caster-angle-deg-damped", 5),
    "Tank imbalance indication": ("/consumables/fuel/tank/level-kg", 120),
    "Fuel flow disagreement": ("/engines/engine/fuel-flow-gph", 40),
    "Quantity sensor discontinuity": ("/consumables/fuel/tank/level-kg", -120),
}

# The adapter drives the named model input. The resulting aircraft response
# is observed, never inferred solely from the fault command.
AIRBUS_SWITCHES = {
    "Cargo detector alert": "fire/cargo-fwd-fire",
    "DC distribution interruption": "electrical/dc-1-bus",
    "Circuit pressure decay": "hydraulic/green-leak",
    "Pump thermal indication": "hydraulic/blue-elec-ovht",
    "Feed pressure dip": "fuel/left-tank-pump-1",
}
AIRBUS_CHANNELS = {
    "AC bus voltage sag": ("/systems/electrical/bus/ac-1", -20),
    "Generator frequency drift": ("/systems/electrical/sources/idg-1/output-hertz", 15),
    "Brake heat asymmetry": ("/gear/gear[1]/L1brake-temp-degc", 80),
    "Cabin altitude excursion": ("/systems/pressurization/cabinalt", 1200),
    "Outflow position discrepancy": ("/systems/pressurization/outflowpos", 0.12),
}
DROPOUTS = {
    "Wheel speed dropout": "/gear/gear/rollspeed-ms",
    "Satellite reception loss": "/position/latitude-deg",
}


def specification(v):
    key = v["profile"]
    airbus = v["aircraft"] == "A320-200-CFM"
    if airbus and key in AIRBUS_SWITCHES:
        return {
            "kind": "model switch",
            "path": "/systems/failures/" + AIRBUS_SWITCHES[key],
        }
    if key in DROPOUTS:
        return {"kind": "virtual dropout", "path": DROPOUTS[key]}
    if key in CHANNELS or airbus and key in AIRBUS_CHANNELS:
        path, peak = (CHANNELS | AIRBUS_CHANNELS)[key]
        return {"kind": "virtual bias", "path": path, "peak": peak * v["strength"] / 5}
    return supplemental.specification(key)


def compile_effect(v):
    spec = specification(v)
    if not spec:
        return ""
    if spec["kind"] in ("instrument model", "scene model"):
        return supplemental.compile_effect(v)
    path = spec["path"]
    if spec["kind"] == "model switch":
        return f"""
        if(getprop("{path}")!=nil){{
            setprop("{path}",u>0.25?1:0);
            at("model-switch",getprop("{path}"));
        }}
        """
    valid = "u>0.25?0:1" if spec["kind"] == "virtual dropout" else "1"
    return f"""
        var raw=getprop("{path}");
        if(raw!=nil){{
            at("channel-source",raw);
            at("channel-valid",{valid});
            at("channel-value",raw+u*({spec.get("peak", 0)}));
        }}
        """
