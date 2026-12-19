# One closed-loop point mass per participant. Input contains initial states only.
# Coordinates along runway, left, up in SI. Fixed steps on the simulator clock.
var models=@MODELS@;
var airborne=@AIRBORNE@;
var rollout=@ROLL@;
var boundary=@BOUNDARY@;
var dt=@STEP@;
var agents=[];
var control=[];
var detected=[];
var current=[];
var future=[];
var nowStep=0;
var nextStep=0;
var stopped=0;
var impact=-1;
var norm=func(x,y){return math.sqrt(x*x+y*y);};
foreach(var m; models) {
    append(current,m.state);
    append(control,0);
    append(detected,-1);
}
var sense = func(i) {
    var m=models[i];
    if(nowStep<m.gap) return 0;
    if(rollout)return 1;
    var s=current[i];
    for(var j=0;j<size(current);j+=1) {
        if(i==j)continue;
        var o=current[j];
        var x=s[0]-o[0]; var y=s[1]-o[1];
        var u=s[3]-o[3]; var v=s[4]-o[4];
        var den=u*u+v*v;
        if(den<=0)continue;
        var tau=-(x*u+y*v)/den;
        if(tau>0 and tau<=15 and norm(x,y)<=@RANGE@ and
           norm(x+u*tau,y+v*tau)<m.r+models[j].r+@WARN@ and
           math.abs(s[2]-o[2]+tau*(s[5]-o[5])+m.bias)<80) {
            if(i==0)at("conflict-actor",j);
            return 1;
        }
    }
    return 0;
};
var integrate = func(i) {
    var m=models[i]; var s=current[i];
    if(detected[i]<0 and sense(i)) detected[i]=nowStep;
    if(detected[i]>=0 and m.delay>=0 and nowStep>=detected[i]+m.delay) control[i]=1;
    var h=dt*0.001;
    var u=s[3];var v=s[4];var w=s[5];
    if(airborne) {
        var demand=control[i]*m.target;
        w+=math.max(-m.acc*h,math.min(m.acc*h,demand-w));
    } else {
        var speed=norm(u,v);
        var end=math.max(0,speed-h*(control[i]?m.acc:(rollout?0.48:0)));
        if(speed>0){u*=end/speed;v*=end/speed;}
        if(rollout){
            v=control[i]?s[4]*0.78:math.min(end*0.03,s[4]+0.13*h);
            u=math.sqrt(math.max(0,end*end-v*v));
        }
    }
    return [s[0]+(s[3]+u)*h/2,s[1]+(s[4]+v)*h/2,s[2]+(s[5]+w)*h/2,u,v,w];
};
var sweep = func(i,j) {
    var r=models[i].r+models[j].r;
    var scale=r/(models[i].vertical+models[j].vertical);
    var a=0;var b=0;var c=-r*r;
    for(var k=0;k<3;k+=1){
        var x=current[i][k]-current[j][k];
        var dx=future[i][k]-future[j][k]-x;
        if(k==2){x*=scale;dx*=scale;}
        a+=dx*dx;b+=x*dx;c+=x*x;
    }
    if(c<=0)return 0;
    if(a<=0 or b>=0 or b*b<a*c)return 2;
    return (-b-math.sqrt(b*b-a*c))/a;
};
var stepTraffic = func {
    future=[];
    var moving=0;
    for(var i=0;i<size(current);i+=1){
        var s=integrate(i);
        if(norm(s[3],s[4])>=0.01)moving=1;
        append(future,s);
    }
    var fraction=1;
    if(rollout and future[0][0]>=boundary){
        fraction=(boundary-current[0][0])/(future[0][0]-current[0][0]);
        impact=0;
    }
    for(var i=0;i<size(current);i+=1){
        for(var j=i+1;j<size(current);j+=1){
            var hit=sweep(i,j);
            if(hit<=fraction){fraction=hit;impact=10*(i+1)+j+1;}
        }
    }
    nextStep=nowStep+math.max(1,int(dt*fraction+0.5));
    if(impact>=0){
        for(var i=0;i<size(current);i+=1)
            for(var k=0;k<6;k+=1)
                future[i][k]=current[i][k]+fraction*(future[i][k]-current[i][k]);
    }
    stopped=impact>=0 or !moving or nextStep>=@HORIZON@;
};
var liveMove = func(t) {
    if(!size(future)) stepTraffic();
    while(t>=nextStep and !stopped){
        current=future;
        nowStep=nextStep;
        stepTraffic();
    }
    var mix=math.min(1,(t-nowStep)/(nextStep-nowStep));
    for(var i=0;i<size(current);i+=1){
        var s=[];
        for(var k=0;k<6;k+=1)append(s,current[i][k]+(future[i][k]-current[i][k])*mix);
        var speed=norm(s[3],s[4]);
        var m=models[i];
        if(speed>0.01)m.angle=-math.atan2(s[4],s[3])*57.2957795;
        var pitch=airborne?math.atan2(s[5],speed)*57.2957795:0;
        setPose(i,[s[0]+(rollout?0:1300),s[1],s[2]+m.height,m.angle,pitch,0,speed,s[5]]);
        var path="agent"~i~"-";
        for(var k=0;k<6;k+=1)at(path~k,s[k]);
        at(path~"response",control[i]);
        at(path~"detected",detected[i]);
    }
    if(stopped and t>=nextStep) {
        at("terminal-ms",nextStep);
        at("contact-code",impact);
    }
};
