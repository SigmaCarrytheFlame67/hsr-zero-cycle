"use strict";

// The site and the packaged-worker checks use the same starting panels,
// search limits and stage choices. None of these presets include commands.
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
};
function teamOptions(stage) {
  return stage==="pompom" ? teams : {[moa]:"Himeko Nova · Welt",evanescia:teams.evanescia};
}
function gearDefaults(){
  return {mode:"fixed",active:[true,true,true,true],max_subs:40,initial_substats:4,substat_tier:1,speed_tier:-1,compare_eagle:false};
}
function overlap(a,b) {
  const ids=new Set(a.units.map(u=>u.char_id));
  return b.units.filter(u=>ids.has(u.char_id));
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
  const zero=as&&team==="evanescia";
  const job={stage,team,units:structuredClone(catalog.presets[team]),width:as?48:10,
    tech_starter:0,use_tech:[true,true,true,true],global_castorice:false,
    global_sw:false,global_aha:false,global_aha_base_spd:94};
  if(as)Object.assign(job,{buff:"banana",max_av:zero?0:300,forced:[]});
  else {
    job.elite_energy=15;
    if(stage==="swarm-nightmare")job.nemesis=0;
  }
  if(team==="waveflair")job.active_dim_slot=3;
  return {job,gear:gearDefaults(),first:1,attempts:as?(zero?32:8):16,trials:as?500:2000,goal:zero?"first":"repeat"};
}
if(typeof module==="object")module.exports={setupFor,stages,teamOptions,overlap};
