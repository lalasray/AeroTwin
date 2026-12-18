"use strict";
const $ = id => document.getElementById(id);
const labels = {
  profile:"Event type", aircraft:"Aircraft", phase:"Flight phase", style:"Progression", outcome:"Final state",
  secondary:"Secondary cue", sequence:"Secondary timing", strength:"Intensity", side:"Display side",
  origin:"Origin", destination:"Destination", hour_hst:"Time of day", weather:"Weather",
  visibility_m:"Visibility", headwind_mps:"Headwind", traffic:"Background aircraft",
  onset_ms:"Onset", first_ms:"First stage", middle_ms:"Middle stage", last_ms:"Last stage"
};
const groups = {
  basic:["profile","aircraft","phase","strength","side","style","outcome"],
  flight:["origin","destination","hour_hst","traffic","weather","visibility_m","headwind_mps"],
  event:["secondary","sequence","onset_ms","first_ms","middle_ms","last_ms"]
};
const model = {"A320-200-CFM":"Airbus A320","777-300ER":"Boeing 777"};
const pinSvg='<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m14 3 7 7-3 1-4 5-1 4-9-9 4-1 5-4zM9 15l-6 6"/></svg>';
let plan, options, locks={}, tab="basic", number=1, busy=false;
const fmt=x=>x.toLocaleString("en");
const clock=x=>(x/1000).toFixed(1)+" s";
function message(text="",isError=false){
  $("notice").textContent=text;
  $("notice").classList.toggle("error",isError);
}
function saveFile(text,name,mime){
  const url=URL.createObjectURL(new Blob([text],{type:mime}));
  const a=document.createElement("a");
  a.href=url;
  a.download=name;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
async function api(payload){
  const response=await fetch("/api",{
    method:"POST",headers:{"Content-Type":"application/json","X-Studio":cfg.token},
    body:JSON.stringify(payload)
  });
  if(!response.headers.get("Content-Type")?.includes("application/json"))
    throw new Error("Session unavailable. Reopen Scenario Studio.cmd.");
  const body=await response.json();
  if(!response.ok)throw new Error(body.error);
  return body;
}
function saved(ids){
  $("saved").replaceChildren(new Option("Saved scenarios ("+ids.length+")",""));
  for (const {id,label} of ids)$("saved").add(new Option(label+" · "+id.slice(-6),id));
}
function showValue(key,v){
  if(key.endsWith("_ms"))return clock(v);
  if(key==="strength")return plan.adapter?v+" m/s":v+" of 5";
  if(key==="aircraft")return model[v];
  if(key==="visibility_m")return v/1000+" km";
  if(key==="hour_hst")return String(v).padStart(2,"0")+":00 HST";
  if(key==="headwind_mps")return v+" m/s";
  return typeof v==="string"?v.charAt(0).toUpperCase()+v.slice(1):String(v);
}
function controls(){
  const holder=$("settings");
  holder.replaceChildren();
  for(const t of Object.keys(groups)){
    $(t).classList.toggle("active",tab===t);
    $(t).setAttribute("aria-pressed",String(tab===t));
  }
  for(const k of groups[tab]){
    const values=options[k];
    if(!values)continue;
    const box=document.createElement("div"),row=document.createElement("div");
    box.className="control"+(["profile","secondary","sequence","weather"].includes(k)?" wide":"");
    row.className="field";
    const label=document.createElement("label"),select=document.createElement("select");
    label.textContent=k==="strength"&&plan.adapter?"Peak offset":labels[k];
    label.htmlFor=select.id="field-"+k;
    for(const v of values)select.add(new Option(showValue(k,v),String(v)));
    select.value=String(plan.settings[k]);
    select.title=showValue(k,plan.settings[k]);
    select.disabled=values.length===1;
    select.onchange=()=>edit(k,values[select.selectedIndex]);
    row.append(select);
    if(!select.disabled){
      const pin=document.createElement("button");
      pin.innerHTML=pinSvg;
      pin.className="pin"+(k in locks?" on":"");
      pin.setAttribute("aria-pressed",String(k in locks));
      pin.title=(k in locks?"Release ":"Pin ")+labels[k].toLowerCase();
      pin.setAttribute("aria-label",pin.title);
      pin.onclick=()=>{
        if(k in locks)delete locks[k];else locks[k]=plan.settings[k];
        controls();
      };
      row.append(pin);
    }
    box.append(label,row);
    holder.append(box);
  }
  if(tab==="event"){
    const div=document.createElement("div");
    div.className="control wide";
    div.innerHTML='<label for="seedInput">Seed for this design</label><div class="field"><input id="seedInput" style="flex:1" type="number" min="0" max="9007199254740991"><button id="applySeed">Apply</button></div>';
    holder.append(div);
    $("seedInput").value=plan.seed;
    $("applySeed").onclick=()=>{
      const seed=$("seedInput").valueAsNumber;
      if(!Number.isSafeInteger(seed)||seed<0)return message("Use a nonnegative whole-number seed.",true);
      generate(locks,seed);
    };
  }
  const n=Object.keys(locks).length;
  $("tip").textContent=(n?n+" pinned. ":"")+"Edit a value to pin it. New variation keeps pinned settings. Use the pin to release a value.";
}
function paint(){
  if(!plan)return;
  const v=plan.settings,t=plan.category;
  $("category").value=t;
  $("number").value=number;
  $("prev").disabled=number===1;
  $("next").disabled=number===cfg.count;
  $("export").href="/"+t.toLowerCase().replaceAll(" ","-")+".jsonl";
  $("export").title="Download all "+cfg.count+" plans in this category";
  $("diversity").textContent="4 event types · 500 plans per type";
  $("eyebrow").textContent=model[v.aircraft]+" · "+v.phase+" · "+t;
  $("status").textContent=simulation?"Simulated branch":plan.adapter==="split"?"FlightGear ready":plan.adapter?"Readout model":"Plan only";
  $("title").textContent=v.profile;
  $("from").textContent=v.origin;
  $("to").textContent=v.destination;
  $("scene").textContent=[showValue("hour_hst",v.hour_hst),v.weather,v.visibility_m/1000+" km visibility",v.headwind_mps+" m/s headwind",simulation?simulation.scene.actors.length+" involved":v.traffic+" background aircraft"].join("  ·  ");
  $("clock").textContent=plan.clock==="roll"?"From roll trigger":"From phase window start";
  const list=$("timeline");
  list.replaceChildren();
  for(const [ms,text] of plan.timeline){
    const li=document.createElement("li"),stamp=document.createElement("time"),description=document.createElement("span");
    stamp.textContent=clock(ms);description.textContent=text;
    li.append(stamp,document.createElement("i"),description);list.append(li);
  }
  $("links").replaceChildren();
  for(const url of plan.sources){
    const a=document.createElement("a");
    a.href=url;a.target="_blank";a.rel="noopener noreferrer";
    a.textContent=new URL(url).hostname.replace("www.","")+" · "+url.split("/").pop()+" ↗";
    $("links").append(a);
  }
  $("comparison").textContent="Check "+plan.comparison+".";
  $("seed").textContent=plan.id+" · Seed "+plan.seed;
  $("record").hidden=plan.adapter!=="split";
  $("readouts").hidden=!plan.adapter;
  $("notes").textContent=simulation?"The planned cue and its final state describe the original window. The alternate simulation uses its own clock, controllers and outcome. It does not simulate structural failure or injury.":plan.adapter?
    "The CSV uses one verified A320 recording. Only a full FlightGear run applies new scene settings.":
    "This fictional plan has no simulation model yet. You can customize, save and export it.";
  labels.traffic=simulation && simulation.scene.actors.length>1?"Other participants":"Background aircraft";
  labels.outcome=simulation?"Planned cue ending":"Final state";
  controls();
}
async function perform(payload,nextLocks=locks){
  if(busy)return;
  busy=true;
  const slow=payload.action==="record";
  if(payload.action==="find")$("match").textContent="Searching…";
  message(slow?"Recording four views. Allow several minutes. Keep this window open.":payload.action==="readouts"?"Checking the reference flight…":"");
  $("settings").inert=true;
  const blocked=Array.from(document.querySelectorAll("button:not(:disabled),select:not(:disabled),input:not(:disabled),textarea:not(:disabled)"));
  blocked.forEach(el=>el.disabled=true);
  try{
    const data=await api(payload);
    plan=data.plan;options=data.options;locks=nextLocks;
    if(payload.action==="browse"||payload.action==="find"){number=data.match?.number||payload.number;$("customTitle").value="";$("notesInput").value="";}
    if(data.match){
      matchIndex=data.match.offset;
      $("match").textContent=fmt(matchIndex+1)+" of "+fmt(data.match.total);
      $("another").hidden=data.match.total<=1;
      tab="basic";
    }else if(["create","browse","load"].includes(payload.action)){clearMatch();}
    else if(payload.action==="encounter")$("match").textContent="Edited response";
    if(payload.action!=="save")updateSimulation(data);
    if(payload.action==="load"){tab="basic";$("customTitle").value=data.title;$("notesInput").value=data.notes;message("Opened "+(data.title||plan.id));}
    if(data.saved){saved(data.saved);message("Saved under runs/studio/saved/"+data.key+".json");}
    if(data.readouts){
      saveFile(data.readouts.csv,plan.id+"-readouts.csv","text/csv");
      message("CSV computed from "+data.readouts.source+".");
    }
    if(data.recorded)message("Recording verified. Saved in runs/"+data.recorded+".");
    if(payload.action==="create")message("Custom plan · "+plan.id);
  }catch(e){
    if(payload.action==="find"){clearMatch();$("match").textContent=e.message;}
    message(e.message,true);
  }finally{
    busy=false;
    blocked.forEach(el=>el.disabled=false);
    $("settings").inert=false;
    paint();
  }
}
function browse(category,n){
  const value=Number.isInteger(n)?Math.max(1,Math.min(cfg.count,n)):1;
  return perform({action:"browse",category,number:value},{});
}
function generate(pins,seed=null){
  const same=simulation && seed!==null && pins.profile===plan.settings.profile;
  const participant_settings=same?Object.fromEntries(Object.entries(simulation.settings)
    .filter(([key])=>key.at(-1)==="A" || key.charCodeAt(key.length-1)-65<=(pins.traffic??plan.settings.traffic))):{};
  const keepCount=Object.keys(participant_settings).some(key=>!key.endsWith("_A"));
  const settings=keepCount?{traffic:plan.settings.traffic,...pins}:pins;
  return perform({action:"create",category:plan.category,seed,locks:settings,participant_settings},pins);
}
function edit(k,value){
  let fixed={...locks,profile:plan.settings.profile,[k]:value};
  if(k==="profile"){
    fixed={profile:value};
    for(const key of ["hour_hst","origin","destination"])if(key in locks)fixed[key]=locks[key];
    if(value==="Parallel approach proximity"){delete fixed.destination;delete fixed.origin;}
  }
  if(k==="origin" && value===fixed.destination)delete fixed.destination;
  if(k==="weather")delete fixed.visibility_m;
  if(k==="onset_ms"){delete fixed.first_ms;delete fixed.middle_ms;delete fixed.last_ms;}
  if(k==="first_ms"){delete fixed.middle_ms;delete fixed.last_ms;}
  if(k==="middle_ms")delete fixed.last_ms;
  generate(fixed,plan.seed);
}
$("subtitle").textContent=fmt(cfg.topics.length*cfg.count)+" fictional plans across "+cfg.topics.length+" categories";
$("size").textContent="of "+fmt(cfg.count);
$("number").max=cfg.count;
for(const topic of cfg.topics)$("category").add(new Option(topic,topic));
$("category").onchange=()=>{tab="basic";browse($("category").value,1)};
$("number").onchange=()=>browse(plan.category,$("number").valueAsNumber);
$("prev").onclick=()=>browse(plan.category,number-1);
$("next").onclick=()=>browse(plan.category,number+1);
$("saved").onchange=e=>{
  if(e.target.value)perform({action:"load",id:e.target.value},{});
  e.target.value="";
};
for(const t of Object.keys(groups))$(t).onclick=()=>{tab=t;controls()};
$("new").onclick=()=>generate(locks);
$("reset").onclick=()=>browse(plan.category,number);
const annotation=()=>({title:$("customTitle").value,notes:$("notesInput").value,...(simulation?{participant_settings:simulation.settings}:{})});
$("save").onclick=()=>perform({action:"save",plan,...annotation()});
$("download").onclick=()=>saveFile(JSON.stringify({...plan,...annotation()},null,2),plan.id+".json","application/json");
$("readouts").onclick=()=>perform({action:"readouts",plan});
$("record").onclick=()=>{
  if(confirm("Start a new FlightGear recording on this computer? Close other FlightGear windows first. The four-view departure takes several minutes."))
    perform({action:"record",plan,confirmed:true});
};
/*ENCOUNTER_UI*/
saved(cfg.saved);
if(location.hash==="#encounters"||location.hash==="#rollout"){
  const rollout=location.hash==="#rollout";
  $("outcomes").value=rollout?cfg.outcomes.at(-1):"Multi-aircraft collision";
  $("count").value=rollout?"1":"3";
  search(0);
}else browse(cfg.topics[0],1);
