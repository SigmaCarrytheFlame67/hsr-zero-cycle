"use strict";

function showError(message) {
  $("error").textContent=message;
  $("error").hidden=false;
}
function toast(message) {
  clearTimeout(toastTimeout);
  $("toast").textContent=message;
  $("toast").hidden=false;
  toastTimeout=setTimeout(()=>{$("toast").hidden=true},2800);
}
function switchBusy(on, message="") {
  busy=on;
  if(!on && dirty && last && !message)message=staleCopy;
  $("controls").disabled=on||!config;
  $("run").disabled=on||!config;
  $("reset").disabled=on||!config;
  $("run").hidden=on;
  $("stop").hidden=!on;
  $("progress").hidden=!on;
  $("activity").hidden=!message;
  $("activity").textContent=message;
  $("output").inert=on;
  if(!on&&dirty&&last)disableOldActions();
  $("results").setAttribute("aria-busy",String(on));
  if(on){
    $("progress").removeAttribute("value");
    $("error").hidden=true;
  }
}

function stop(announce=true) {
  worker?.terminate();
  worker=null;
  switchBusy(false,announce?"Search stopped. Previous results are unchanged.":"");
}
function send(payload, message, accept) {
  if(busy)return;
  switchBusy(true,message);
  const fail=msg=>{
    stop(false);
    showError(msg || "The engine could not start. Check your connection and try again.");
  };
  try {
    worker ||= new Worker("planner-worker.js"+revision);
    worker.onerror=e=>fail(e.message);
    worker.onmessageerror=()=>fail("The result could not be read.");
    worker.onmessage=({data:d})=>{
      if(d.type==="progress"){
        $("progress").value=d.now/d.total;
        $("activity").textContent=d.phase==="plan"?
          `Searching ${fmt(d.now)} / ${fmt(d.total)} · ${fmt(d.expanded)} actions explored`:
          `Replaying the same inputs · ${fmt(d.now)} / ${fmt(d.total)} fresh trials`;
      }else if(d.type==="complete"){
        switchBusy(false);
        try{accept(d.data)}catch(error){fail(error.message)}
      }else fail(d.error);
    };
    worker.postMessage(payload);
  } catch(error){fail(error.message)}
}
function search(scroll=true) {
  if(!config||busy)return;
  if(!$("setup").reportValidity())return;
  if(scroll&&window.matchMedia("(max-width: 880px)").matches)$("results").scrollIntoView({block:"start"});
  const copy=clone(config);
  send({task:"plan",...copy},"Searching for a rotation from scratch…",data=>{
    last={...data,config:copy};
    runs.set(last.job.stage,last);
    viewing=null;allEvents=false;dirty=false;
    $("results").classList.remove("dirty");
    $("activity").hidden=true;
    renderResults();
  });
}

