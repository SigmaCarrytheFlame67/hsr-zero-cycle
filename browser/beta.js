"use strict";

const $ = id => document.getElementById(id);
const revision = new URL(document.currentScript.src).search;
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
const shortName = n => n.replace("Silver Wolf LV.999","Silver Wolf").replace("Himeko • Nova","Himeko Nova").replace("Aeon ★ Aha","Aha").replace("Aventurine • Waveflair","Waveflair").replace("Robin • Summeretto","Summeretto").replace("Dan Heng • Imbibitor Lunae","Imbibitor Lunae").replace("Dan Heng • Permansor Terrae","Dan Heng PT");
const slotNames = () => config.job.units.map(nameOf);
let db, config, worker, last, viewing, editorSlot, busy=false, dirty=false, allEvents=false, toastTimeout;
let lastMoc = "hoolay";

const defaults=(stage,team,gear)=>setupFor(db,stage,team,gear);

function renderTeam() {
  const hint=$("party-help");
  hint.hidden=config.job.team!=="party";
  if(!hint.hidden){
    const high=config.job.units.filter(u=>u.eidolon===6).length;
    hint.textContent=(high?"This team uses "+high+" E6 character"+(high===1?"":"s")+". ":"")+"Open a slot to change characters. Choosing a teammate swaps their positions.";
  }
  $("party").innerHTML=config.job.units.map((u,i)=>`
    <button type="button" data-edit="${i}" class="member" title="Edit ${escapeText(nameOf(u))}’s build">
      ${portrait(u)}
      <span class="identity"><strong>${escapeText(shortName(nameOf(u)))}</strong><small>${escapeText(db.cones[u.cone_id] || u.cone)}</small></span>
      <span class="unit-data">E${u.eidolon} <b>S${u.superimposition}</b><small>${tuning(i)&&config.gear.mode==="pace"?"Turn "+config.gear.pace.slots[i].turns:(tuning(i)?"Target ":"")+fmt(u.spd,3)+" SPD"}</small></span>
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
  $("team-select").innerHTML=field("team","Team preset",teamOptions(j.stage),j.team);
  if(j.team==="party"){
    const options=Object.fromEntries(Object.entries(startersFor(j.stage)).map(([id,[name]])=>[id,name]));
    $("team-select").insertAdjacentHTML("beforeend",field("party-example","Load a sample lineup",{"":"Choose a lineup…",...options},""));
  }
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
  if(j.team===moa)opts+=field("gear","Relic preset",{card:"Showcase relics",hands:"Alternate hands"},j.gear);
  opts+=field("goal","Search goal",goals,strict&&config.goal==="first"?"zero":config.goal);
  if(as&&(!strict||config.goal==="repeat")) opts+=numberBox("max_av","AV limit",j.max_av,0,2000);
  $("options").innerHTML=`<div class="option-grid">${opts}</div>`;
  let settings=`<div class="pair">
    ${numberBox("first","First seed",config.first,0,2147483647,1)}
    ${numberBox("attempts","Planning seeds",config.attempts,1,10000,1)}
    ${numberBox("width","Beam width",j.width,1,256,1)}
    ${numberBox("trials","Fresh trials",config.trials,1,10000,1)}
  </div>`;
  if(!as)settings+=field("elite_energy","Base Energy per elite defeat",{15:"15 Energy",10:"10 Energy"},j.elite_energy);
  if(j.team!==moa){
    if(as)settings+=field("opening","First enemy hit",pinOptions,j.forced[0]??"");
    settings+=field("tech_starter","Initiator",targetList,j.tech_starter);
    if(j.team==="party"){
      const choices=dimensionSlots(db,j);
      if(choices.length){
        const enabled=Object.fromEntries(choices.map(i=>[i,targetList[i]]));
        settings+=field("active_dim_slot","Active Dimension",{"-1":"Auto · "+targetList[choices[0]],...enabled},j.active_dim_slot);
      }
    }
    if(j.team==="waveflair")settings+=field("active_dim_slot","Active Dimension",{2:"The Dahlia",3:"Aeon ★ Aha"},j.active_dim_slot);
    settings+=`<h4>Techniques</h4><div class="pair">${names.map((n,i)=>toggle("tech"+i,shortName(n),j.use_tech[i])).join("")}</div>`;
    if(j.team==="party"&&j.units.some(u=>u.char_id==="1308")){
      settings+=toggle("all_targets","Explore all Rainblade targets",j.all_targets);
      settings+='<p class="hint">After the first hit, Acheron normally favors the most Crimson Knots. Trying every three-hit sequence can slow the search.</p>';
    }
    if(["silver-wolf","nova"].includes(j.team))settings+=toggle("all_targets","Explore more target combinations",j.all_targets);
  }else{
    settings+=toggle("max_traces","Max traces",j.max_traces);
    settings+=toggle("finish_assists","Use remaining assists",j.finish_assists);
    if(j.stage==="hoolay")settings+=toggle("avoid_rage","Avoid Moon Rage",j.avoid_rage);
  }
  if(j.stage==="hoolay"&&j.team===moa){
    settings+=toggle("shared_shadow","Roll Imprisonment on Shadow attacks",j.shared_shadow);
    settings+='<p class="hint">'+(j.shared_shadow?"Uses the common Decaying Shadow model. Control rolls can change later targets.":"Uses the archived Hoolay model. Decaying Shadow does not roll Imprisonment.")+'</p>';
  }
  settings+='<h4>Global passives</h4>';
  const hasAha=j.units.some(u=>u.char_id==="1511");
  const hasSw=j.team==="silver-wolf";
  settings+=toggle("global_castorice","Castorice",j.global_castorice);
  if(j.team==="party"&&as)settings+='<p class="hint">Silver Wolf and Aha have no modeled effect with these characters on this stage.</p>';
  const supportsGlobals=["silver-wolf","nova","waveflair"].includes(j.team)||!as;
  if(supportsGlobals)settings+=toggle("global_sw","Silver Wolf LV.999"+(hasSw?" · on team":""),hasSw||j.global_sw,hasSw);
  if(j.team===moa&&j.stage!=="hoolay")settings+='<p class="hint">This model has no supported control trigger for Silver Wolf.</p>';
  if(supportsGlobals||hasAha)settings+=toggle("global_aha","Aeon ★ Aha"+(hasAha?" · on team":""),hasAha||j.global_aha,hasAha);
  if (!hasAha&&j.global_aha&&supportsGlobals) settings+=field("global_aha_base_spd","Aha base SPD",{94:"94 · Other cone",106:"106 · S1",108:"108 · S2",110:"110 · S3",112:"112 · S4",114:"114 · S5"},j.global_aha_base_spd);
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
  if(id==="team")return setPreset(j.stage,value);
  if(id==="party-example"&&value){
    config=starterSetup(db,j.stage,value);
    if(last)changed();
    renderForm();return search(false);
  }
  if(id==="stage")return openSide(value);
  if(id==="gear")return setPreset(j.stage,moa,value);
  if(id==="gear-mode") {
    config.gear.mode=value;renderGear();renderTeam();changed();return;
  }
  if(/^tune\d$/.test(id)){
    config.gear.active[Number(id.slice(-1))]=value;renderTeam();paceEnabled();changed();return;
  }
  if(id.startsWith("pace-")&&config.gear?.mode==="pace"){
    const [,key,index]=id.split("-");
    if(index!==undefined)config.gear.pace.slots[Number(index)][key]=Number(value);
    else config.gear.pace[key]=el.type==="checkbox"?value:Number(value);
    renderTeam();changed();return;
  }
  if(config.gear&&Object.hasOwn(config.gear,id)){
    config.gear[id]=el.type==="checkbox"?value:Number(value);paceEnabled();changed();return;
  }
  if(id==="goal"){
    config.goal=value==="zero"?"first":value;
    if(j.stage==="pompom"){
      if(value==="zero") j.max_av=0;
      else if(value==="fast"&&!j.max_av) j.max_av=300;
    }
    renderForm();
  }else if(id==="opening") j.forced=value===""?[]:[Number(value)];
  else if(/^tech\d$/.test(id)){
    const slot=Number(id.slice(-1));
    j.use_tech[slot]=value;
    if(j.team==="party"&&db.party.dimension_ids.includes(j.units[slot].char_id)){
      if(j.active_dim_slot===slot&&!value)j.active_dim_slot=-1;
      renderForm();
    }
  }
  else if(["first","attempts","trials"].includes(id)) config[id]=Number(value);
  else if(id==="buff") j.buff=value;
  else if(el.type==="checkbox"||["max_av","width","tech_starter","nemesis","active_dim_slot","global_aha_base_spd","elite_energy"].includes(id)){
    j[id]=el.type==="checkbox"?value:Number(value);
    if(["global_aha","max_traces","shared_shadow"].includes(id))renderForm();
  }else return;
  changed();
}

let editedPanel;
function edit(i, selected=config.job.units[i]) {
  if(busy)return;
  editorSlot=i;
  const {team,units}=config.job, as=team!==moa, custom=team==="party";
  const u=editedPanel=clone(selected);
  const {cones,caverns,planars}=panelOptions(db,team,u);
  const body=`<div class="head">${portrait(u)}<div><h2 id="editor-title">${escapeText(nameOf(u))}</h2><small>${escapeText(db.cones[u.cone_id]||u.cone)}</small></div>
    <button type="button" class="icon-button" id="close-modal" aria-label="Close">${icon("x")}</button></div>`;
  const auto=tuning(i);
  const stats = as?["spd","err","cr","cd","atk","defense","hp","dmg_bonus"]:["spd"];
  if(auto&&config.gear.mode==="pace")stats.shift();
  if(custom)stats.push("ehr","res","healing","be");
  const min={ehr:0,res:0,healing:0,be:0,cr:0,cd:0,dmg_bonus:0,spd:u.min_spd??30,err:100};
  const max={ehr:1000,res:1000,healing:1000,be:1000,cr:300,cd:1000,dmg_bonus:500,spd:u.max_spd??400,err:300};
  const choices=(catalog,ids)=>Object.fromEntries([...new Set(ids)].map(id=>[id,catalog[id]||"Mixed"]));
  let fields=field("eidolon","Eidolon",range(0,6,"E"),u.eidolon)+field("superimposition","Light Cone rank",range(1,5,"S"),u.superimposition);
  if(as){
    fields+=field("cavern_id","Cavern set",choices(db.caverns,caverns),u.cavern_id);
    fields+=field("planar_id","Planar set",choices(db.planars,planars),u.planar_id);
  }
  const swap=custom?field("char_id","Character · slot "+(i+1),Object.fromEntries(db.party.units.map(c=>{
    const pos=units.findIndex(v=>v.char_id===c.char_id);
    return [c.char_id,shortName(c.name)+(pos>=0&&pos!==i?" · swap with slot "+(pos+1):"")];
  })),u.char_id):"";
  const lc=cones.length>1?field("cone_id","Light Cone",choices(db.cones,cones),u.cone_id):"";
  fields+=stats.map(k=>numberBox(k,k==="spd"&&auto?"Target SPD":labels[k],u[k],min[k]??1,max[k]??50000)).join("");
  const optional=as&&!custom?`<details class="extra-panel"${["res","healing","be","ehr"].some(k=>u[k]!=null)?" open":""}>
    <summary>Additional stats ${icon("chevron")}</summary>
    <div class="pair">${["res","healing","be","ehr"].map(k=>`<div class="field"><label for="${k}">${labels[k]}</label><input id="${k}" name="${k}" type="number" inputmode="decimal" min="0" max="1000" step="any" placeholder="Auto" value="${u[k]??""}"></div>`).join("")}</div>
    <p class="hint">Leave blank to use preset assumptions. A fixed Broken Keel panel assumes the bonus unless you enter Effect RES. At least 30% activates it.</p></details>`:"";
  $("edit-body").innerHTML=body+swap+lc+`<p class="hint" id="cone-note" hidden></p><div class="pair">${fields}</div>${optional}${auto?mainStats(u):""}<p class="hint">${auto?"These stats are preferences. The search builds six legal pieces and calculates the actual panel.":as?
    "Use out-of-combat panel stats, including passive stat bonuses. Changing equipment keeps those numbers fixed. Adjust the panel to match your build, or choose Build relics to recalculate it.":
    "SPD is a fixed panel value. The other stats use this party’s relics. Changing SPD tests turn order without checking every roll."}</p>`;
  $("close-modal").onclick=()=>$("editor").close();
  if(custom)$("char_id").onchange=e=>{
    const next=units.find(v=>v.char_id===e.target.value)||partner(db,e.target.value);
    edit(i,next);
    $("char_id").focus();
  };
  if(lc){
    const note=()=>{
      const id=$("cone_id").value;
      const panelOnly=custom&&!db.party.cones.find(c=>c.cone_id===id).effects.length;
      const changed=id!==u.cone_id||Number($("superimposition").value)!==u.superimposition;
      const hints=[];
      if(panelOnly)hints.push("Only base and panel stats are modeled for this Light Cone.");
      if(changed)hints.push(auto?"Generated stats will include the new Light Cone.":"The cone’s effects will change. Enter your new panel stats below or choose Build relics.");
      $("cone-note").hidden=!hints.length;
      $("cone-note").textContent=hints.join(" ");
    };
    $("superimposition").onchange=note;
    $("cone_id").onchange=e=>{
      const id=e.target.value;
      $("superimposition").value=id===u.cone_id?u.superimposition:(id.startsWith("23")?1:5);
      note();
    };
    note();
  }
  if(!$("editor").open)$("editor").showModal();
}

$("edit-form").onsubmit=e=>{
  e.preventDefault();
  const u=editedPanel;
  for(const [k,v] of new FormData(e.target)){
    if(v===""){delete u[k];continue}
    if(k.startsWith("main_")){
      u.relic_mains||={};u.relic_mains[k.slice(5)]=v;
    }else u[k]=k.endsWith("_id")?v:Number(v);
  }
  putMember(config,editorSlot,u);
  $("editor").close();
  renderForm();changed();
};
$("cancel-edit").onclick=()=>$("editor").close();
$("party").onclick=e=>{const b=e.target.closest("[data-edit]");if(b)edit(Number(b.dataset.edit))};
$("controls").onchange=changeSetting;
$("controls").oninput=e=>{if(e.target.type==="number")changeSetting(e)};
$("reset").onclick=()=>setPreset(config.job.stage,config.job.team);
for (const b of document.querySelectorAll("[data-stage]")) b.onclick=()=>openSide(b.dataset.stage==="pompom"?"pompom":lastMoc);
