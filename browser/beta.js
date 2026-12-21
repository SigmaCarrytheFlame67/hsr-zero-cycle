"use strict";

const $ = id => document.getElementById(id);
const revision = new URL(document.currentScript.src).search;
const stages = {
  pompom: {name:"King Pom-Pom", label:"King Pom-Pom · Difficulty IV"},
  "swarm-nightmare": {name:"Swarm Nightmare", label:"12-1 · Swarm Nightmare", rotation:1037, eidolon:2, width:24, gear:"card"},
  "lance-of-fury": {name:"Lance of Fury", label:"12-2 · Lance of Fury", rotation:1037, eidolon:2, width:10, gear:"hands"},
  hoolay: {name:"Hoolay", label:"12-1 · Hoolay", rotation:1036, eidolon:0, width:10, gear:"card"},
  yabuli: {name:"Yabuli", label:"12-2 · Yabuli", rotation:1036, eidolon:2, width:10, gear:"card"},
};
const teams = {
  evanescia:"Evanescia · Elation",
  "silver-wolf":"Silver Wolf LV.999 · Elation",
  nova:"Himeko Nova · March 7th",
  waveflair:"Aventurine · Waveflair",
};
const moa = "nova-moc";
const labels = {
  spd:"SPD", cr:"CRIT Rate %", cd:"CRIT DMG %", err:"Energy Regen %", atk:"ATK", hp:"HP",
  defense:"DEF", dmg_bonus:"DMG bonus %", eidolon:"Eidolon", superimposition:"Superimposition",
};
const escapeText = x => String(x ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const icon = id => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
const fmt = (v,d=1) => Number(v).toLocaleString("en-US",{maximumFractionDigits:d});
const pct = v => `${fmt(100*v,2)}%`;
const clone = x => structuredClone(x);
const list = (obj,value) => Object.entries(obj).map(([k,v]) =>
  `<option value="${escapeText(k)}"${String(value)===k?" selected":""}>${escapeText(v)}</option>`).join("");
const field = (id,label,options,value) =>
  `<div class="field"><label for="${id}">${label}</label><select id="${id}" name="${id}">${list(options,value)}</select></div>`;
const numberBox = (id,label,value,min,max,step="any") =>
  `<div class="field"><label for="${id}">${label}</label><input id="${id}" name="${id}" type="number" inputmode="${step===1?"numeric":"decimal"}" min="${min}" max="${max}" step="${step}" value="${value}" required></div>`;
const toggle = (id, label, on, disabled=false) =>
  `<label class="toggle"><input name="${id}" id="${id}" type="checkbox"${on?" checked":""}${disabled?" disabled":""}>${escapeText(label)}</label>`;
const range = (start,end,prefix="") => Object.fromEntries(Array.from({length:end-start+1},(_,i)=>[i+start,prefix+(i+start)]));
const portrait = u => `<img class="portrait" alt="" width="42" height="42" src="icons/${u.char_id}.png">`;
const nameOf = u => u.name || db.names[u.char_id];
const shortName = n => n.replace("Silver Wolf LV.999","Silver Wolf").replace("Himeko • Nova","Himeko Nova").replace("Aeon ★ Aha","Aha").replace("Aventurine • Waveflair","Waveflair").replace("Robin • Summeretto","Summeretto");
const slotNames = () => config.job.units.map(nameOf);
let db, config, worker, last, viewing, editorSlot, busy=false, dirty=false, allEvents=false, toastTimeout;
let lastMoc = "hoolay";

function defaults(stage="pompom", team="evanescia", gear) {
  const as = stage==="pompom";
  const preset=stages[stage];
  if (!as) {
    gear ||= preset.gear;
    const units=clone(db.moc[gear]);
    units[0].eidolon=preset.eidolon;
    const job={stage,team:moa,units,gear,elite_energy:15,width:preset.width,max_traces:true,
      finish_assists:true,avoid_rage:true};
    if(stage==="swarm-nightmare") job.nemesis=0;
    return {job,first:1,attempts:32,trials:2000,goal:"repeat"};
  }
  const zero=team==="evanescia";
  const job={stage,team,units:clone(db.presets[team]),buff:"banana",max_av:zero?0:300,width:48,
    tech_starter:0,use_tech:[true,true,true,true],forced:[],global_castorice:false,global_sw:false,
    global_aha:false,global_aha_base_spd:94};
  if(team==="waveflair")job.active_dim_slot=3;
  return {job,gear:gearDefaults(),first:1,attempts:zero?32:8,trials:500,goal:zero?"first":"repeat"};
}

function renderTeam() {
  $("party").innerHTML=config.job.units.map((u,i)=>`
    <button type="button" data-edit="${i}" class="member" title="Edit ${escapeText(nameOf(u))}’s build">
      ${portrait(u)}
      <span class="identity"><strong>${escapeText(shortName(nameOf(u)))}</strong><small>${escapeText(u.cone || db.cones[u.cone_id])}</small></span>
      <span class="unit-data">E${u.eidolon} <b>S${u.superimposition}</b><small>${tuning(i)?"Target ":""}${fmt(u.spd,3)} SPD</small></span>
      ${icon("edit")}
    </button>`).join("");
}

function renderForm() {
  const {job:j} = config;
  const as = j.stage==="pompom";
  const strict=as&&j.max_av===0;
  if(!as) lastMoc=j.stage;
  for (const el of document.querySelectorAll("[data-stage]")) el.setAttribute("aria-pressed",String((el.dataset.stage==="pompom")===as));
  $("stage").innerHTML=as?list({pompom:stages.pompom.label},j.stage):
    [1037,1036].map(r=>`<optgroup label="4.7 · Rotation ${r}">${list(Object.fromEntries(Object.entries(stages).filter(([,s])=>s.rotation===r).map(([k,s])=>[k,s.label])),j.stage)}</optgroup>`).join("");
  $("stage").disabled=as;
  $("team-select").innerHTML=as?field("team","Team preset",teams,j.team):
    field("gear","Himeko Nova · Welt team", {card:"Showcase relics",hands:"Alternate hands"}, j.gear);
  renderGear();
  renderTeam();
  const asGoals={zero:"Strict 0 AV",fast:"Lowest AV",repeat:"Most repeatable"};
  const mocGoals={first:"First 0-cycle clear",repeat:"Most repeatable"};
  const names=slotNames();
  const targetList=Object.fromEntries(names.map((n,i)=>[String(i),shortName(n)]));
  const pinOptions={"":"Natural RNG",...targetList};
  const goals=as?asGoals:mocGoals;
  if(as&&strict) goals.repeat="Repeatable 0 AV";
  let opts=as?field("buff","Stage buff",Object.fromEntries(db.buffs.map(b=>[b.id,b.id==="auto"?"Try all three":b.name.split(" (")[0]])),j.buff):
      (j.stage==="swarm-nightmare"?field("nemesis","Nemesis target",targetList,j.nemesis):"");
  opts+=field("goal","Search goal",goals,strict&&config.goal==="first"?"zero":config.goal);
  if(as&&(!strict||config.goal==="repeat")) opts+=numberBox("max_av","AV limit",j.max_av,0,2000);
  $("options").innerHTML=`<div class="option-grid">${opts}</div>`;
  let settings=`<div class="pair">
    ${numberBox("first","First seed",config.first,0,2147483647,1)}
    ${numberBox("attempts","Planning seeds",config.attempts,1,10000,1)}
    ${numberBox("width","Beam width",j.width,1,256,1)}
    ${numberBox("trials","Fresh trials",config.trials,1,10000,1)}
  </div>`;
  if(as){
    settings+=field("opening","First enemy hit",pinOptions,j.forced[0]??"");
    settings+=field("tech_starter","Initiator",targetList,j.tech_starter);
    if(j.team==="waveflair")settings+=field("active_dim_slot","Active Dimension",{2:"The Dahlia",3:"Aeon ★ Aha"},j.active_dim_slot);
    settings+=`<h4>Techniques</h4><div class="pair">${names.map((n,i)=>toggle("tech"+i,shortName(n),j.use_tech[i])).join("")}</div>`;
    settings+='<h4>Global passives</h4>';
    const hasAha=j.units.some(u=>u.char_id==="1511");
    const hasSw=j.team==="silver-wolf";
    settings+=toggle("global_castorice","Castorice",j.global_castorice);
    settings+=toggle("global_sw","Silver Wolf LV.999"+(hasSw?" · on team":""),hasSw||j.global_sw,hasSw);
    settings+=toggle("global_aha","Aeon ★ Aha"+(hasAha?" · on team":""),hasAha||j.global_aha,hasAha);
    if (!hasAha&&j.global_aha) settings+=field("global_aha_base_spd","Aha base SPD",{94:"94 · Other cone",106:"106 · S1",108:"108 · S2",110:"110 · S3",112:"112 · S4",114:"114 · S5"},j.global_aha_base_spd);
    if(["silver-wolf","nova"].includes(j.team))settings+=toggle("all_targets","Explore more target combinations",j.all_targets);
  }else{
    settings+=field("elite_energy","Base Energy per elite defeat",{15:"15 Energy",10:"10 Energy"},j.elite_energy);
    settings+=toggle("max_traces","Max traces",j.max_traces);
    settings+=toggle("finish_assists","Use remaining assists",j.finish_assists);
    if(j.stage==="hoolay")settings+=toggle("avoid_rage","Avoid Moon Rage",j.avoid_rage);
  }
  $("settings").innerHTML=settings;
}

function setPreset(stage,team,gear,run=true) {
  if(busy) stop(false);
  config=defaults(stage,team,gear);
  if(last)changed();
  renderForm();
  if(run) search(false);
}

const staleCopy="Setup changed. Run search to update the previous result.";
function disableOldActions(){
  for(const b of $("output").querySelectorAll("button:not([data-display]):not(#copy-steps):not(#download), input, select")) b.disabled=true;
}
function changed() {
  dirty=true;
  disableOldActions();
  $("results").classList.add("dirty");
  $("activity").hidden=false;
  $("activity").textContent=last?staleCopy:"Run search to test the current setup.";
  $("error").hidden=true;
}
function changeSetting(e) {
  const el=e.target, id=el.id;
  const j=config.job;
  if(!el.validity?.valid) return;
  const value=el.type==="checkbox"?el.checked:el.value;
  if(id==="team")return setPreset("pompom",value);
  if(id==="stage")return setPreset(value);
  if(id==="gear")return setPreset(j.stage,moa,value);
  if(id==="gear-mode") {
    config.gear.mode=value;renderGear();renderTeam();changed();return;
  }
  if(/^tune\d$/.test(id)){
    config.gear.active[Number(id.slice(-1))]=value;renderTeam();changed();return;
  }
  if(config.gear&&Object.hasOwn(config.gear,id)){
    config.gear[id]=el.type==="checkbox"?value:Number(value);changed();return;
  }
  if(id==="goal"){
    config.goal=value==="zero"?"first":value;
    if(j.stage==="pompom"){
      if(value==="zero") j.max_av=0;
      else if(value==="fast"&&!j.max_av) j.max_av=300;
    }
    renderForm();
  }else if(id==="opening") j.forced=value===""?[]:[Number(value)];
  else if(/^tech\d$/.test(id)) j.use_tech[Number(id.slice(-1))]=value;
  else if(["first","attempts","trials"].includes(id)) config[id]=Number(value);
  else if(id==="buff") j.buff=value;
  else if(el.type==="checkbox"||["max_av","width","tech_starter","nemesis","active_dim_slot","global_aha_base_spd","elite_energy"].includes(id)){
    j[id]=el.type==="checkbox"?value:Number(value);
    if(id==="global_aha"||id==="max_traces")renderForm();
  }else return;
  changed();
}

function edit(i) {
  if(busy)return;
  editorSlot=i;
  const u=config.job.units[i], as=config.job.stage==="pompom";
  const body=`<div class="head">${portrait(u)}<div><h2 id="editor-title">${escapeText(nameOf(u))}</h2><small>${escapeText(u.cone||db.cones[u.cone_id])}</small></div>
    <button type="button" class="icon-button" id="close-modal" aria-label="Close">${icon("x")}</button></div>`;
  const auto=tuning(i);
  const stats = as?["spd","err","cr","cd","atk","defense","hp","dmg_bonus"]:["spd"];
  const min={cr:0,cd:0,dmg_bonus:0,spd:u.min_spd??30,err:100};
  const max={cr:300,cd:1000,dmg_bonus:500,spd:u.max_spd??400,err:300};
  const choices=(catalog,ids)=>Object.fromEntries([...new Set(ids)].map(id=>[id,catalog[id]||"Mixed"]));
  let fields=field("eidolon","Eidolon",range(0,6,"E"),u.eidolon)+field("superimposition","Light Cone rank",range(1,5,"S"),u.superimposition);
  if(as){
    fields+=field("cavern_id","Cavern set",choices(db.caverns,["110","129","130","133",u.cavern_id]),u.cavern_id);
    fields+=field("planar_id","Planar set",choices(db.planars,["308","310","312","317","325","326","329",u.planar_id]),u.planar_id);
  }
  fields+=stats.map(k=>numberBox(k,k==="spd"&&auto?"Target SPD":labels[k],u[k],min[k]??1,max[k]??50000)).join("");
  $("edit-body").innerHTML=body+`<div class="pair">${fields}</div>${auto?mainStats(u):""}<p class="hint">${auto?"These stats are preferences. The search builds six legal pieces and calculates the actual panel.":as?
    "Use out-of-combat panel stats, including passive stat bonuses. Changing a set or Light Cone rank keeps those numbers fixed. Adjust them to match your build.":
    "SPD is a fixed panel value. The other stats use this party’s relics. Changing SPD tests turn order without checking every roll."}</p>`;
  $("close-modal").onclick=()=>$("editor").close();
  $("editor").showModal();
}

$("edit-form").onsubmit=e=>{
  e.preventDefault();
  const u=config.job.units[editorSlot];
  for(const [k,v] of new FormData(e.target)){
    if(k.startsWith("main_")){
      u.relic_mains||={};u.relic_mains[k.slice(5)]=v;
    }else u[k]=k.endsWith("_id")?v:Number(v);
  }
  $("editor").close();
  renderTeam();changed();
};
$("cancel-edit").onclick=()=>$("editor").close();
$("party").onclick=e=>{const b=e.target.closest("[data-edit]");if(b)edit(Number(b.dataset.edit))};
$("controls").onchange=changeSetting;
$("controls").oninput=e=>{if(e.target.type==="number")changeSetting(e)};
$("reset").onclick=()=>setPreset(config.job.stage,config.job.team);
for (const b of document.querySelectorAll("[data-stage]")) b.onclick=()=>setPreset(b.dataset.stage==="pompom"?"pompom":lastMoc);
