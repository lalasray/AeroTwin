# Flight deck local metres. X aft, Y right, Z up. Angles in degrees.
var pmRad = 0.0174532925199433;
var pmClamp = func(x) {return math.max(0,math.min(1,x));};
var pmEase = func(x) {
    var r=pmClamp(x);
    return r*r*r*(10+r*(-15+6*r));
};
var pmAdd = func(a,b) {return [a[0]+b[0],a[1]+b[1],a[2]+b[2]];};
var pmMul = func(a,k) {return [a[0]*k,a[1]*k,a[2]*k];};
var pmDiff = func(a,b) {return pmAdd(a,pmMul(b,-1));};
var pmDot = func(a,b) {return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];};
var pmLen = func(a) {return math.sqrt(pmDot(a,a));};
var crewPrefix="pm-";
var pmPart = func(key,xyz,pitch,yaw) {
    var path=crewPrefix~key~"-";
    at(path~"x",xyz[0]); at(path~"y",xyz[1]); at(path~"z",xyz[2]);
    at(path~"pitch",pitch); at(path~(key=="body"?"roll":"yaw"),yaw);
};
var pmBone = func(key,start,end) {
    var d=pmDiff(end,start);
    pmPart(key,start,math.atan2(d[2],math.sqrt(d[0]*d[0]+d[1]*d[1]))/pmRad,
        math.atan2(d[1],-d[0])/pmRad);
};
# Analytic shoulder-elbow-wrist chain, elbow pole points outward and down.
var pmArm = func(key,sign,shoulder,target,pitch,yaw) {
    var arm=0.323; var fore=0.265;
    var d=pmDiff(target,shoulder);
    var length=math.max(0.001,pmLen(d));
    var axis=pmMul(d,1/length);
    var span=math.max(0.065,math.min(arm+fore-0.002,length));
    var wrist=pmAdd(shoulder,pmMul(axis,span));
    var pole=[0.65,sign*0.42,-1];
    var normal=pmDiff(pole,pmMul(axis,pmDot(axis,pole)));
    var along=(span*span+arm*arm-fore*fore)/(2*span);
    var elbow=pmAdd(pmAdd(shoulder,pmMul(axis,along)),
        pmMul(normal,math.sqrt(arm*arm-along*along)/math.max(pmLen(normal),0.0001)));
    pmBone(key~"u",shoulder,elbow);
    pmBone(key~"f",elbow,wrist);
    pmPart(key~"h",wrist,pitch,yaw);
    return pmLen(pmDiff(wrist,target));
};
var pmPose = func(now,yaw,pitch,focus,chrono,lever,handle,captain=0,startle=0,stick=0,roll=0,thrust=0) {
    crewPrefix=captain?"pf-":"pm-";
    var breathe=math.sin(now*(captain?0.00158:0.00174)+(captain?1.5:0));
    var tilt=(captain?-13:-5)-13*chrono-36*lever-4*focus+0.38*breathe+4*startle;
    var bank=(captain?-4:1)+10*lever+3*chrono+(captain?-2:2)*focus;
    var c=math.cos(tilt*pmRad); var s=math.sin(tilt*pmRad);
    var cb=math.cos(bank*pmRad); var sb=math.sin(bank*pmRad);
    var hip=[0.29,captain?-0.525:0.525,0.061];
    var joint=func(x,y,z){
        var h=-s*x+c*z;
        return pmAdd(hip,[c*x+s*z,cb*y-sb*h,sb*y+cb*h]);
    };
    pmPart("body",hip,tilt,bank);
    pmPart("head",joint(0.056,0,0.52),pitch+0.45*breathe,yaw);
    var l=joint(0.055,-0.174,0.437);
    var r=joint(0.055,0.174,0.437);
    if(captain and pmBoeing){
        # Approximate grip positions on the fixed, centred 777 yoke.
        var a=pmArm("l",-1,l,[-0.145,-0.693,0.310],6,0);
        var b=pmArm("r",1,r,[-0.145,-0.385,0.310],6,0);
        at("pf-left-error-m",a); at("pf-right-error-m",b);
        return math.max(a,b);
    }
    if(captain){
        var a=pmArm("l",-1,l,[-0.123-0.060*stick,-0.841+0.048*roll,0.15],-6,-7);
        var b=pmArm("r",1,r,[0.062-0.104*thrust,-0.074,0.114+0.035*thrust],-19,22);
        at("pf-left-error-m",a); at("pf-right-error-m",b);
        return math.max(a,b);
    }
    var rest=[0.048+0.022*startle,0.393,0.135+0.012*startle];
    # Hand centre at the gear grip, extended fingers at the chronometer button.
    var grip=[-0.395,0.173,0.102+0.060*handle];
    var wrist=pmAdd(rest,pmAdd(pmMul(pmDiff([-0.225,0.318,0.469],rest),chrono),
        pmMul(pmDiff(grip,rest),lever)));
    wrist[2]+=0.115*4*lever*(1-lever)+0.043*4*chrono*(1-chrono);
    var error=pmArm("l",-1,l,wrist,-15+20*chrono,9-12*chrono-27*lever);
    pmArm("r",1,r,[0.068-0.053*lever+0.012*startle,0.678,0.141+0.009*startle],-18,-5);
    at("pm-ik-error-m",error);
    at("pm-chrono-reach",chrono); at("pm-gear-reach",lever);
    return error;
};