function replay(seed,adjusted=false) {
  if(busy||!last||dirty)return;
  if(!Number.isInteger(seed)||seed<0||seed>2147483647){toast("Choose an integer seed between 0 and 2147483647.");return}
  if(!adjusted&&seed===last.job.seed){
    viewing=null;renderResults();return;
  }
  const path=adjusted?last.audit?.examples.find(e=>e.seed===seed)?.path:last.result.path;
  if(!path)return;
  send({task:"replay",job:last.job,path,seed},"Replaying the same inputs…",result=>{
    viewing={...result,adjusted};renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}

function testPin(i) {
  if(!last||busy||dirty)return;
  const forced=i===null?[]:[i];
  const job={...last.job,forced};
  const v=last.result.verification;
  send({task:"verify",job,path:last.result.path,first:v.first,count:v.count},"Testing the first enemy hit…",s=>{
    const target=i===null?"Natural targeting":shortName(nameOf(job.units[i]))+" hit first";
    $("pin-stats").textContent=`${target} · ${fmt(s.clears)} / ${fmt(s.count)} clears (${pct(s.clears/s.count)})`;
  });
}

async function copyText(text,message) {
  try{
    await navigator.clipboard.writeText(text);toast(message);
  }catch{
    const area=document.createElement("textarea");
    area.value=text; area.setAttribute("readonly","");area.className="copy-fallback";
    document.body.append(area);area.select();
    try{
      if(!document.execCommand("copy"))throw new Error("copy");
      toast(message);
    }catch{window.prompt("Copy this text",text)}
    area.remove();
  }
}

// Link only edited setup fields. Preset data stays in the versioned catalog.
function serializeSetup(source) {
  const j=source.job;
  const origin=defaults(j.stage,j.team,j.gear);
  const delta=(a,b)=>Object.fromEntries(Object.entries(a).filter(([k,v])=>
    JSON.stringify(v)!==JSON.stringify(b?.[k])));
  const out=delta(source,origin);
  out.job={...delta(j,origin.job),stage:j.stage,team:j.team,gear:j.gear,
    units:j.units.map((u,i)=>({...delta(u,origin.job.units[i]),char_id:u.char_id,cone_id:u.cone_id}))};
  return JSON.stringify(out);
}
function share() {
  const url=new URL("./",location.href);
  const shared=new URLSearchParams({setup:serializeSetup(last.config)});
  const pair=floorState(last);
  if(pair?.paired)shared.set("other",serializeSetup(pair.other.config));
  url.hash=shared.toString();
  copyText(url.href,"Setup link copied");
}
function download() {
  const pair=floorState(last);
  const report={version:1,pairedSide:pair?.paired?pair.other:undefined,revision:new URLSearchParams(revision).get("v")||"local",
    ...last, replay:viewing||undefined};
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+"\n"],{type:"application/json"}));
  const link=document.createElement("a");
  link.href=url;
  link.download=`hsr-${last.job.stage}-${last.job.team}-seed-${last.job.seed}.json`;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function parseShared(raw) {
  if(raw.length>24000)throw new Error("The shared setup is too long.");
  const saved=JSON.parse(raw);
  const j=saved.job;
  if(!j||!Object.hasOwn(stages,j.stage)||!Object.hasOwn(teamOptions(j.stage),j.team)) throw new Error("Unknown shared encounter or team.");
  const fresh=defaults(j.stage,j.team,["card","hands"].includes(j.gear)?j.gear:undefined);
  // Only round-trip editable scalar controls. Never import paths or results.
  for(const key of ["attempts","first","trials"])if(Number.isInteger(saved[key]))fresh[key]=saved[key];
  if(["first","fast","repeat"].includes(saved.goal))fresh.goal=saved.goal;
  for(const key of Object.keys(fresh.job)){
    if(["units","stage","team","gear"].includes(key))continue;
    const v=j[key];
    if(typeof fresh.job[key]==="boolean"&&typeof v==="boolean")fresh.job[key]=v;
    if(typeof fresh.job[key]==="number"&&Number.isFinite(v))fresh.job[key]=v;
  }
  if(j.team!==moa){
    if(j.stage==="pompom"&&["banana","magic","empire","auto"].includes(j.buff))fresh.job.buff=j.buff;
    if(Array.isArray(j.use_tech)&&j.use_tech.length===4&&j.use_tech.every(v=>typeof v==="boolean"))fresh.job.use_tech=j.use_tech;
    if(j.stage==="pompom"&&Array.isArray(j.forced)&&[0,1,2,3].includes(j.forced[0]))fresh.job.forced=[j.forced[0]];
    if(j.all_targets===true)fresh.job.all_targets=true;
    const g=saved.gear;
    if(g&&Object.hasOwn(gearModes,g.mode)){
      fresh.gear.mode=g.mode;
      for(const key of ["max_subs","initial_substats","speed_tier","substat_tier"]){
        if(Number.isInteger(g[key]))fresh.gear[key]=g[key];
      }
      if(Array.isArray(g.active)&&g.active.length===4&&g.active.every(x=>typeof x==="boolean"))fresh.gear.active=g.active;
      fresh.gear.compare_eagle=g.compare_eagle===true;
    }
  }
  fresh.job.units.forEach((u,i)=>{
    const v=j.units?.[i];
    if(v?.char_id!==u.char_id||v?.cone_id!==u.cone_id)throw new Error("This link uses a different lineup.");
    for(const k of Object.keys(labels)){
      if(Object.hasOwn(u,k)&&Number.isFinite(v[k]))u[k]=v[k];
    }
    if(j.team!==moa){
      if(["110","129","130","133"].includes(v.cavern_id))u.cavern_id=v.cavern_id;
      if(["308","310","312","317","325","326","329"].includes(v.planar_id))u.planar_id=v.planar_id;
      if(v.relic_mains){
        u.relic_mains={};
        for(const [slot,opts] of Object.entries(lockable)){
          const value=v.relic_mains[slot];
          if(Object.hasOwn(opts,value))u.relic_mains[slot]=value;
        }
      }
    }
  });
  return fresh;
}

$("setup").onsubmit=e=>{e.preventDefault();search()};
$("stop").onclick=()=>stop();
function largeSetup(c){
  return c.attempts>64||c.trials>2500||c.job.width>64||c.job.all_targets||
    (c.gear&&c.gear.mode!=="fixed")||c.job.buff==="auto";
}
async function init(){
  const response=await fetch("beta.json"+revision);
  if(!response.ok)throw new Error("Could not load the team catalog. Please reload the page.");
  db=await response.json();
  const qs=new URLSearchParams(location.search);
  const shared=new URLSearchParams(location.hash.slice(1)).get("setup");
  const stage=Object.hasOwn(stages,qs.get("stage"))?qs.get("stage"):"pompom";
  const team=Object.hasOwn(teamOptions(stage),qs.get("team"))?qs.get("team"):undefined;
  config=defaults(stage,team);
  if(shared){
    try{
      const parsed=parseShared(shared);
      const next=new URLSearchParams(location.hash.slice(1)).get("other");
      if(next){
        const other=parseShared(next);
        if(stages[parsed.job.stage].other!==other.job.stage||overlap(parsed.job,other.job).length)throw new Error("Invalid pair");
        otherSetups.set(other.job.stage,other);
      }
      config=parsed;
    }catch(e){showError("The shared setup was invalid. The standard team is loaded instead.");}
  }
  renderForm();
  switchBusy(false);
  // A manually shared large search should never monopolize a visitor's tab.
  if(shared&&(largeSetup(config)||$("error").hidden===false)){
    $("activity").textContent="Review the setup and run the search when ready.";
    $("activity").hidden=false;
  }else search(false);
}
init().catch(error=>{switchBusy(false);showError(error.message)});
