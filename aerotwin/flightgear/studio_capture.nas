# Studio controls the scene through local, precompiled configuration only.
var base = "/sim/aerotwin/";
var packet = {};
var at = func(k,x) { if (x!=nil) {setprop(base ~ k,x); packet[k]=x;} };
var fastLog=nil;
var publish = func {
    if (fastLog==nil) fastLog=io.open(getprop("/sim/fg-home")~"/Export/@CLOCK@", "w");
    var data=[sprintf("%.6f",systime())];
    foreach(var k; keys(packet)) append(data,k~"="~packet[k]);
    io.write(fastLog,string.join(" ",data)~"\n");
    io.flush(fastLog);
};
var timeMs = func { return int(getprop("/sim/time/elapsed-sec")*1000); };
@PILOTCODE@
var epoch = nil;
var traffic = @ACTORS@;
var frames = @FRAMES@;
var sample = 0;
var airport = geo.Coord.new().set_latlon(@LAT@,@LON@);
var framePos = func(x,y) {
    var c = geo.Coord.new().set_latlon(airport.lat(),airport.lon());
    return c.apply_course_distance(@HDG@ - math.atan2(y,x)*57.2957795, math.sqrt(x*x+y*y));
};
var setPose = func(i,s) {
    var pos=framePos(s[0],s[1]);
    var h=@HDG@+s[3];
    if (i==0) {
        setprop("/position/latitude-deg",pos.lat());
        setprop("/position/longitude-deg",pos.lon());
        setprop("/position/altitude-ft",s[2]/0.3048);
        setprop("/orientation/heading-deg",h);
        setprop("/orientation/pitch-deg",s[4]);
        setprop("/orientation/roll-deg",s[5]);
        setprop("/velocities/airspeed-kt",s[6]/0.51444444);
        setprop("/velocities/groundspeed-kt",s[6]/0.51444444);
        setprop("/velocities/vertical-speed-fps",s[7]/0.3048);
        at("command-lat",pos.lat()); at("command-lon",pos.lon());
    } else {
        var key="traffic"~i~"-";
        at(key~"lat",pos.lat()); at(key~"lon",pos.lon());
        at(key~"alt-ft",s[2]/0.3048); at(key~"heading",h);
    }
};
var registerTraffic = func {
    for(var j=0; j<size(traffic); j+=1) {
        var key="traffic"~(j+1)~"-";
        var args = props.Node.new({
            "path": traffic[j],
            "latitude-deg-prop":base~key~"lat",
            "longitude-deg-prop":base~key~"lon",
            "elevation-ft-prop":base~key~"alt-ft",
            "heading-deg-prop":base~key~"heading"
        });
        fgcommand("add-model",args);
        var prop=args.getNode("property");
        if(prop!=nil and props.globals.getNode(prop.getValue())!=nil) at(key~"registered",1);
    }
};
@LIVECODE@
var move = func(ms) {
    @LIVEUPDATE@
    if(size(frames)==0) return;
    while(sample+2<size(frames) and ms>=frames[sample+1][0]) sample+=1;
    var a=frames[sample]; var b=frames[sample+1];
    var u=math.max(0,math.min(1,(ms-a[0])/(b[0]-a[0])));
    for(var n=1;n<size(a);n+=1) {
        var pose=[];
        for(var j=0;j<8;j+=1) append(pose,a[n][j]+(b[n][j]-a[n][j])*u);
        if(n>1 or !@NATIVE@) setPose(n-1,pose);
    }
};
var prevTime=0; var holdAge=0; var filtered=0; var slowSpeed=nil;
var anchor=nil; var objHeight=nil; var registered=0;
var clockStep = func {
    var now=timeMs();
    if (epoch==nil and getprop(base~"ready")==1 and
            (!@NATIVE@ or getprop("/velocities/groundspeed-kt")>=5)) {
        epoch=now;
        # Let rendering take longer than real time on busy GPUs.
        setprop("/sim/max-simtime-per-frame",1/40);
        at("epoch",epoch);
        move(0);
        registerTraffic();
        if (@AIRBORNE@) controls.gearDown(-1);
    }
    var t=epoch==nil ? -1 : now-epoch;
    if (t>=0) {
        move(t);
        var u=0;
        if(t>=@A@) {
            u=@END@;
            if(t<@D@) {
                u=1;
                if(t<@B@) u=@RISE@;
                if(t>=@C@) u=1-(1-@END@)*(t-@C@)/(@D@-@C@);
                @MODULATE@
            }
        }
        at("cue-level",u*@STRENGTH@);
        at("cue-active",u>0?1:0);
        @EFFECT@
    }
    at("now",now);
    at("lat",getprop("/position/latitude-deg"));
    at("lon",getprop("/position/longitude-deg"));
    at("alt-ft",getprop("/position/altitude-ft"));
    at("roll",getprop("/orientation/roll-deg"));
    at("pitch",getprop("/orientation/pitch-deg"));
    at("heading",getprop("/orientation/heading-deg"));
    at("gs",getprop("/velocities/groundspeed-kt"));
    at("turbulence",getprop("/environment/turbulence/magnitude-norm"));
    if (@NATIVE@) {
        var leftWOW=getprop("/gear/gear[1]/wow");
        var rightWOW=getprop("/gear/gear[2]/wow");
        if (leftWOW!=nil and rightWOW!=nil) at("main-wow",(leftWOW or rightWOW)?1:0);
        at("n1-left",getprop("/engines/engine/n1"));
        at("n1-right",getprop("/engines/engine[1]/n1"));
    }
    at("visibility",getprop("/environment/visibility-m"));
    at("wind-kt",getprop("/environment/wind-speed-kt"));
    at("pressure-inhg",getprop("/environment/pressure-inhg"));
    at("temperature-c",getprop("/environment/temperature-degc"));
    at("agl",getprop("/position/altitude-agl-ft"));
    at("vz-fps",getprop("/velocities/vertical-speed-fps"));
    at("track",getprop("/orientation/track-deg"));
    at("cabin-psi",getprop("/systems/pressurization/cabinpsi"));
    foreach(var side; ["left","right"]) {
        foreach(var k; ["-ms","-raw","-shown","-valid"]) {
            var v=getprop(base~side~k);
            if(v!=nil)packet[side~k]=v;
        }
    }
    @PILOTSTEP@
    publish();
    if (t<@STOP@+12000) settimer(clockStep,0);
};
@START@
settimer(clockStep,1);
