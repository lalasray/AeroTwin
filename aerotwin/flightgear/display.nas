# AeroTwin experiment only. This block runs inside the PFD update.
# The modifying input is a compiled constant profile, never arbitrary model text.
var atPath = "/sim/aerotwin/";
var atNow = int(getprop("/sim/time/elapsed-sec") * 1000);
var atSide = me.number == 0 ? "left" : "right";
var atRaw = me.ind_spd;
var atEpoch = getprop(atPath ~ "epoch");
if (atEpoch == nil and getprop(atPath ~ "right-ms") != nil and
    getprop(atPath ~ "left-ms") != nil and getprop("/velocities/groundspeed-kt") >= 5) {
    atEpoch = atNow;
    setprop(atPath ~ "epoch", atEpoch);
}
var atTime = atEpoch == nil ? -20000 : atNow - atEpoch;
if (me.number == 0 and atTime >= @A@ and atTime < @D@) {
    var atFraction = 1;
    if (atTime < @B@) atFraction = (atTime - @A@) / (@B@ - @A@);
    if (atTime >= @C@) atFraction = (@D@ - atTime) / (@D@ - @C@);
    me.ind_spd = atRaw + @PEAK@ * 3600 / 1852 * atFraction;
}
setprop(atPath ~ atSide ~ "-ms", atNow);
setprop(atPath ~ atSide ~ "-raw", atRaw);
setprop(atPath ~ atSide ~ "-shown", me.ind_spd);
setprop(atPath ~ "gs", getprop("/velocities/groundspeed-kt"));
setprop(atPath ~ "agl", getprop("/position/altitude-agl-ft"));
setprop(atPath ~ "lat", getprop("/position/latitude-deg"));
setprop(atPath ~ "lon", getprop("/position/longitude-deg"));
setprop(atPath ~ "roll", getprop("/orientation/roll-deg"));
setprop(atPath ~ "pitch", getprop("/orientation/pitch-deg"));
setprop(atPath ~ "wow", getprop("/gear/gear[1]/wow") ? 1 : 0);
setprop(atPath ~ "now", atNow);
