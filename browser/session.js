"use strict";

let parseShared,serializeSetup;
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
function send(payload, message, accept, progress) {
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
        if(d.phase==="paired"){
          $("activity").textContent=`Comparing plans · ${fmt(d.now)} / ${fmt(d.total)} replays`;
          return;
        }
        if(d.phase==="targets"){
          $("activity").textContent=`Testing targeting · hit ${d.now} / ${d.total}`;
          return;
        }
        if(d.phase==="branches"){
          $("activity").textContent=d.step+" · "+Math.floor(100*d.now)+"%";
          return;
        }
        if(d.phase==="floor"){
          const name=teamOptions(d.stage)[d.team].split(" · ")[0];
          $("activity").textContent=`Testing ${d.completed+1} of ${d.total} · ${stages[d.stage].name} · ${name}`;
          return;
        }
        if(d.phase==="compare"){
          $("activity").textContent=`Testing builds · ${fmt(d.completed)} / ${fmt(d.count)} completed`;
          progress?.(d);
          return;
        }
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
    const returnToOpening=!!viewing?.policy,returnToHit=!!viewing?.change,returnToRoll=viewing?.damageTest;
    viewing=null;renderResults();
    if(returnToRoll&&$("roll-check")){
      $("rng").open=true;
      $("roll-check").querySelector(`[data-probe="${returnToRoll.id}"]`)?.scrollIntoView({block:"center"});
    }
    if(returnToHit&&$("hit-check")){
      $("rng").open=true;
      $("hit-check").querySelector("details[open]")?.scrollIntoView({block:"center"});
    }
    if(returnToOpening&&$("opening-panel")){
      $("opening-panel").open=true;
      $("opening-panel").scrollIntoView({block:"start"});
    }
    return;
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

function share() {
  const url=new URL("./",location.href);
  const shared=new URLSearchParams({setup:serializeSetup(last.config)});
  const pair=floorState(last);
  if(pair?.paired)shared.set("other",serializeSetup(pair.other.config));
  url.hash=shared.toString();
  copyText(url.href,viewing?.recovery?"Original setup copied. Download JSON to save the new ending.":viewing?.damageTest?"Setup copied. Open Test damage rolls to view alternate results.":viewing?.change?"Setup copied. Run Test every hit to see target changes.":viewing?.policy?"Setup copied. Use Plan by first hit for the alternate routes.":"Setup link copied");
}
function download() {
  const pair=floorState(last);
  const report={version:1,pairedSide:pair?.paired?pair.other:undefined,revision:new URLSearchParams(revision).get("v")||"local",
    ...last, replay:viewing||undefined};
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+"\n"],{type:"application/json"}));
  const link=document.createElement("a");
  link.href=url;
  link.download=`hsr-${last.job.stage}-${last.job.team}-seed-${viewing?.seed??last.job.seed}.json`;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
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
  ({parseShared,serializeSetup}=setupCodec(db,{stages,teamOptions,dimensionSlots,partner,panelOptions,setupFor,labels,gearModes,lockable,moa}));
  const qs=new URLSearchParams(location.search);
  const shared=new URLSearchParams(location.hash.slice(1)).get("setup");
  const stage=Object.hasOwn(stages,qs.get("stage"))?qs.get("stage"):"pompom";
  const team=Object.hasOwn(teamOptions(stage),qs.get("team"))?qs.get("team"):undefined;
  const sample=!shared&&!team&&stages[stage].other&&qs.get("example")==="fourstar";
  config=sample?fourStarFloor(db,stage).find(c=>c.job.stage===stage):
    team==="party"?starterSetup(db,stage,qs.get("example")):defaults(stage,team);
  const example=qs.get("example");
  if(!shared&&stage==="hoolay"&&(!team||team==="silver-wolf")&&["e0","e0-err"].includes(example)){
    config=e0Hoolay(db,example==="e0-err");
  }
  if(stage==="yabuli"&&config.job.team==="evanescia"&&qs.get("example")==="pace"){
    config.gear.mode="pace";config.goal="first";
  }
  if(stage==="pompom"&&config.job.team==="evanescia"&&qs.get("example")==="sets"){
    config.gear.mode="sets";
  }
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
  }else if(sample)searchFourStar(stage,true);
  else search(false);
}
// A pasted setup can change only the fragment of an already open page.
// Start a fresh session for that link, leaving normal #results navigation alone.
window.addEventListener("hashchange",()=>{
  if(new URLSearchParams(location.hash.slice(1)).has("setup"))location.reload();
});
init().catch(error=>{switchBusy(false);showError(error.message)});
