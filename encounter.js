// Encounter controls and synchronized projections of the same sampled state.
let simulation=null,matchIndex=-1,animation=0,preview=false;
const colors=["#54e7c7","#ffb654","#a5bdff"];
const scope=$("scope"),ctx=scope.getContext("2d");
for(const outcome of cfg.outcomes)$("outcomes").add(new Option(outcome,outcome));
function clearMatch(){
  matchIndex=-1;
  $("match").textContent="";
  $("another").hidden=true;
}
$("outcomes").onchange=$("count").onchange=clearMatch;
function search(offset){
  perform({action:"find",target:$("outcomes").value,count:+$("count").value,offset},{});
}
$("find").onclick=()=>search(0);
$("another").onclick=()=>search(matchIndex+1);
function changeParticipants(settings){
  perform({action:"encounter",plan,participant_settings:settings});
}
$("restore").onclick=()=>changeParticipants({});
function stopMotion(){
  cancelAnimationFrame(animation);animation=0;$("play").textContent="Play";
}
function updateSimulation(data){
  stopMotion();
  simulation=data.simulation||null;
  $("replay").hidden=$("participants").hidden=!simulation;
  if(!simulation)return;
  const {scene,frames,settings,events,result}=simulation;
  const count=scene.actors.length;
  $("actors").replaceChildren();
  for(const actor of scene.actors){
    for(const field of ["model","response"]){
      const key=field+"_"+actor.id,choices=data.participant_options[key];
      const block=document.createElement("div"),label=document.createElement("label");
      label.textContent=actor.id+" · "+(field==="model"?"Aircraft":"Response");
      const select=document.createElement("select");
      select.id=key;label.htmlFor=key;
      if(!choices){
        select.add(new Option(model[actor.aircraft]));select.disabled=true;
      }else{
        for(const value of choices){
          const title=value==="Automatic"&&field==="model"?"Auto · "+model[actor.aircraft]:model[value]||value;
          select.add(new Option(title,value));
        }
        select.value=settings[key]||"Automatic";
        select.onchange=()=>{
          const updates={...settings,[key]:select.value};
          if(select.value==="Automatic")delete updates[key];
          changeParticipants(updates);
        };
      }
      block.append(label,select);$("actors").append(block);
    }
  }
  $("resultLabel").textContent=result.outcome;
  $("resultLabel").style.color=result.contact?"#aa401e":"#006c62";
  $("participantsLabel").textContent=count+" aircraft · "+scene.kind;
  $("metrics").textContent=scene.kind==="rollout"?
    (result.contact?"Boundary contact":"Rollout ends")+" at "+result.speed_mps.toFixed(1)+" m/s · "+result.remaining_m.toFixed(1)+" m remaining":
    (result.contact?"Contact between "+result.contact+" at "+clock(result.end_ms):
      "Closest pair "+result.closest_pair+" · "+result.scaled_margin_m.toFixed(1)+" m scaled clearance at "+clock(result.closest_ms));
  $("trials").hidden=!simulation.trials;
  if(simulation.trials){
    const results=Object.entries(simulation.trials);
    $("comparisonTitle").textContent=results.every(([,r])=>r.outcome==="Accident")?
      "Accident in all four modeled responses":"Compare all four responses";
    $("policies").replaceChildren();
    for(const [mode,r] of results){
      const row=document.createElement("p");
      row.textContent=mode+" · "+r.outcome+" · "+r.speed_mps.toFixed(1)+" m/s at "+clock(r.end_ms);
      $("policies").append(row);
    }
  }
  $("events").replaceChildren();
  for(const [t,text] of events){
    const button=document.createElement("button");
    button.textContent=clock(t)+"   "+text;
    button.onclick=()=>{stopMotion();preview=false;draw(nearestFrame(t))};
    $("events").append(button);
  }
  $("seek").max=frames.length-1;
  preview=true;
  draw(nearestFrame(result.closest_ms??result.end_ms));
}
function nearestFrame(t){
  const frames=simulation.frames;
  let index=Math.min(frames.length-1,Math.round(t/simulation.scene.step_ms));
  if(t===simulation.result.end_ms)index=frames.length-1;
  return index;
}
$("seek").oninput=()=>{stopMotion();preview=false;draw(+$("seek").value)};
$("play").onclick=()=>{
  if(animation){stopMotion();return}
  let i=+$("seek").value;
  if(i>=simulation.frames.length-1 || preview)i=0;
  preview=false;
  let t=simulation.frames[i][0],last=performance.now();
  $("play").textContent="Pause";
  function tick(now){
    t+=Math.max(0,now-last)*Number($("rate").value);last=now;
    draw(nearestFrame(t));
    if(t>=simulation.result.end_ms)stopMotion();
    else animation=requestAnimationFrame(tick);
  }
  animation=requestAnimationFrame(tick);
};
$("trace").onclick=()=>saveFile(JSON.stringify({plan,...simulation},null,2),plan.id+"-encounter.json","application/json");
$("csv").onclick=()=>{
  const rows=[["t_ms","actor",...simulation.columns]];
  for(const [t,...states] of simulation.frames)states.forEach((v,i)=>rows.push([t,simulation.scene.actors[i].id,...v]));
  saveFile(rows.map(row=>row.join(",")).join("\n")+"\n",plan.id+"-tracks.csv","text/csv");
};
function line(points,color,width=1,fill=false){
  ctx.beginPath();
  for(const [x,y] of points)ctx.lineTo(x,y);
  if(fill){ctx.closePath();ctx.fillStyle=color;ctx.fill()}
  else{ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()}
}
function textAt(text,x,y,color="#fff",size=22){
  ctx.font="600 "+size+"px system-ui";ctx.fillStyle=color;ctx.fillText(text,x,y);
}
function heading(i,state){
  const vel=Math.hypot(state[3],state[4])>0.01?state.slice(3):simulation.scene.actors[i].velocity_mps;
  return Math.atan2(vel[1],vel[0]);
}
// Unitless airliner outline in longitudinal and lateral coordinates.
const shape=[[1,0],[.86,.1],[.3,.11],[-.24,1],[-.38,1],[-.09,.11],[-.72,.095],[-.96,.36],[-1,.32],[-.91,0],[-1,-.32],[-.96,-.36],[-.72,-.095],[-.09,-.11],[-.38,-1],[-.24,-1],[.3,-.11],[.86,-.1]];
function aircraft(i,s,project,radius){
  const a=heading(i,s),c=Math.cos(a),b=Math.sin(a);
  line(shape.map(([x,y])=>project([s[0]+radius*(x*c-y*b),s[1]+radius*(x*b+y*c),s[2]])),colors[i],1,true);
}
function draw(i){
  const {frames,scene,result}=simulation;
  const [time,...states]=frames[i];
  $("seek").value=i;
  $("stamp").textContent=clock(time)+" / "+clock(result.end_ms);
  $("telemetry").textContent=states.map((s,j)=>scene.actors[j].id+" · "+model[scene.actors[j].aircraft]+"   "+Math.hypot(...s.slice(3,6)).toFixed(1)+" m/s   Δz "+s[2].toFixed(1)+" m   "+(s[6]?"responding":scene.actors[j].delay_ms===null?"unavailable":"monitoring")).join("\n");
  ctx.fillStyle="#0f2535";ctx.fillRect(0,0,1200,725);
  let xs=[],ys=[];
  for(const f of frames)for(const s of f.slice(1)){xs.push(s[0]);ys.push(s[1])}
  if(scene.kind==="rollout")xs.push(scene.boundary_m);
  const xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
  const scale=Math.min(1040/Math.max(1,xmax-xmin),325/Math.max(1,ymax-ymin));
  const top=s=>[600+(s[0]-(xmax+xmin)*.5)*scale,247-(s[1]-(ymax+ymin)*.5)*scale];
  for(let x=0;x<1200;x+=60)line([[x,0],[x,465]],"#1c394b");
  for(let y=0;y<465;y+=60)line([[0,y],[1200,y]],"#1c394b");
  if(scene.kind!=="airborne"){
    const y=top([0,0])[1];
    ctx.fillStyle="#314958";ctx.fillRect(0,y-28,1200,56);
    ctx.setLineDash([24,18]);line([[0,y],[1200,y]],"#a1b6c0",2);ctx.setLineDash([]);
    if(scene.boundary_m){
      const x=top([scene.boundary_m,0])[0];
      line([[x,y-46],[x,y+46]],"#ff9b69",5);
      textAt("Boundary",x-84,y+75,"#ffba86");
    }
  }
  textAt("OVERHEAD   /   "+clock(time),22,35,"#deeff3");
  textAt("Grid "+(60/scale).toFixed(0)+" m · N ↑",936,35,"#deeff3");
  states.forEach((state,j)=>{
    const [x,y]=top(state);
    line(frames.slice(0,i+1).map(f=>top(f[j+1])),colors[j],4);
    const radius=scene.actors[j].radius_m*scale;
    ctx.beginPath();ctx.arc(x,y,radius,0,Math.PI*2);ctx.strokeStyle=colors[j];ctx.lineWidth=1.5;ctx.stroke();
    aircraft(j,state,top,Math.max(15,radius));
    textAt(scene.actors[j].id,x+16,y+(j===1?32:-18),colors[j],25);
  });
  if(result.contact&&i===frames.length-1){
    textAt("CONTACT  /  "+result.contact,24,448,"#ffb197",24);
  }
  const w=1200/states.length;
  states.forEach((s,j)=>{
    ctx.save();ctx.translate(j*w,466);ctx.beginPath();ctx.rect(2,0,w-4,257);ctx.clip();
    const sky=ctx.createLinearGradient(0,0,0,258);
    sky.addColorStop(0,"#284c65");sky.addColorStop(.38,"#97bbc4");
    sky.addColorStop(.39,"#365760");sky.addColorStop(1,"#172d3b");
    ctx.fillStyle=sky;ctx.fillRect(0,0,w,257);
    const a=heading(j,s),c=Math.cos(a),b=Math.sin(a);
    // One camera follows each state. Projection is computed from the same
    // east/north/up samples as the overhead view and the telemetry download.
    function project(p){
      const x=p[0]-s[0],y=p[1]-s[1],z=p[2]-s[2],depth=118+x*c+y*b;
      if(depth<8)return null;
      return [w/2+(x*b-y*c)*310/depth,99+(34-z)*310/depth];
    }
    for(let k=0;k<13;k++){
      let y=99+10540/(75+k*k*8);
      line([[0,y],[w,y]],"#63828c",1);
    }
    if(scene.boundary_m){
      const edge=project([scene.boundary_m,0,0]);
      if(edge)line([[0,edge[1]],[w,edge[1]]],"#f28c68",4);
    }
    states.forEach((v,k)=>{
      if(!project(v)||!project([v[0]-c*33,v[1]-b*33,v[2]]))return;
      aircraft(k,v,project,scene.actors[k].radius_m);
    });
    ctx.fillStyle="#102738cf";ctx.fillRect(0,0,w,45);
    textAt(scene.actors[j].id+"  /  "+model[scene.actors[j].aircraft]+" · chase",14,30,colors[j],21);
    ctx.restore();
  });
}
