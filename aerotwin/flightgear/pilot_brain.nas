# Independent attention and reaction state per seat. No plan, event labels, raw speeds or failure times are inputs.
# Target IDs: 0 forward, 1 own PFD, 2 opposite PFD, 3 centre, 4 chrono, 5 gear, 6 detected traffic.
var makePilot=func(captain,seed) {
    var pmSeed=seed;
    var prefix=captain?"pf-":"pm-";
    var own=base~(captain?"left-":"right-");
    var other=base~(captain?"right-":"left-");
    var write=func(key,value){at(prefix~key,value);};
    var reaction=-10000;
    var intensity=0;
    var alerted=0;
    var cueTime=-10000;
    var lastBlink=-10000;
    var nextBlink=1800+math.mod(seed,2900);
    var thrust=0;
    var pmRand=func{
        pmSeed=math.mod(pmSeed*16807,2147483647);
        return pmSeed/2147483647;
    };
    var pmAim=[[1,1], [1,-17], [-39,-12], [-22,-12], [-15,-5], [-23,-29], [0,0]];
    var noticed=nil;
    var tracking=0;
    var trafficIdx=0;
    var pmGround=captain?[0,0,1,0,0,0,1]:[0,1,0,3,1,0,1];
    var pmClimb=captain?[0,1,0,1,3,1,0,1,2]:[1,2,1,0,1,3,1,2,0];
    var pmChecking=captain?[1,2,1,0,1,2,1,0]:[1,2,1,3,2,1,0];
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
        # A crew cue can redirect the captain's scan, but cannot establish evidence.
        if(captain){
            if(getprop(base~"pm-state")==2 and !alerted){
                cueTime=now; alerted=1;
            }
            if(getprop(base~"pm-state")==0)alerted=0;
            if(alerted==1 and now-cueTime>=480){
                alerted=2;
                if(pmMode==0){pmNext=now;pmIdx=0;}
            }
        }
        # Only the live controller's detected track can direct an outside search.
        # Runway frame is forward, left, up. Use the primary track as heading.
        var actor=getprop(base~"conflict-actor");
        var available=0;
        if(actor!=nil and getprop(base~"agent0-detected")!=nil and getprop(base~"agent0-detected")>=0){
            var key=base~"agent"~actor~"-";
            var dx=getprop(key~"0")-getprop(base~"agent0-0");
            var dy=getprop(key~"1")-getprop(base~"agent0-1");
            var dz=getprop(key~"2")-getprop(base~"agent0-2");
            var vx=getprop(base~"agent0-3");
            var vy=getprop(base~"agent0-4");
            # Rotate the full line of sight into the deck frame before
            # computing angles. Live encounters set roll to zero.
            var speed=math.max(math.sqrt(vx*vx+vy*vy),0.001);
            var along=(dx*vx+dy*vy)/speed;
            var rightward=(dx*vy-dy*vx)/speed;
            var pitch=getprop("/orientation/pitch-deg")*pmRad;
            var forward=along*math.cos(pitch)+dz*math.sin(pitch);
            var up=dz*math.cos(pitch)-along*math.sin(pitch);
            var range=math.sqrt(forward*forward+rightward*rightward);
            var bearing=math.atan2(rightward,forward)/pmRad;
            var elevation=math.atan2(up,range)/pmRad;
            write("traffic-forward",forward);
            write("traffic-right",rightward);
            write("traffic-up",up);
            if(noticed==nil)noticed=now+(captain?390:215)+pmRand()*160;
            if(now>=noticed and math.abs(bearing)<82 and math.abs(elevation)<35 and range>1 and speed>0.01){
                available=1;
                pmAim[6]=[(captain?-1:1)*bearing*0.78,elevation*0.75];
                write("traffic-yaw",bearing);
                write("traffic-pitch",elevation);
                if(!tracking){
                    if(!trafficIdx){reaction=now;intensity=0.65+pmRand()*0.25;}
                    pmNext=now;
                }
            }
        }
        if(tracking and !available){pmNext=now;pmIdx=0;}
        tracking=available;
        write("traffic",tracking?actor:0);
        var since=now-reaction;
        var reflex=intensity*pmEase((since-95)/135)*(1-pmEase((since-255)/470));
        var freeze=since<330 and intensity>0;
        if(now>=nextBlink or (since>=110 and since<200 and lastBlink<reaction and intensity>0.5)){
            lastBlink=now; nextBlink=now+2850+4100*pmRand();
        }
        var blink=now-lastBlink<115;

        # Direct attention first, then reach. Grip before moving any control.
        if(pmNative and !captain and pmReach==0){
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
        } elsif(tracking and now>=pmNext and !freeze){
            var search=captain?[6,1,0,6,1]:[6,3,6,1];
            var id=search[math.mod(trafficIdx,size(search))];
            trafficIdx+=1;
            pmChangeLook(now,id);
            pmNext=now+(id==6?1230:675)+pmRand()*370;
        } elsif(!tracking and now>=pmNext and !freeze){
            var cycle=(pmMode or (alerted==2 and now-cueTime<5000))?pmChecking:(agl>40?pmClimb:pmGround);
            var id=cycle[math.mod(pmIdx,size(cycle))];
            pmIdx+=1;
            pmChangeLook(now,id);
            pmNext=now+(pmMode?575:775)+pmRand()*(pmMode?250:435);
        }
        var mix=pmEase((now-pmLookTime)/pmDuration);
        pmYaw=pmFrom[0]+mix*(pmAim[pmLook][0]-pmFrom[0]);
        pmPitch=pmFrom[1]+mix*(pmAim[pmLook][1]-pmFrom[1]);
        pmFocus+=(((pmMode or tracking)?1:0)-pmFocus)*dt/(260+dt);
        var stick=0;var roll=0;
        if(captain and pmNative){
            var value=getprop("/controls/flight/elevator");
            if(value!=nil)stick=value;
            value=getprop("/controls/flight/aileron");
            if(value!=nil)roll=value;
            value=getprop("/controls/engines/engine/throttle");
            if(value!=nil)thrust+=(value-thrust)*dt/(235+dt);
            write("stick-pitch",stick);write("stick-roll",roll);write("thrust",thrust);
        }
        var err=pmPose(now,(captain?-1:1)*pmYaw,pmPitch-7*reflex,pmFocus,chrono,gear,handle,captain,reflex,stick,roll,thrust);
        write("blink",blink?1:0); write("startle",reflex); write("focus",pmFocus);
        write("look-ms",pmLookTime);
        write("crew-cue",alerted);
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
        # A recent look at this pilot's own display is needed to compare to the other side.
        var reading=0;
        var settled=now-pmLookTime>pmDuration+110 and !blink and !freeze;
        if(pmNative and settled and !pmReach and gs>35 and (pmLook==1 or pmLook==2)){
            var right=getprop(own~"ms");
            var left=getprop(other~"ms");
            var goodR=right!=nil and now-right>=0 and now-right<=300;
            var goodL=left!=nil and now-left>=0 and now-left<=300;
            var blankR=getprop(own~"valid")==0;
            var blankL=getprop(other~"valid")==0;
            if(pmLook==1 and goodR){
                pmLastOwn=now;
                if(blankR)reading=2;
            }
            if(pmLook==2 and goodR and goodL and now-pmLastOwn<1850
                and math.abs(right-left)<150){
                if(blankL or blankR) reading=2;
                else {
                    var difference=math.abs(getprop(own~"shown")-getprop(other~"shown"));
                    if(difference>=6) reading=1;
                    elsif(difference<3) reading=-1;
                }
            }
        }
        if(reading>0){
            pmLastEvidence=now;
            pmGood=0;
            if(pmMode==0 or pmMode==3){
                # A recurrence is less surprising. Keep hands on active controls.
                intensity=(pmMode==3?0.32:0.76)*(0.85+0.3*pmRand());
                reaction=now;
                pmModeChange(now,1);
            }
            elsif(pmMode==1 and now-pmSince>=520)pmModeChange(now,2);
        }
        if(reading==-1 and pmMode and now-pmLastEvidence>450){
            if(pmGood==0)pmGood=now;
            if(pmMode<3)pmModeChange(now,3);
            # After confirmation, require a longer observation window with
            # repeated agreement before relaxing the scan. Any relapse resets it.
            elsif(now-pmSince>(pmConfirmed?10000:1700) and now-pmGood>150)pmModeChange(now,0);
        }
        write("target",pmLook); write("settled",settled?1:0);
        write("task",pmReach); write("state",pmMode); write("evidence",reading);
        if(captain)return;
        at("pm-chrono-press",pmButton==1?1:0);
        at("pm-chrono",getprop(timer));
        at("pm-chrono-sec",getprop("/instrumentation/ndchrono[1]/elapsetime-sec"));
        at("pm-gear-request",gearRequest?1:0);
        at("pm-gear-action",pmSwitched);
        at("pm-gear-down",getprop("/controls/gear/gear-down")?1:0);
        at("pm-gear-pos",getprop("/gear/gear/position-norm"));
    };
    return pmStep;
};
var pmStep=makePilot(0,@PMSEED@);
var pfStep=makePilot(1,1+math.mod(@PMSEED@+104729,2147483646));
var crewStep=func(now){
    pmStep(now);
    pfStep(now);
};
