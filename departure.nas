# Deterministic input driver for the pinned FlightGear model only.
# FlightGear/JSBSim owns all motion. Nothing sets position, speed or attitude.
var atBegin = func {
    var t0 = getprop("/sim/time/elapsed-sec");
    var hdg = getprop("/orientation/heading-deg");
    var airborne = 0;
    var gearRequested = 0;
    var limit = func(v,lo,hi) { return math.max(lo, math.min(hi, v)); };
    var control = func {
        var elapsed = getprop("/sim/time/elapsed-sec") - t0;
        var h = getprop("/position/altitude-agl-ft");
        var s = getprop("/velocities/airspeed-kt");
        var p = getprop("/orientation/pitch-deg");
        var r = getprop("/orientation/roll-deg");
        var d = getprop("/orientation/heading-deg") - hdg;
        var q = getprop("/orientation/pitch-rate-degps");
        var yaw = getprop("/orientation/yaw-rate-degps");
        if (h > 28) airborne = 1;
        var thrust = airborne ? limit(0.80 + (188-s)*0.012,0.69,1) : 1;
        var input = s < 150 and !airborne ? 0 : limit((p-12)*0.054+q*0.07,-0.60,0.30);
        setprop("/controls/gear/brake-parking",0);
        setprop("/controls/engines/engine[0]/throttle",thrust);
        setprop("/controls/engines/engine[1]/throttle",thrust);
        setprop("/controls/flight/elevator",input);
        setprop("/controls/flight/aileron",limit(-r*0.05,-0.35,0.35));
        setprop("/controls/flight/rudder",airborne ? 0 : limit(-0.08*d-0.04*yaw,-0.20,0.20));
        if (airborne and h > 90 and !gearRequested) {
            controls.gearDown(-1);
            gearRequested = 1;
        }
        if (elapsed < 135) settimer(control,0.05);
    };
    control();
};
