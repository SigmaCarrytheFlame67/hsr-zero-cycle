"use strict";

// The site and the packaged-worker checks use the same starting panels,
// search limits and stage choices. None of these presets include commands.
const labels = {
  ehr:"Effect Hit Rate %", res:"Effect RES %", healing:"Healing %", be:"Break Effect %", spd:"SPD", cr:"CRIT Rate %", cd:"CRIT DMG %", err:"Energy Regen %", atk:"ATK", hp:"HP",
  defense:"DEF", dmg_bonus:"DMG bonus %", eidolon:"Eidolon", superimposition:"Superimposition",
};
const gearModes={fixed:"Fixed SPD",target:"Build relics",sets:"Auto sets",nearby:"Tune SPD",wide:"Wide tuning",pace:"AV breakpoints"};
const commonMains={auto:"Auto",atk:"ATK %",hp:"HP %",def:"DEF %"};
const lockable={
  body:{...commonMains,cr:"CRIT Rate",cd:"CRIT DMG",heal:"Healing",ehr:"Effect Hit Rate"},
  feet:{...commonMains,spd:"SPD"},sphere:{...commonMains,element:"Elemental DMG"},
  rope:{...commonMains,err:"Energy Regen",be:"Break Effect"},
};

const moa = "nova-moc";
const stages = {
  pompom: {name:"King Pom-Pom", label:"King Pom-Pom · Difficulty IV"},
  "swarm-nightmare": {name:"Swarm Nightmare", label:"12-1 · Swarm Nightmare", rotation:1037, other:"lance-of-fury", eidolon:2, width:24, gear:"card", defaultTeam:"evanescia"},
  "lance-of-fury": {name:"Lance of Fury", label:"12-2 · Lance of Fury", rotation:1037, other:"swarm-nightmare", eidolon:2, width:10, gear:"hands", defaultTeam:moa},
  hoolay: {name:"Hoolay", label:"12-1 · Hoolay", rotation:1036, other:"yabuli", eidolon:0, width:10, gear:"card", defaultTeam:moa},
  yabuli: {name:"Yabuli", label:"12-2 · Yabuli", rotation:1036, other:"hoolay", eidolon:2, width:10, gear:"card", defaultTeam:"evanescia"},
};
const teams = {
  evanescia:"Evanescia · Elation",
  "silver-wolf":"Silver Wolf LV.999 · Elation",
  nova:"Himeko Nova · March 7th",
  waveflair:"Aventurine · Waveflair",
  party:"Build a team · 17 characters",
};
function teamOptions(stage) {
  if(stage==="pompom")return teams;
  return {[moa]:"Himeko Nova · Welt",...teams};
}
function dimensionSlots(db,j){
  return j.units.flatMap((u,i)=>db.party.dimension_ids.includes(u.char_id)&&j.use_tech[i]?[i]:[]);
}
function partner(db,id) {
  const panel=db.party.units.find(u=>u.char_id===id);
  if(!panel)throw new Error("This character is unavailable for custom parties.");
  return {...panel,percent_points:true};
}
function panelOptions(db,team,u) {
  const custom=team==="party";
  const signature={"1505":"23058","1502":"23054","1511":"23065","1503":"23055"};
  const cones=custom?db.party.cones.filter(c=>c.path===u.path).map(c=>c.cone_id):
    team==="evanescia"?[signature[u.char_id],"21064"]:
    team===moa?[u.cone_id]:(db.supported_cones?.[u.char_id]||[u.cone_id]);
  return {cones,
    caverns:[...new Set([...(custom?["101","102","108","110","112","114","121","122","124","130","131",...(u.char_id==="1414"?["103","128"]:[]),"mixed"]:["110","129","130","133",...(u.char_id==="1512"?["127"]:[])]),u.cavern_id])],
    planars:[...new Set([...(custom?["301","302","306","308","309","310","311","312","314","317","319","320","326","328","mixed"]:["308","310","312","317","325","326","329"]),u.planar_id])]};
}
// Choosing a teammate already in another slot swaps both builds. Techniques
// and tuning locks travel with them, while hit pins and initiators use slots.
function putMember(config,slot,panel) {
  const j=config.job;
  if(j.team==="party"){
    const from=j.units.findIndex(u=>u.char_id===panel.char_id);
    const dim=j.active_dim_slot;
    if(from>=0&&from!==slot) {
      if(dim===from)j.active_dim_slot=slot;
      else if(dim===slot)j.active_dim_slot=from;
      j.units[from]=j.units[slot];
      for(const values of [j.use_tech,config.gear.active,config.gear.pace.slots]){
        [values[from],values[slot]]=[values[slot],values[from]];
      }
    }else if(from<0&&dim===slot)j.active_dim_slot=-1;
  }
  j.units[slot]=panel;
  if(j.team==="party"&&!j.units.some(u=>u.char_id==="1308"))delete j.all_targets;
}
function gearDefaults(){
  return {mode:"fixed",active:[true,true,true,true],max_subs:40,initial_substats:4,substat_tier:1,speed_tier:-1,compare_eagle:false,
    pace:{deadline:150,entry:true,slower:false,slots:Array.from({length:4},()=>({turns:2,eagle:0,bonus:0}))}};
}
// Carry over set IDs only. Keep editable targets, main-stat locks, search
// limits and untouched teammates. The next search regenerates the pieces.
function keepSets(source,units){
  const next=structuredClone(source);
  next.gear.mode="target";
  next.gear.compare_eagle=false;
  next.job.units.forEach((u,i)=>{
    if(!next.gear.active[i])return;
    for(const k of ["cavern_id","planar_id"])u[k]=units[i][k];
  });
  return next;
}
function overlap(a,b) {
  const ids=new Set(a.units.map(u=>u.char_id));
  return b.units.filter(u=>ids.has(u.char_id));
}
function partnerPreset(catalog,job){
  const stage=stages[job.stage].other;
  if(!stage)return;
  // The featured Himeko pairs struggle with Yabuli's second barrier.
  // Prefer another compatible Elation preset before falling back to them.
  const choices=[stages[stage].defaultTeam,"silver-wolf","waveflair","evanescia",...Object.keys(teamOptions(stage))];
  return choices.find(team=>!overlap(job,setupFor(catalog,stage,team).job).length);
}
function setupFor(catalog,stage="pompom",team,gear) {
  const as=stage==="pompom";
  const preset=stages[stage];
  team ||= preset.defaultTeam||"evanescia";
  if(!Object.hasOwn(teamOptions(stage),team))throw new Error("Choose an available lineup for this encounter.");
  if(team===moa) {
    gear ||= preset.gear;
    const units=structuredClone(catalog.moc[gear]);
    units[0].eidolon=preset.eidolon;
    const job={stage,team,units,gear,elite_energy:15,width:preset.width,max_traces:true,
      finish_assists:true,avoid_rage:true,global_castorice:false,
      global_sw:false,global_aha:false,global_aha_base_spd:94};
    if(stage==="hoolay")job.shared_shadow=false;
    if(stage==="swarm-nightmare")job.nemesis=0;
    return {job,first:1,attempts:32,trials:2000,goal:"repeat"};
  }
  const zero=as&&team==="evanescia", custom=team==="party";
  const customIds=stage==="lance-of-fury"?["1509","1014","1403","1306"]:catalog.party.default_ids;
  const units=custom?customIds.map(id=>partner(catalog,id)):structuredClone(catalog.presets[team]);
  if(custom&&stage==="swarm-nightmare")for(const u of units)u.eidolon=2;
  if(custom&&stage==="yabuli")units.forEach((u,i)=>u.eidolon=[6,6,1,2][i]);
  const job={stage,team,units,width:as?(custom?24:48):10,
    tech_starter:0,use_tech:[true,true,true,true],global_castorice:false,
    global_sw:false,global_aha:false,global_aha_base_spd:94};
  for(const unit of job.units)unit.percent_points=true;
  if(as)Object.assign(job,{buff:"banana",max_av:zero?0:300,forced:[]});
  else {
    job.elite_energy=15;
    if(stage==="swarm-nightmare")job.nemesis=0;
  }
  if(team==="waveflair")job.active_dim_slot=3;
  if(stage==="hoolay"&&team==="nova")job.width=12;
  if(custom){
    job.active_dim_slot=-1;
    return {job,gear:gearDefaults(),first:1,attempts:as?16:12,trials:as?500:2000,goal:as?"fast":"repeat"};
  }
  return {job,gear:gearDefaults(),first:1,attempts:as?(zero?32:8):team==="evanescia"?16:24,trials:as?500:2000,goal:zero?"first":"repeat"};
}
// Each starter is a roster and a search budget. No seed from a saved win
// and no combat inputs are attached to the starter.
const startingTeams={
  souldragon:["Archer · Rin, Sparkle, Dan Heng PT",["1015","1508","1306","1414"],300],
  archer:["Archer · Rin, Tribbie, Sparkle",["1015","1508","1403","1306"],300],
  boots:["Archer · build four SPD boots",["1015","1508","1403","1306"],300],
  acheron:["Archer · Rin, Acheron, Huohuo",["1015","1508","1308","1217"],800],
  ashveil:["Archer · Rin, Ashveil, Huohuo",["1015","1508","1504","1217"],500],
  welt:["Archer · Rin, Tribbie, Welt",["1015","1508","1403","1004"],350],
  ruan:["Archer · Rin, Ruan Mei, Huohuo",["1015","1508","1303","1217"],500],
  cerydra:["Archer · Rin, Cerydra, Huohuo",["1015","1508","1412","1217"],600],
  seele:["Archer · Rin, Seele, Huohuo",["1015","1508","1102","1217"],800],
  saber:["Gilgamesh · Saber, Tribbie, Huohuo",["1509","1014","1403","1217"],850],
  pela:["Archer · Rin, Pela, Huohuo",["1015","1508","1106","1217"],650],
  tingyun:["Archer · Rin, Tingyun, Huohuo",["1015","1508","1202","1217"],650]
};
function startersFor(stage){
  if(stage!=="lance-of-fury")return startingTeams;
  return {...startingTeams,
    acheron:["Archer · Rin, Sparkle, Acheron",["1015","1508","1306","1308"]],
    ashveil:["Ashveil · Archer, Rin, Sparkle",["1504","1015","1508","1306"]]};
}
function starterSetup(db,stage,id){
  const c=setupFor(db,stage,"party");
  const available=startersFor(stage);
  if(!Object.hasOwn(available,id))return c;
  const [,ids,limit]=available[id];
  c.job.units=ids.map(key=>partner(db,key));
  if(stage==="pompom"){
    c.job.max_av=limit;
    if(id!=="archer"){c.job.width=12;c.attempts=8;}
  }
  if(id==="souldragon"){
    if(stage==="pompom")c.job.width=8;
    if(["swarm-nightmare","lance-of-fury"].includes(stage))c.job.units.forEach(u=>u.eidolon=2);
  }
  if(id==="acheron"||id==="ashveil"){
    if(stage==="pompom")c.job.width=15;
    if(stage==="lance-of-fury"){
      c.job.width=id==="acheron"?20:12;
      if(id==="acheron")c.job.units.forEach((u,i)=>u.eidolon=[2,2,2,1][i]);
    }
  }
  if(id==="boots"){
    c.gear.mode="target";
    c.job.units.forEach((u,i)=>{
      u.spd=[161,161,132,175][i];
      u.relic_mains={feet:"spd"};
      if(i===1)u.cr=95;
    });
    if(stage==="pompom"){c.job.width=32;c.attempts=16;}
  }
  return c;
}
// Compare a single main stat change with a new search on each side of it.
function e0Hoolay(db,energy=false){
  const c=setupFor(db,"hoolay","silver-wolf");
  const cones=["21065","21066","21064","22007"];
  c.job.units.forEach((u,i)=>Object.assign(u,{eidolon:0,cone_id:cones[i],superimposition:5}));
  const [wolf,,sparxie,pearl]=c.job.units;
  Object.assign(wolf,{cr:95,cd:222,relic_mains:{feet:"spd",rope:"atk"}});
  Object.assign(sparxie,{cr:95,cd:189});
  if(energy)sparxie.relic_mains={rope:"err"};
  Object.assign(pearl,{cr:72,cd:167,relic_mains:{feet:"spd",body:"cr",sphere:"atk",rope:"err"}});
  Object.assign(c.gear,{mode:"target",max_subs:35});
  c.job.width=14;
  c.attempts=16;
  return c;
}

