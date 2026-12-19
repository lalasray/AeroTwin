"""Experimental secondary instruments driven by FlightGear state.

All gains are design choices for synthetic experiments, in the indicated units.
The scalar response is a first-order filter of the selected fault envelope.
No user strings are compiled as code.
"""

# Units, clean reference, affected response, time constant in seconds.
MODELS = {
    "Mode annunciation lag": ("mode index", "t>=@A@?1:0", "t>=@A@+@DELAY@?1:0", 0),
    "Map refresh interruption": ("s since update", "0", "holdAge", 0),
    "Cabin altitude excursion": ("ft", "alt*0.24", "ref+1800*state", 3),
    "Oxygen pressure indication loss": (
        "psi",
        "1800*(temp+273.15)/293.15",
        "ref*(1-state)",
        0.45,
    ),
    "Outflow position discrepancy": ("fraction", "0.5+0.2*u", "0.5+0.2*filtered", 2),
    "Cabin rate oscillation": (
        "ft/min",
        "vz*60*0.24",
        "ref+900*state*math.sin(t/650)",
        0.6,
    ),
    "Cargo detector alert": ("alarm", "0", "state>0.08?1:0", 0.5),
    "Avionics bay temperature rise": ("degC", "temp+32", "ref+55*state", 4),
    "Ventilation contamination cue": (
        "relative particle density",
        "density",
        "ref*(1+8*state)",
        2,
    ),
    "Engine fire loop discrepancy": ("alarm", "0", "state*(1+n1/100)>0.1?1:0", 0.4),
    "AC bus voltage sag": ("V", "115", "ref*(1-state*0.35)", 0.12),
    "Battery temperature rise": ("degC", "temp+6", "ref+60*state", 6),
    "Generator frequency drift": ("Hz", "400", "ref+25*state", 2),
    "DC distribution interruption": ("V", "28", "state>0.09?0:ref", 0.05),
    "Trim response lag": ("fraction", "trim+0.08*u", "trim+0.08*filtered", 1.5),
    "Engine vibration increase": (
        "mm/s RMS",
        "0.3+n1*0.01",
        "ref+(4+n1*0.1)*state",
        0.3,
    ),
    "Circuit pressure decay": ("psi", "3000", "ref*(1-0.85*state)", 2.4),
    "Reservoir level mismatch": ("fraction", "0.85", "ref-0.38*state", 1.8),
    "Pump thermal indication": ("degC", "temp+50", "ref+65*state", 5),
    "Pressure switch chatter": (
        "switch",
        "0",
        "state>0.05 and math.sin(t/80)>0?1:0",
        0.1,
    ),
    "Gear indication delay": ("test lamp", "t>=@A@?1:0", "t>=@A@+@DELAY@?1:0", 0),
    "Brake heat asymmetry": (
        "degC",
        "temp+brake*speed",
        "ref+state*(45+speed*brake)",
        4,
    ),
    "Feed pressure dip": ("psi", "25+0.1*n1", "ref*(1-state*0.75)", 0.25),
    "Probe obstruction after parking": ("kt", "ias", "ias+state*(slowSpeed-ias)", 0.1),
    "Lateral tracking excursion": ("m", "0", "state*(1+speed*0.14)", 1.5),
    "Touchdown load excursion": (
        "g",
        "1",
        "ref+state*(0.8+math.abs(vz)*0.03)*pulse",
        0.08,
    ),
    "Tail clearance excursion": (
        "m",
        "agl-@ARM@*math.sin(pitch*0.017453293)",
        "ref-state*2.5",
        0.6,
    ),
    "Debris contact cue": (
        "wheel vibration mm/s RMS",
        "speed*0.02",
        "ref+state*(2+speed*0.12)*pulse",
        0.1,
    ),
    "Windscreen anomaly": ("transmittance", "0.92", "ref*(1-0.85*state)", 0.3),
    "Door sensor disagreement": ("latch", "1", "state>0.1?0:1", 0.1),
    "Panel vibration": ("mm/s RMS", "0.2+speed*0.002", "ref+state*(1+speed*0.05)", 0.4),
    "Wing load imbalance": (
        "relative bending load",
        "density*speed*speed/5000",
        "ref+state*(0.1+ref*0.35)",
        0.5,
    ),
}
# Local model, lateral velocity (m/s), offset at closest approach (m), airborne.
BIRDS = "Models/Effects/Birds/birdswarm.ac"
OBJECTS = {
    "Bird group crossing": (BIRDS, 14, 28, True),
    "Possible bird contact": (BIRDS, 11, 2, True),
    "Animal near pavement": ("Models/Fauna/sheep.ac", -2, 24, False),
    "Ground equipment proximity": (
        "Models/Airport/Pushback/medpushback-gen.ac",
        0,
        23,
        False,
    ),
}


