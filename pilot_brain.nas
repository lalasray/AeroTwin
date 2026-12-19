# Monitoring pilot. No plan, event labels, raw speeds or failure times are inputs.
# Target IDs: 0 forward, 1 own PFD, 2 opposite PFD, 3 centre, 4 chrono, 5 gear.
var pmSeed=@PMSEED@;
var pmRand=func{
    pmSeed=math.mod(pmSeed*16807,2147483647);
    return pmSeed/2147483647;
};
var pmAim=[[1,1], [1,-17], [-39,-12], [-22,-12], [-15,-5], [-23,-29]];
var pmGround=[0,1,0,3,1,0,1];
var pmClimb=[1,2,1,0,1,3,1,2,0];
var pmChecking=[1,2,1,3,2,1,0];
var pmIdx=0;
var pmNext=0;
var pmLook=0;
var pmLookTime=0;
var pmPrev=0;
var pmYaw=0;
var pmPitch=0;
var pmFrom=[0,0];
var pmDuration=250;
var pmReach=0;
var pmStart=0;
var pmButton=0;
var pmSwitched=0;
var pmMode=0;
var pmSince=0;
var pmLastOwn=-10000;
var pmLastEvidence=-10000;
var pmGood=0;
var pmConfirmed=0;
var pmFocus=0;
var pmChangeLook=func(now,id) {
    if(id!=pmLook){
        pmFrom=[pmYaw,pmPitch];
        pmDuration=190+3.4*math.abs(pmYaw-pmAim[id][0])+55*pmRand();
        pmLook=id;
        pmLookTime=now;
    }
};
var pmModeChange=func(now,id) {
    if(id==2)pmConfirmed=1;
    if(id==0)pmConfirmed=0;
    pmSince=now; pmMode=id; pmIdx=0; pmNext=now; pmGood=0;
};
var pmStep=func(now) {
    var dt=math.max(0,math.min(150,now-pmPrev));
    pmPrev=now;
    var agl=getprop("/position/altitude-agl-ft");
    var gs=getprop("/velocities/groundspeed-kt");
    var vz=getprop("/velocities/vertical-speed-fps");
    var down=getprop("/controls/gear/gear-down");
    var timer="/instrumentation/efis[1]/inputs/CHRONO";
    var press="/controls/cockpit/chrono-fo-translate";
    var chrono=0;
    var gear=0;
    var lever=getprop("/controls/cockpit/gear-lever");
    var handle=lever==nil?0:pmClamp(2-lever);
    var gearRequest=getprop(base~"pm-request-gear")==1;

    # Direct attention first, then reach. Grip before moving any control.
    if(pmReach==0){
        if(gearRequest and down and !pmSwitched and agl>90 and vz>0){
            pmReach=2; pmStart=now;
        } elsif(!pmButton and gs>2 and gs<35 and getprop(timer)==0
                 and getprop("/controls/engines/engine/throttle")>0.8){
            pmReach=1; pmStart=now;
        }
    }
    var age=now-pmStart;
    if(pmReach==1){
        chrono=pmEase((age-250)/620)*(1-pmEase((age-1070)/650));
        pmChangeLook(now,age<1110?4:0);
        if(age>=1720){pmReach=0;pmNext=now;}
    } elsif(pmReach==2){
        gear=pmEase((age-320)/790)*(1-pmEase((age-1710)/780));
        pmChangeLook(now,age<1580?5:1);
        if(age>=2490){pmReach=0;pmNext=now;}
    } elsif(now>=pmNext){
        var cycle=pmMode?pmChecking:(agl>40?pmClimb:pmGround);
        var id=cycle[math.mod(pmIdx,size(cycle))];
        pmIdx+=1;
        pmChangeLook(now,id);
        pmNext=now+(pmMode?575:775)+pmRand()*(pmMode?250:435);
    }
    var mix=pmEase((now-pmLookTime)/pmDuration);
    pmYaw=pmFrom[0]+mix*(pmAim[pmLook][0]-pmFrom[0]);
    pmPitch=pmFrom[1]+mix*(pmAim[pmLook][1]-pmFrom[1]);
    pmFocus+=((pmMode?1:0)-pmFocus)*dt/(260+dt);
    var err=pmPose(now,pmYaw,pmPitch,pmFocus,chrono,gear,handle);
    if(chrono>=0.999 and age>=870 and !pmButton and err<0.003 and getprop(timer)==0){
        setprop(press,0.001);
        setprop(timer,1);
        pmButton=1;
    }
    if(pmButton==1 and age>=1050){
        setprop(press,0);
        pmButton=2;
    }
    if(gear>=0.999 and age>=1110 and !pmSwitched and err<0.003
        and gearRequest and down and agl>90 and vz>0){
        controls.gearDown(-1);
        pmSwitched=1;
    }

    # Only inspect fresh, displayed indications after a head movement settles.
    # A recent look at the FO display is needed to compare to the other side.
    var reading=0;
    var settled=now-pmLookTime>pmDuration+110;
    if(settled and !pmReach and gs>35 and (pmLook==1 or pmLook==2)){
        var right=getprop(base~"right-ms");
        var left=getprop(base~"left-ms");
        var goodR=right!=nil and now-right>=0 and now-right<=300;
        var goodL=left!=nil and now-left>=0 and now-left<=300;
        var blankR=getprop(base~"right-valid")==0;
        var blankL=getprop(base~"left-valid")==0;
        if(pmLook==1 and goodR){
            pmLastOwn=now;
            if(blankR)reading=2;
        }
        if(pmLook==2 and goodR and goodL and now-pmLastOwn<1850
            and math.abs(right-left)<150){
            if(blankL or blankR) reading=2;
            else {
                var difference=math.abs(getprop(base~"right-shown")-getprop(base~"left-shown"));
                if(difference>=6) reading=1;
                elsif(difference<3) reading=-1;
            }
        }
    }
    if(reading>0){
        pmLastEvidence=now;
        pmGood=0;
        if(pmMode==0 or pmMode==3)pmModeChange(now,1);
        elsif(pmMode==1 and now-pmSince>=520)pmModeChange(now,2);
    }
    if(reading==-1 and pmMode and now-pmLastEvidence>450){
        if(pmGood==0)pmGood=now;
        if(pmMode<3)pmModeChange(now,3);
        # After confirmation, require a longer observation window with
        # repeated agreement before relaxing the scan. Any relapse resets it.
        elsif(now-pmSince>(pmConfirmed?10000:1700) and now-pmGood>150)pmModeChange(now,0);
    }
    at("pm-target",pmLook); at("pm-settled",settled?1:0);
    at("pm-task",pmReach); at("pm-state",pmMode); at("pm-evidence",reading);
    at("pm-chrono-press",pmButton==1?1:0);
    at("pm-chrono",getprop(timer));
    at("pm-chrono-sec",getprop("/instrumentation/ndchrono[1]/elapsetime-sec"));
    at("pm-gear-request",gearRequest?1:0);
    at("pm-gear-action",pmSwitched);
    at("pm-gear-down",getprop("/controls/gear/gear-down")?1:0);
    at("pm-gear-pos",getprop("/gear/gear/position-norm"));
};