// Both rotations use this one roster with identical investment, panel
// targets and main locks. Never include a path or preselected winning seed.
function fourStarFloor(db,stage){
  if(!stages[stage]?.other)throw new Error("Choose a Floor 12 encounter.");
  const pair=stages[stage].rotation===1036?["hoolay","yabuli"]:["swarm-nightmare","lance-of-fury"];
  return pair.map(side=>{
    const wave=side==="hoolay"||side==="lance-of-fury";
    const c=setupFor(db,side,wave?"waveflair":"silver-wolf");
    const slots=wave?[
      [2,"21065",3,{cr:98,cd:195,be:24,relic_mains:{rope:"err",sphere:"atk"}}],
      [0,"21052",5,{hp:6500,relic_mains:{body:"cd",feet:"spd"}}],
      [0,"21015",5,{be:225,relic_mains:{rope:"err",feet:"spd"}}],
      [0,"22007",5,{cr:75,cd:215,relic_mains:{rope:"atk",sphere:"atk"}}],
    ]:[
      [2,"21065",4],[1,"21064",5],[0,"21066",5],[1,"21064",5],
    ];
    slots.forEach(([eidolon,cone_id,superimposition,preferences],i)=>{
      Object.assign(c.job.units[i],{eidolon,cone_id,superimposition},preferences);
    });
    // Aha and Silver Wolf are both on the account. Aha uses a four-star cone.
    Object.assign(c.job,{global_sw:true,global_aha:true,global_aha_base_spd:94});
    Object.assign(c.gear,{mode:"target",max_subs:35});
    c.attempts=16;
    return c;
  });
}

