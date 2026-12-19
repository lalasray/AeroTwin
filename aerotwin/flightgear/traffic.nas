# Background visual objects only, independent of JSBSim and onboard traffic systems.
var atBackground = func(index) {
    var root = "/sim/aerotwin/bg" ~ index ~ "-";
    var start = geo.Coord.new().set_latlon(@LAT@,@LON@);
    var side = index == 0 ? 90 : -90;
    var track = start.apply_course_distance(@HDG@ + side, 3100 + index * 1500);
    var move = func {
        var t = int(getprop("/sim/time/elapsed-sec") * 1000);
        var distance = (t - 92000) * (0.119 + index * 0.008);
        var pos = geo.Coord.new().set_latlon(track.lat(),track.lon()).apply_course_distance(@HDG@, distance);
        setprop(root ~ "lat", pos.lat());
        setprop(root ~ "lon", pos.lon());
        setprop(root ~ "ms", t);
        if (t < 320000) settimer(move,0.1);
    };
    move();
    var args = props.Node.new({
        "path": "AI/Aircraft/A320/A320-default.xml",
        "latitude-deg-prop": root ~ "lat",
        "longitude-deg-prop": root ~ "lon",
        "elevation-m": 1950 + 650 * index,
        "heading-deg": @HDG@,
        "pitch-deg": 0, "roll-deg": 0
    });
    fgcommand("add-model",args);
    var prop = args.getNode("property");
    if (prop != nil and props.globals.getNode(prop.getValue()) != nil)
        setprop(root ~ "registered",1);
};
settimer(func {
    for (var i = 0; i < @COUNT@; i += 1) atBackground(i);
}, 8);
