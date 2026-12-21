"use strict";

// Keep links declarative. Only fields which can be edited on the page
// may override the catalog, and decoded jobs are validated before use.
function setupCodec(db,profiles) {
  const {stages,teamOptions,dimensionSlots,partner,panelOptions,setupFor,labels,gearModes,lockable,moa}=profiles;
  const defaults=(stage,team,gear)=>setupFor(db,stage,team,gear);

  // Link only edited setup fields. Preset data stays in the versioned catalog.
  function serializeSetup(source) {
    const j=source.job;
    const origin=defaults(j.stage,j.team,j.gear);
    const delta=(a,b)=>Object.fromEntries(Object.entries(a).filter(([k,v])=>
      JSON.stringify(v)!==JSON.stringify(b?.[k])));
    const out=delta(source,origin);
    out.job={...delta(j,origin.job),stage:j.stage,team:j.team,gear:j.gear,
      units:j.units.map((u,i)=>({...delta(u,j.team==="party"?partner(db,u.char_id):origin.job.units[i]),char_id:u.char_id,cone_id:u.cone_id}))};
    return JSON.stringify(out);
  }

  function parseShared(raw) {
    if(raw.length>24000)throw new Error("The shared setup is too long.");
    const saved=JSON.parse(raw);
    const j=saved.job;
    if(!j||!Object.hasOwn(stages,j.stage)||!Object.hasOwn(teamOptions(j.stage),j.team)) throw new Error("Unknown shared encounter or team.");
    if(!Array.isArray(j.units)||j.units.length!==4||new Set(j.units.map(u=>u.char_id)).size!==4)throw new Error("Choose four different characters.");
    const fresh=defaults(j.stage,j.team,["card","hands"].includes(j.gear)?j.gear:undefined);
    if(j.team==="party")fresh.job.units=j.units.map(u=>partner(db,u.char_id));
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
      if((["silver-wolf","nova"].includes(j.team)||j.team==="party"&&fresh.job.units.some(u=>u.char_id==="1308"))&&typeof j.all_targets==="boolean")fresh.job.all_targets=j.all_targets;
      const g=saved.gear;
      if(g&&Object.hasOwn(gearModes,g.mode)){
        fresh.gear.mode=g.mode;
        for(const key of ["max_subs","initial_substats","speed_tier","substat_tier"]){
          if(Number.isInteger(g[key]))fresh.gear[key]=g[key];
        }
        if(Array.isArray(g.active)&&g.active.length===4&&g.active.every(x=>typeof x==="boolean"))fresh.gear.active=g.active;
        fresh.gear.compare_eagle=g.compare_eagle===true;
        if(g.pace){
          const pace=fresh.gear.pace, src=g.pace;
          if(Number.isFinite(src.deadline))pace.deadline=src.deadline;
          for(const key of ["entry","slower"])if(typeof src[key]==="boolean")pace[key]=src[key];
          if(src.slots!==undefined){
            if(!Array.isArray(src.slots)||src.slots.length!==4)throw new Error("Expected four action targets.");
            pace.slots.forEach((slot,i)=>{
              for(const key of ["turns","bonus","eagle"]){
                if(Number.isFinite(src.slots[i]?.[key]))slot[key]=src.slots[i][key];
              }
            });
          }
        }
      }
    }
    fresh.job.units.forEach((u,i)=>{
      const v=j.units?.[i];
      const {cones,caverns,planars}=panelOptions(db,j.team,u);
      if(v?.char_id!==u.char_id||v?.cone_id!==u.cone_id&&!cones.includes(v?.cone_id))throw new Error("This link uses a different lineup.");
      if(v.cone_id!==undefined)u.cone_id=v.cone_id;
      for(const k of Object.keys(labels)){
        const optional=j.team!==moa&&["be","res","ehr","healing"].includes(k);
        if((optional||Object.hasOwn(u,k))&&Number.isFinite(v[k]))u[k]=v[k];
      }
      if(j.team!==moa){
        if(caverns.includes(v.cavern_id))u.cavern_id=v.cavern_id;
        if(planars.includes(v.planar_id))u.planar_id=v.planar_id;
        if(v.relic_mains){
          u.relic_mains={};
          for(const [slot,opts] of Object.entries(lockable)){
            const value=v.relic_mains[slot];
            if(Object.hasOwn(opts,value))u.relic_mains[slot]=value;
          }
        }
      }
    });
    validateSetup(fresh);
    return fresh;
  }


  function validateSetup(c){
    const j=c.job;
    const bounded=(x,min,max,integer=true)=>{
      if(!Number.isFinite(x)||x<min||x>max||(integer&&!Number.isInteger(x)))throw new Error("One of the shared settings is out of range.");
    };
    const options=(x,list)=>{
      if(!list.includes(x))throw new Error("Unknown shared option.");
    };
    bounded(c.attempts,1,10000);
    bounded(c.trials,1,10000);
    bounded(c.first,0,2147483648-c.attempts-c.trials-(c.goal==="repeat"?128:0));
    bounded(j.width,1,256);
    if(j.stage==="pompom"){
      bounded(j.max_av,0,2000,false);
      options(c.goal,j.max_av===0?["first","repeat","fast"]:["fast","repeat"]);
    }else{
      options(c.goal,["first","repeat"]);
      options(j.elite_energy,[10,15]);
      if(j.stage==="swarm-nightmare")bounded(j.nemesis,0,3);
    }
    options(j.global_aha_base_spd,[94,106,108,110,112,114]);
    if(j.team!==moa){
      bounded(j.tech_starter,0,3);
      if(j.team==="waveflair")options(j.active_dim_slot,[2,3]);
      if(j.team==="party")options(j.active_dim_slot,[-1,...dimensionSlots(db,j)]);
      bounded(c.gear.max_subs,0,54);
      options(c.gear.initial_substats,[3,4]);
      bounded(c.gear.speed_tier,-1,2);
      bounded(c.gear.substat_tier,0,2);
      bounded(c.gear.pace.deadline,0.01,2000,false);
      for(const slot of c.gear.pace.slots){
        bounded(slot.turns,1,12);bounded(slot.eagle,0,12);
        bounded(slot.bonus,-50,300,false);
      }
    }
    for(const u of j.units) {
      bounded(u.eidolon,0,6);
      bounded(u.superimposition,1,5);
      bounded(u.spd,u.min_spd??30,u.max_spd??400,false);
      const fields={cr:[0,300],cd:[0,1000],dmg_bonus:[0,500],err:[100,300],
        atk:[1,50000],hp:[1,50000],defense:[1,50000],ehr:[0,1000],res:[0,1000],healing:[0,1000],be:[0,1000]};
      if(j.team!==moa)for(const [key,[lo,hi]] of Object.entries(fields))
        if(Object.hasOwn(u,key))bounded(u[key],lo,hi,false);
    }
  }
  return {parseShared,serializeSetup};
}
if(typeof module==="object")module.exports=setupCodec;