// Both sides use the very same planning, selection and reporting blocks.
// Each team needs just one search even when several partners are compatible.
function floorSettings(job,from){
  // An on-team character has their own passive automatically. Only carry
  // account switches a player chose, never infer their other characters.
  if(from){
    for(const key of ["global_castorice","global_sw","global_aha","global_aha_base_spd","shared_shadow","elite_energy"]){
      if(Object.hasOwn(job,key)&&Object.hasOwn(from,key))job[key]=from[key];
    }
  }
  return job;
}
function floorSetups(db,stage,anchor=null,settings=anchor?.job){
  const s=stages[stage];
  if(!s?.other)throw new Error("Select a Floor 12 encounter.");
  if(anchor&&anchor.job.stage!==stage)throw new Error("A locked team belongs to the selected side.");
  const jobs=[];
  for(const key of [stage,s.other]){
    if(anchor&&key===stage)continue;
    for(const team of Object.keys(teamOptions(key))){
      const c=setupFor(db,key,team);
      if(anchor&&overlap(anchor.job,c.job).length)continue;
      floorSettings(c.job,settings);
      c.first=1;c.attempts=32;c.goal="repeat";c.trials=2000;
      jobs.push(c);
    }
  }
  return jobs;
}
function compatiblePairs(stage,records){
  if(!stages[stage]?.other)throw new Error("A Floor 12 rotation is required.");
  const side=stages[stage].label.startsWith("12-1")?stage:stages[stage].other;
  const other=stages[side].other;
  const valid=(s,r)=>r.job.stage===s&&r.result.status==="clear"&&r.result.waves?.length===2&&
    r.result.waves.every(av=>Number.isFinite(av)&&av>=0&&av<150);
  const results=[];
  for(const a of records.filter(r=>valid(side,r))){
    for(const b of records.filter(r=>valid(other,r))){
      if(overlap(a.job,b.job).length)continue;
      const pair=[a,b],ranks=pair.flatMap(r=>r.job.units.map(u=>u.eidolon));
      const rates=pair.map(r=>r.stats.tuning?r.stats.ranked/r.stats.tuning:1);
      // A pinned side is already selected. If its rank sample has no wins,
      // prefer the partner with the stronger independent ranking sample.
      results.push({pair,score:rates[0]*rates[1],sum:rates[0]+rates[1],
        cost:ranks.reduce((x,y)=>x+y,0),worst:Math.max(...a.result.waves,...b.result.waves)});
    }
  }
  // Fresh replay rates are displayed only. They never choose a pair.
  return results.sort((a,b)=>b.score-a.score||b.sum-a.sum||a.cost-b.cost||a.worst-b.worst);
}
if(typeof module==="object")module.exports={e0Hoolay,fourStarFloor,keepSets,setupFor,starterSetup,startingTeams,startersFor,dimensionSlots,floorSetups,floorSettings,compatiblePairs,stages,teamOptions,overlap,putMember,partner,partnerPreset,panelOptions,gearModes,lockable,labels,moa};
