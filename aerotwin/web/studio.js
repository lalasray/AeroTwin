"use strict";
const $ = id => document.getElementById(id);
const labels = {
  profile:"Event type", aircraft:"Aircraft", phase:"Flight phase", style:"Progression", outcome:"Final state",
  secondary:"Secondary cue", sequence:"Secondary timing", strength:"Intensity", side:"Display side",
  origin:"Origin", destination:"Destination", hour_hst:"Time of day", weather:"Weather",
  hour_utc:"Start hour (UTC)", visibility_m:"Visibility (m)", headwind_mps:"Headwind (m/s)", traffic:"Background aircraft",
  crosswind_mps:"Crosswind (m/s)", gust_mps:"Gust increment (m/s)", cloud_oktas:"Cloud cover (eighths)",
  cloud_base_m:"Cloud base (m AGL)", temperature_c:"Temperature (°C)", pressure_hpa:"Pressure (hPa)",
  onset_ms:"Onset", first_ms:"First stage", middle_ms:"Middle stage", last_ms:"Last stage"
};
const groups = {
  basic:["profile","aircraft","phase","strength","side","style","outcome"],
  flight:["origin","destination","hour_utc","hour_hst","traffic"],
  met:["weather","visibility_m","headwind_mps","crosswind_mps","gust_mps","cloud_oktas","cloud_base_m","temperature_c","pressure_hpa"],
  event:["secondary","sequence","onset_ms","first_ms","middle_ms","last_ms"]
};
const model = {"A320-200-CFM":"Airbus A320","777-300ER":"Boeing 777"};
const pinSvg='<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m14 3 7 7-3 1-4 5-1 4-9-9 4-1 5-4zM9 15l-6 6"/></svg>';
let plan, options, locks={}, tab="basic", number=1, busy=false,captureScope;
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
  if(key==="hour_utc")return String(v).padStart(2,"0")+":00 UTC";
  if(key==="hour_hst")return String(v).padStart(2,"0")+":00 HST";
  if(key==="headwind_mps")return v+" m/s";
  return typeof v==="string"?v.charAt(0).toUpperCase()+v.slice(1):String(v);
}
const normalize=s=>s.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().trim();
const airportIndex=Object.entries(cfg.airports).map(([code,a])=>({
  ...a,code,search:normalize([code,a.icao,a.iata,a.name,a.city,a.region,a.country].join(" "))
})).sort((a,b)=>b.scheduled-a.scheduled||b.paved_m-a.paved_m);
function airportField(k,input,row){
  const wrap=document.createElement("div"),list=document.createElement("div"),original=plan.settings[k];
  wrap.className="airports";list.className="airlist";list.hidden=true;
  input.value=original;input.autocomplete="off";input.placeholder="City, airport, code or country";
  input.setAttribute("role","combobox");input.setAttribute("aria-autocomplete","list");
  list.id=k+"-choices";list.setAttribute("role","listbox");input.setAttribute("aria-controls",list.id);
  input.setAttribute("aria-expanded","false");
  let active=-1;
  function close(){
    input.value=original;list.hidden=true;input.setAttribute("aria-expanded","false");
    input.removeAttribute("aria-activedescendant");
  }
  function show(){
    const query=normalize(input.value),words=query.split(/\s+/);
    const hits=airportIndex.filter(a=>
      (k!=="destination"||!options.parallel||a.parallel)&&words.every(w=>a.search.includes(w)));
    const score=a=>[a.code,a.icao,a.iata].some(x=>x&&x.toLowerCase()===query)?3:normalize(a.city)===query?2:normalize(a.city).startsWith(query)?1:0;
    if(query)hits.sort((a,b)=>score(b)-score(a));
    active=-1;list.replaceChildren();list.hidden=false;input.setAttribute("aria-expanded","true");
    if(!hits.length)list.textContent="No matching airport";
    for(const a of hits.slice(0,30)){
      const button=document.createElement("button"),note=document.createElement("small");
      button.id=list.id+"-"+a.code;button.setAttribute("role","option");button.tabIndex=-1;
      button.textContent=[a.code,a.iata,a.city,a.country].filter(Boolean).join(" · ");
      note.textContent=a.name;button.append(note);
      button.onmousedown=e=>e.preventDefault();
      button.onclick=()=>{
        close();
        if(a.code===plan.settings[k==="origin"?"destination":"origin"])return message("Choose two different airports.",true);
        if(a.code!==original)edit(k,a.code);
      };
      list.append(button);
    }
  }
  input.oninput=show;
  input.onfocus=()=>{input.select();show()};
  input.onblur=close;
  input.onkeydown=e=>{
    if(e.key==="Escape"){close();input.blur();return}
    if(e.key==="Enter"){e.preventDefault();list.children[Math.max(0,active)]?.click();return}
    if(!["ArrowUp","ArrowDown"].includes(e.key))return;
    e.preventDefault();if(list.hidden)show();
    const rows=list.children;if(!rows.length)return;
    active=Math.max(0,Math.min(rows.length-1,active+(e.key==="ArrowUp"?-1:1)));
    for(const el of rows)el.classList.toggle("active",el===rows[active]);
    input.setAttribute("aria-activedescendant",rows[active].id);
    rows[active].scrollIntoView({block:"nearest"});
  };
  wrap.append(input,list);row.append(wrap);
}
function effectNote(){
  switch(simulation?.scene.kind){
    case "rollout":return "Weather and headwind affect braking and starting speed. Other fields describe the scene.";
    case "surface":return "Weather affects grip. Visibility limits visual detection. Other fields describe the scene.";
    default:return "Weather is context in the preview. FlightGear receives weather settings during capture. Check observed conditions in the dataset.";
  }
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
    const airport=plan.route && ["origin","destination"].includes(k);
    const range=options.limits?.[k];
    if(!values&&!range&&!airport)continue;
    const box=document.createElement("div"),row=document.createElement("div");
    box.className="control"+(airport||["profile","secondary","sequence","weather"].includes(k)?" wide":"");
    row.className="field";
    const label=document.createElement("label"),select=document.createElement(airport||range?"input":"select");
    label.textContent=k==="strength"&&plan.adapter?"Peak offset":labels[k];
    label.htmlFor=select.id="field-"+k;
    if(airport){
      airportField(k,select,row);
    }else if(range){
      select.type="number";select.min=range[0];select.max=range[1];select.required=true;
      select.value=plan.settings[k];
      select.title=range[0]+" to "+range[1];
      select.onchange=()=>{
        if(select.reportValidity())edit(k,select.valueAsNumber);
        else select.value=plan.settings[k];
      };
      select.onkeydown=e=>{if(e.key==="Enter")select.blur()};
      row.append(select);
    }else{
      for(const v of values)select.add(new Option(showValue(k,v),String(v)));
      select.value=String(plan.settings[k]);
      select.title=showValue(k,plan.settings[k]);
      select.disabled=values.length===1;
      select.onchange=()=>edit(k,values[select.selectedIndex]);
      row.append(select);
    }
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
    if(airport){
      const note=document.createElement("small"),a=cfg.airports[plan.settings[k]];
      note.className="airnote";note.textContent=a.name+" · "+a.country+(a.paved_m?" · "+fmt(a.paved_m)+" m paved":"");
      box.append(note);
    }
    holder.append(box);
  }
  $("scopeNote").textContent=!plan.route?"Local FlightGear preset. Choose worldwide settings below the timeline for more options.":
    tab==="flight"?fmt(airportIndex.length)+" airports. Search by city, airport, country, ICAO or IATA."+ (options.parallel?" This event needs parallel runways at the destination.":""):
    tab==="met"?"Negative headwind means tailwind. Positive crosswind comes from the right. "+effectNote():"";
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
  $("status").textContent=captureScope?"FlightGear capture":simulation?"Simulated branch":plan.adapter==="split"&&!plan.route?"FlightGear ready":plan.adapter?"Readout model":"Plan only";
  $("title").textContent=v.profile;
  $("from").textContent=v.origin;
  $("to").textContent=v.destination;
  const place=k=>{const a=cfg.airports[k];return (a.city||a.name)+", "+a.region};
  $("routeInfo").textContent=place(v.origin)+" → "+place(v.destination)+(plan.route?" · "+fmt(plan.route.distance_km)+" km great circle":"");
  $("warning").textContent=plan.route?.warnings.join(" ")||"";
  const wind=Math.abs(v.headwind_mps)+" m/s "+(v.headwind_mps<0?"tailwind":"headwind");
  $("scene").textContent=[plan.route?showValue("hour_utc",v.hour_utc):showValue("hour_hst",v.hour_hst),v.weather,(v.visibility_m<1000?v.visibility_m+" m":v.visibility_m/1000+" km")+" visibility",wind,simulation?simulation.scene.actors.length+" involved":v.traffic+" background aircraft"].join("  ·  ");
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
  $("collect").hidden=!captureScope;
  if(captureScope){
    $("captureMode").textContent=captureScope[0];$("captureNote").textContent=captureScope[1];
  }
  $("record").hidden=plan.adapter!=="split"||!!plan.route;
  $("preset").hidden=plan.adapter!=="split"||!plan.route;
  $("global").hidden=!!plan.route;
  $("readouts").hidden=!plan.adapter;
  $("notes").textContent=simulation?"The planned cue and its final state describe the original window. The alternate simulation uses its own clock, controllers and outcome. It does not simulate structural failure or injury.":plan.adapter?
    "Readouts CSV uses an existing reference. Record this plan above for new RGB and cockpit measurements.":
    "The timeline describes intended cues. Check the FlightGear capture scope above for implemented effects.";
  labels.traffic=simulation && simulation.scene.actors.length>1?"Other participants":"Background aircraft";
  labels.outcome=simulation?"Planned cue ending":"Final state";
  controls();
}
async function perform(payload,nextLocks=locks){
  if(busy)return;
  busy=true;
  const slow=["capture","record"].includes(payload.action);
  $("captureProgress").textContent=slow?"Recording locally. Leave FlightGear and this tab open.":"";
  if(payload.action==="find")$("match").textContent="Searching…";
  message(slow?(payload.pilot?"Recording six views, wrist IMUs and gaze. Allow several minutes. Keep this window open.":"Recording four views. Allow several minutes. Keep this window open."):payload.action==="readouts"?"Checking the reference flight…":"");
  $("settings").inert=true;
  const blocked=Array.from(document.querySelectorAll("button:not(:disabled),select:not(:disabled),input:not(:disabled),textarea:not(:disabled)"));
  blocked.forEach(el=>el.disabled=true);
  try{
    const data=await api(payload);
    plan=data.plan;options=data.options;locks=nextLocks;captureScope=data.capture_scope;
    $("pilotOption").hidden=!data.pilot_available;
    if(payload.action==="browse"||payload.action==="find"){number=data.match?.number||payload.number;$("customTitle").value="";$("notesInput").value="";}
    if(data.match){
      matchIndex=data.match.offset;
      $("match").textContent=fmt(matchIndex+1)+" of "+fmt(data.match.total);
      $("another").hidden=data.match.total<=1;
      tab="basic";
    }else if(["create","browse","load","preset"].includes(payload.action)){clearMatch();}
    else if(payload.action==="encounter")$("match").textContent="Edited response";
    if(payload.action!=="save")updateSimulation(data);
    if(payload.action==="preset"){tab="flight";message("Applied a checked Hawaii departure. The display episode is unchanged.");}
    if(payload.action==="load"){tab="basic";$("customTitle").value=data.title;$("notesInput").value=data.notes;message("Opened "+(data.title||plan.id));}
    if(data.saved){saved(data.saved);message("Saved under runs/studio/saved/"+data.key+".json");}
    if(data.readouts){
      saveFile(data.readouts.csv,plan.id+"-readouts.csv","text/csv");
      message("CSV computed from "+data.readouts.source+".");
    }
    if(data.dataset)$("captureProgress").textContent=fmt(data.dataset.frames)+" frames · "+data.dataset.event_camera_fps.toFixed(1)+" event fps · "+fmt(data.dataset.motion_sensor.imu_valid)+" valid IMU samples · "+fmt(data.dataset.properties)+" properties · runs/"+data.recorded;
    if(data.recorded){
      const replay=data.dataset?.pilot?"Open crew-review.html for the pilot cameras, wrists and gaze. ":"";
      const sensors=data.dataset?.measurements?"Open measurements/signals.html to compare virtual sensors.":"Check capture scope and observed values before use.";
      message("Recording saved in runs/"+data.recorded+". "+replay+sensors);
    }
    if(payload.action==="create")message("Custom plan · "+plan.id);
  }catch(e){
    if(payload.action==="find"){clearMatch();$("match").textContent=e.message;}
    if(slow)$("captureProgress").textContent=e.message;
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
function generate(pins,seed=null,inputs=pins){
  const same=simulation && seed!==null && pins.profile===plan.settings.profile;
  const participant_settings=same?Object.fromEntries(Object.entries(simulation.settings)
    .filter(([key])=>key.at(-1)==="A" || key.charCodeAt(key.length-1)-65<=(pins.traffic??plan.settings.traffic))):{};
  const keepCount=Object.keys(participant_settings).some(key=>!key.endsWith("_A"));
  const settings=keepCount?{traffic:plan.settings.traffic,...inputs}:inputs;
  return perform({action:"create",category:plan.category,seed,locks:settings,participant_settings},pins);
}
function edit(k,value){
  let fixed={...locks,profile:plan.settings.profile,[k]:value};
  if(k==="profile"){
    fixed={profile:value};
    for(const key of ["hour_utc","origin","destination"])if(key in locks)fixed[key]=locks[key];
    if(value==="Parallel approach proximity"){delete fixed.destination;delete fixed.origin;}
  }
  if(k==="origin" && value===fixed.destination)delete fixed.destination;
  if(k==="weather"&&!plan.route)delete fixed.visibility_m;
  if(k==="onset_ms"){delete fixed.first_ms;delete fixed.middle_ms;delete fixed.last_ms;}
  if(k==="first_ms"){delete fixed.middle_ms;delete fixed.last_ms;}
  if(k==="middle_ms")delete fixed.last_ms;
  const inputs={...fixed};
  if(k!=="profile"){
    if(plan.route){
      for(const field of ["origin","destination","hour_utc","weather",...Object.keys(options.limits)]){
        if(k==="weather"&&!["origin","destination","hour_utc"].includes(field))continue;
        inputs[field]??=plan.settings[field];
      }
    }else inputs.hour_hst??=plan.settings.hour_hst;
  }
  generate(fixed,plan.seed,inputs);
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
$("new").onclick=()=>generate(locks,null,plan.route?locks:{profile:plan.settings.profile,hour_hst:plan.settings.hour_hst,...locks});
$("preset").onclick=()=>perform({action:"preset",plan},{});
$("global").onclick=()=>{
  const pins={...plan.settings};
  for(const k of ["origin","destination","hour_hst","weather","visibility_m","headwind_mps"])delete pins[k];
  generate({profile:pins.profile},plan.seed,pins);
};
function openControls(t){
  tab=t;controls();$("settings").parentElement.scrollIntoView({block:"nearest"});
}
$("editTrip").onclick=()=>openControls("flight");
$("editWeather").onclick=()=>openControls("met");
$("reset").onclick=()=>browse(plan.category,number);
const annotation=()=>({title:$("customTitle").value,notes:$("notesInput").value,...(simulation?{participant_settings:simulation.settings}:{})});
$("save").onclick=()=>perform({action:"save",plan,...annotation()});
$("download").onclick=()=>saveFile(JSON.stringify({...plan,...annotation()},null,2),plan.id+".json","application/json");
$("readouts").onclick=()=>perform({action:"readouts",plan});
$("capture").onclick=()=>{
  const crew=!$("pilotOption").hidden&&$("pilot").checked;
  if(confirm("Launch FlightGear and record this plan? Close other FlightGear windows first. "+captureScope[1]+(crew?" Includes both pilots, six views and simulated wearables on the primary aircraft.":"")))
    perform({action:"capture",plan,confirmed:true,pilot:crew,scenery:$("scenery").checked,participant_settings:simulation?.settings||{}});
};
$("record").onclick=()=>{
  if(confirm("Start a new FlightGear recording on this computer? Close other FlightGear windows first. The four-view departure takes several minutes."))
    perform({action:"record",plan,confirmed:true,scenery:$("scenery").checked});
};
/*ENCOUNTER_UI*/
saved(cfg.saved);
window.addEventListener("hashchange",()=>{
  if(location.hash==="#world")openControls("flight");
  if(location.hash==="#weather")openControls("met");
});
if(location.hash==="#encounters"||location.hash==="#rollout"){
  const rollout=location.hash==="#rollout";
  $("outcomes").value=rollout?cfg.outcomes.at(-1):"Multi-aircraft collision";
  $("count").value=rollout?"1":"3";
  search(0);
}else {if(location.hash==="#world")tab="flight";if(location.hash==="#weather")tab="met";browse(cfg.topics[0],1)}
