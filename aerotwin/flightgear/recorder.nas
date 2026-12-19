# Observational logger only. Store the simulator property paths and native types.
var atNodes = [];
var atPrev = [];
var atStrings = [];
var atIds = {};
var atLog = nil;
var atUntil = -1;
var atRoots = ["controls","engines","systems","instrumentation","autopilot","ECAM",
    "it-autoflight","it-fbw","FMGC","gear","surface-positions","consumables",
    "environment","orientation","position","velocities","accelerations","payload",
    "aircraft","fdm/jsbsim","limits","modes","flight-management","sim/aerotwin"];
var atScan = func(n,path,depth) {
    if (n == nil or depth > 24) return;
    if (path == "/systems/atsu" or path == "/systems/acconfig/options") return;
    var typ = n.getType();
    if (typ != "NONE" and !contains(atIds,path)) {
        var id = size(atNodes);
        atIds[path] = id;
        append(atNodes,n);
        append(atPrev,nil);
        append(atStrings,typ=="STRING" or typ=="UNSPECIFIED" or typ=="ALIAS");
        io.write(atLog,"P\t"~id~"\t"~typ~"\t"~path~"\n");
    }
    if (typ=="ALIAS") return;
    foreach(var child; n.getChildren()) {
        var i = child.getIndex();
        var name = child.getName();
        if (find("username",name)>=0 or find("password",name)>=0 or find("token",name)>=0
            or find("server",name)>=0 or find("simbrief",name)>=0) continue;
        atScan(child,path~"/"~name~(i ? "["~i~"]" : ""),depth+1);
    }
};
var atObserve = func {
    var stamp = int(getprop("/sim/time/elapsed-sec")*1000);
    if (atLog == nil) {
        atLog = io.open(getprop("/sim/fg-home")~"/Export/@OUTPUT@", "w");
        if (atLog == nil) die("AeroTwin cannot open recorder");
    }
    if (stamp >= atUntil) {
        foreach(var root; atRoots) atScan(props.globals.getNode("/"~root),"/"~root,0);
        atUntil = stamp+(stamp < 7000 ? 5000 : 15000);
    }
    var lines = ["T\t"~stamp~"\t"~size(atNodes)];
    for(var i=0; i<size(atNodes); i+=1) {
        var v = atNodes[i].getValue();
        if (v == nil) {
            if (atPrev[i]!=nil) append(lines,"N\t"~i);
            atPrev[i]=nil;
            continue;
        }
        if (atPrev[i]!=nil and atPrev[i]==v) continue;
        atPrev[i] = v;
        if (atStrings[i]) {
            if (find("\n",v)>=0 or find("\r",v)>=0 or find("\t",v)>=0 or find("%",v)>=0) {
                v=string.replace(string.replace(string.replace(string.replace(v,"%","%25"),"\n","%0A"),"\r","%0D"),"\t","%09");
            }
        }
        append(lines,"V\t"~i~"\t"~v);
    }
    io.write(atLog,string.join("\n",lines)~"\nE\t"~stamp~"\n");
    io.flush(atLog);
    settimer(atObserve,0.5);
};
settimer(atObserve,0.1);