def specification(key):
    if key in OBJECTS:
        return {"kind": "scene model", "path": OBJECTS[key][0], "unit": "m"}
    if key in MODELS:
        return {
            "kind": "instrument model",
            "path": key,
            "unit": MODELS[key][0],
            "lag_s": MODELS[key][3],
        }
    return None


def compile_effect(v):
    key = v["profile"]
    if key in OBJECTS:
        path, velocity, offset, flying = OBJECTS[key]
        # Ground vehicles need to pass the cockpit as well as the pose origin.
        lead = (30 if v["aircraft"] == "777-300ER" else 16) if not flying else 0
        return f"""
        if(t>=@A@) {{
            var own=geo.Coord.new().set_latlon(getprop("/position/latitude-deg"),getprop("/position/longitude-deg"));
            var altitude=getprop("/position/altitude-ft");
            if(anchor==nil){{
                var eta=(@B@-@A@)/1000;
                var distance={lead}+eta*getprop("/velocities/groundspeed-kt")*0.51444444;
                anchor=geo.Coord.new().set_latlon(own.lat(),own.lon()).apply_course_distance(@HDG@,distance);
                objHeight={"altitude+eta*getprop('/velocities/vertical-speed-fps')" if flying else "altitude-getprop('/position/altitude-agl-ft')"};
            }}
            var lateral={offset}+({velocity})*(t-@B@)/1000;
            var obj=geo.Coord.new().set_latlon(anchor.lat(),anchor.lon()).apply_course_distance(@HDG@+90,lateral);
            at("object-lat",obj.lat()); at("object-lon",obj.lon()); at("object-alt-ft",objHeight);
            at("object-heading",@HDG@+90);
            if(!registered){{
                var args=props.Node.new({{
                    "path":"{path}", "latitude-deg-prop":base~"object-lat",
                    "longitude-deg-prop":base~"object-lon", "elevation-ft-prop":base~"object-alt-ft",
                    "heading-deg-prop":base~"object-heading"
                }});
                fgcommand("add-model",args);
                var prop=args.getNode("property");
                if(prop!=nil and props.globals.getNode(prop.getValue())!=nil)registered=1;
                at("object-registered",registered);
            }}
            var horizontal=own.distance_to(obj);
            var vertical=(altitude-objHeight)*0.3048;
            at("channel-value",math.sqrt(horizontal*horizontal+vertical*vertical));
            at("channel-valid",registered);
        }}
        """
    _, reference, response, tau = MODELS[key]
    delay = 400 + v["strength"] * 450
    arm = 30 if v["aircraft"] == "777-300ER" else 15
    return f"""
        var dt=math.max(0.001,(t-prevTime)/1000);
        prevTime=t;
        filtered+=(u-filtered)*dt/(dt+{tau});
        var state=filtered*@STRENGTH@/5;
        var temp=getprop("/environment/temperature-degc");
        var alt=getprop("/position/altitude-ft");
        var agl=getprop("/position/altitude-agl-ft")*0.3048;
        var vz=getprop("/velocities/vertical-speed-fps");
        var pitch=getprop("/orientation/pitch-deg");
        var speed=getprop("/velocities/groundspeed-kt")*0.51444444;
        var ias=getprop("/velocities/airspeed-kt");
        var density=getprop("/environment/pressure-inhg")*3386.389/(287.05*(temp+273.15));
        var trim=getprop("/controls/flight/elevator-trim");
        var brake=getprop("/controls/gear/brake-left");
        var n1=getprop("/engines/engine/n1");
        if(slowSpeed==nil or u<=0)slowSpeed=ias;
        slowSpeed+=(ias-slowSpeed)*dt/(dt+3);
        holdAge=u>0.15?holdAge+dt:0;
        var delta=(t-@B@)/450;
        var pulse=1/(1+delta*delta);
        var ref={reference};
        var reading={response};
        if(ref!=nil and reading!=nil){{
            at("channel-source",ref); at("channel-value",reading); at("channel-valid",1);
        }}
    """.replace("@DELAY@", str(delay)).replace("@ARM@", str(arm))
