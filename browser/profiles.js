"use strict";

// The site and the packaged-worker checks use the same starting panels,
// search limits and stage choices. None of these presets include commands.
const labels = {
  ehr:"Effect Hit Rate %", res:"Effect RES %", healing:"Healing %", be:"Break Effect %", spd:"SPD", cr:"CRIT Rate %", cd:"CRIT DMG %", err:"Energy Regen %", atk:"ATK", hp:"HP",
  defense:"DEF", dmg_bonus:"DMG bonus %", eidolon:"Eidolon", superimposition:"Superimposition",
};
const gearModes={fixed:"Fixed SPD",target:"Build relics",nearby:"Tune SPD",wide:"Wide tuning"};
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
  party:"Build a team · 8 characters",
};
function teamOptions(stage) {
  if(stage==="pompom")return teams;
  const {party,...featured}=teams;
  return {[moa]:"Himeko Nova · Welt",...featured};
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
    team==="evanescia"?[signature[u.char_id],"21064"]:[u.cone_id];
  return {cones,
    caverns:[...new Set([...(custom?["101","102","108","110","112","114","121","122","124","130","131","mixed"]:["110","129","130","133"]),u.cavern_id])],
    planars:[...new Set([...(custom?["301","302","306","308","309","310","311","312","314","317","319","320","328","mixed"]:["308","310","312","317","325","326","329"]),u.planar_id])]};
}
// Choosing a teammate already in another slot swaps both builds. Techniques
// and tuning locks travel with them, while hit pins and initiators use slots.
function putMember(config,slot,panel) {
  const j=config.job;
  if(j.team==="party"){
    const from=j.units.findIndex(u=>u.char_id===panel.char_id);
    if(from>=0&&from!==slot) {
      j.units[from]=j.units[slot];
      for(const values of [j.use_tech,config.gear.active]){
        [values[from],values[slot]]=[values[slot],values[from]];
      }
    }
  }
  j.units[slot]=panel;
}
function gearDefaults(){
  return {mode:"fixed",active:[true,true,true,true],max_subs:40,initial_substats:4,substat_tier:1,speed_tier:-1,compare_eagle:false};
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
      finish_assists:true,avoid_rage:true};
    if(stage==="swarm-nightmare")job.nemesis=0;
    return {job,first:1,attempts:32,trials:2000,goal:"repeat"};
  }
  const zero=as&&team==="evanescia", custom=team==="party";
  const units=custom?catalog.party.default_ids.map(id=>partner(catalog,id)):structuredClone(catalog.presets[team]);
  const job={stage,team,units,width:custom?24:as?48:10,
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
  if(custom)return {job,gear:gearDefaults(),first:1,attempts:16,trials:500,goal:"fast"};
  return {job,gear:gearDefaults(),first:1,attempts:as?(zero?32:8):team==="evanescia"?16:24,trials:as?500:2000,goal:zero?"first":"repeat"};
}
if(typeof module==="object")module.exports={setupFor,stages,teamOptions,overlap,putMember,partner,partnerPreset,panelOptions,gearModes,lockable,labels,moa};
