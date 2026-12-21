"use strict";

// The UI schedules complete Rust jobs. No combat or RNG runs in JavaScript.
// The same functions run in the Web Worker and the packaged-site tests.
function createPlanner(engine, notify = () => {}) {
  const invoke = req => {
    const result = engine(req);
    if (result.error) throw new Error(result.error);
    return result;
  };
  const integer = (n, name, min, max) => {
    if (!Number.isSafeInteger(n) || n < min || n > max) throw new Error(name+" must be between "+min+" and "+max+".");
    return n;
  };
  function verify(job, path, first, count, report) {
    const sample = {first, count:0, wins:[], clears:0};
    while (sample.count < count) {
      const size = Math.min(500, count - sample.count);
      const {verification: batch} = invoke({...job, op:"verify", path, first:first+sample.count, verify:size});
      if (batch.count !== size || batch.wins.length !== batch.clears) throw new Error("Incomplete verification sample.");
      sample.count += size;
      sample.wins.push(...batch.wins);
      sample.clears += batch.clears;
      for (const key of ["openings", "by_opening"]) {
        if (!batch[key]) continue;
        if (!sample[key]) sample[key] = [0, 0, 0, 0];
        batch[key].forEach((n,i) => sample[key][i] += n);
      }
      if (report) report({type:"progress", phase:"verify", now:sample.count, total:count});
    }
    return sample;
  }

  function diagnose({job,path,first,count}) {
    integer(first, "First replay seed", 0, 2147483647);
    integer(count, "Diagnostic trials", 1, 10000);
    integer(first+count-1, "Last replay seed", 0, 2147483647);
    const {audit} = invoke({...job,op:"diagnose",path,first,verify:count});
    if (audit.count!==count || audit.first!==first ||
        audit.exact.length+audit.failures.reduce((n,row)=>n+row.count,0)!==count ||
        audit.extra.length!==audit.failures.reduce((n,row)=>n+row.recovered,0) ||
        new Set([...audit.exact,...audit.extra]).size!==audit.exact.length+audit.extra.length) {
      throw new Error("Diagnostic totals do not match the replay sample.");
    }
    // Keep the player's buttons and targets identical up to a possible earlier victory.
    // No new search takes place. Replay each adjusted example from a fresh battle.
    const desired = path.filter(m=>m[0]!=="wait");
    for (const example of audit.examples) {
      const actual = example.path.filter(m=>m[0]!=="wait");
      if (JSON.stringify(desired.slice(0,actual.length))!==JSON.stringify(actual) ||
          !audit.extra.includes(example.seed) ||
          invoke({...job, op:"replay", path:example.path, seed:example.seed, verify:0}).status!=="clear") {
        throw new Error("An adjusted replay did not reproduce the planned inputs.");
      }
    }
    return audit;
  }

  function compareMiss(a, b) {
    const wave = x => x.waves?.length || x.phase || 1;
    if (wave(a) !== wave(b)) return wave(b) - wave(a);
    return (a.remaining ?? a.hp ?? Infinity) - (b.remaining ?? b.hp ?? Infinity);
  }

  function explore(job, gear) {
    if (!gear || gear.mode==="fixed") return [{units:job.units}];
    const {pool, teams} = invoke({op:"variants",stage:job.stage,team:job.team,units:job.units,gear});
    return teams.map(ids => ({
      units:ids.map(id=>pool[id].unit),
      builds:ids.map(id=>pool[id].build),
      notes:ids.flatMap(id=>pool[id].notes)
    }));
  }
  // Trace only one replay. Never carry the extra per-hit data in a beam,
  // ranking sample, or verification batch.
  function inspect(job,path,seed,expected) {
    const isEva=(job.team==="evanescia"||(!job.team&&job.stage==="pompom"));
    const withHits=isEva||(job.stage!=="pompom"&&["silver-wolf","nova","waveflair","party"].includes(job.team));
    const r=invoke({...job,op:"replay",path,seed,verify:0,trace:withHits});
    if(withHits) {
      if(expected&&(expected.events.length!==r.events.length||expected.events.some((e,i)=>{
        const row=r.events[i];
        return e.actor!==row.actor||e.action!==row.action||e.av!==row.av||e.hp!==row.hp||e.damage!==row.damage;
      })))throw new Error("The detailed replay diverged from the planned events.");
      const details=r.details||r.events.map(()=>null);
      if(details.length!==r.events.length)throw new Error("Incomplete combat trace.");
      r.events.forEach((e,i)=>{
        if(e.hits&&!details[i]?.hits)(details[i]||={}).hits=e.hits;
        if(e.ticks)(details[i]||={}).ticks=e.ticks;
        if(e.stage_energy&&!isEva){
          (details[i]||={}).gains=e.stage_energy;
          delete e.stage_energy;
        }
        if(!isEva&&e.formation){
          for(const key of ["gauge","speed","instant","formation"]){
            (details[i]||={})[key]=e[key];
            delete e[key];
          }
        }
        delete e.hits;delete e.ticks;
      });
      if(details.some(Boolean))r.details=details;
      delete r.states;delete r.packets;
    }
    return r;
  }
  function plan({job, first = 1, attempts = 32, trials = 500, goal = "first", gear}, report=notify) {
    const start = performance.now();
    integer(first, "First seed", 0, 2147483647);
    integer(attempts, "Planning seeds", 1, 10000);
    integer(trials, "Fresh trials", 1, 10000);
    if (!["first","fast","repeat"].includes(goal)) throw new Error("Unknown search goal.");
    const tuning = goal === "repeat" ? 128 : 0;
    const sampleStart = first + attempts + tuning;
    integer(sampleStart+trials-1, "Final seed", 0, 2147483647);
    const buffs = job.buff === "auto" ? ["banana","magic","empire"] : [job.buff];
    const panels = explore(job, gear);
    const total = attempts * buffs.length * panels.length;
    let best = null, expanded = 0, checked = 0, solved = 0, limited = false, lastUpdate = -Infinity;
    if (!total) throw new Error("No legal equipment candidates in this range.");
    search: for (let i=0; i<attempts; i++) {
      for (const panel of panels) {
        for (const buff of buffs) {
          const request = {...job, units:panel.units, seed:first+i, op:"search", verify:0};
          if (buff) request.buff = buff;
          // Even a reused request object cannot feed inputs to a new search.
          for (const key of ["path","route","condition","carry","trace","first"]) delete request[key];
          const result = invoke(request);
          const ok = result.status === "clear";
          limited ||= result.status === "incomplete";
          expanded += result.expanded;
          checked++;
          if (performance.now() - lastUpdate > 75) {
            lastUpdate = performance.now();
            report({type:"progress", phase:"plan", now:checked, total, expanded, solved});
          }
          if (!ok && best && (best.result.status === "clear" || compareMiss(best.result, result) <= 0)) continue;
          let score = -Infinity;
          if (ok) {
            solved++;
            // The ranking sample is disjoint from both planning and evaluation.
            score = tuning ? verify(request,result.path,first+attempts,tuning,false).clears : 0;
            if (best?.result.status === "clear" &&
                (best.score > score || (best.score === score && best.result.av <= result.av))) continue;
          }
          best = {job:request, result, score, builds:panel.builds, notes:panel.notes};
          if (ok && (goal === "first" || (goal === "fast" && result.av === 0))) break search;
        }
      }
    }
    const {job: winner, result, builds} = best;
    if (best.notes) result.notes=[...(result.notes || []), ...best.notes];
    const planningMs = performance.now() - start;
    if (result.status === "clear") {
      const replay = inspect(winner,result.path,winner.seed,result);
      if(replay.details)result.details=replay.details;
      if (replay.status !== "clear" || Math.abs(replay.av - result.av) > 1e-8 ||
          (replay.used ?? replay.executed ?? result.path.length) !== result.path.length) {
        throw new Error("The candidate did not reproduce its own planning run.");
      }
      result.verification = verify(winner, result.path, sampleStart, trials, report);
    } else if (limited) result.status = "incomplete";
    return {job:winner, result, builds, stats:{expanded, checked, solved, goal, first, attempts,
      planningMs, elapsed:performance.now()-start, tuning,ranked:tuning&&result.status==="clear"?best.score:0,panels:panels.length}};
  }
  function floor({setups}){
    if(!Array.isArray(setups)||setups.length>12||!setups.length)throw new Error("Choose at least one compatible Floor 12 preset.");
    const records=[];
    for(const config of setups){
      if(config.job.stage==="pompom"||config.goal!=="repeat")throw new Error("Expected a Floor 12 preset.");
      const report=fraction=>notify({type:"progress",phase:"floor",team:config.job.team,stage:config.job.stage,
        now:records.length+fraction,completed:records.length,total:setups.length});
      report(0);
      const data=plan(config,d=>report(d.phase==="verify" ? 0.85+0.15*d.now/d.total : 0.85*d.now/d.total));
      records.push({...data,config});
    }
    return records;
  }
  function compare({config,axis,start=0,limit=12}){
    // The input is the editable setup. Never pass a previous result, selected
    // panel, winning seed, path or diagnostic to the next optimization.
    const {job,gear}=config;
    const {options,count,end}=invoke({op:"alternatives",axis,units:job.units,gear,start,limit});
    const rows=[];
    for(const option of options){
      const candidate=structuredClone(config);
      if(axis==="eidolons"){
        candidate.job.units.forEach((u,i)=>u.eidolon=option.eidolons[i]);
      }else{
        Object.assign(candidate.gear,option);
      }
      const progress=(fraction,row)=>notify({type:"progress",phase:"compare",axis,
        now:rows.length+fraction,total:options.length,completed:start+rows.length,count,row});
      progress(0);
      const p=plan(candidate,d=>progress(d.phase==="verify" ? 0.9+0.1*d.now/d.total : 0.9*d.now/d.total));
      const r=p.result,v=r.verification,ok=r.status==="clear";
      const row={option,config:candidate,status:r.status,reason:r.reason,seed:p.job.seed,
        av:r.av,waves:r.waves,phase:r.phase,hp:r.remaining??r.enemy_hp??r.hp,
        checked:p.stats.checked,expanded:p.stats.expanded,elapsed:p.stats.elapsed,
        verification:ok?{clears:v.clears,first:v.first,count:v.count}:null,
        spd:p.job.units.map(u=>u.spd),rolls:p.builds?.map(b=>b?.useful??null)};
      rows.push(row);
      progress(0,row);
    }
    return {axis,start,end,count,rows};
  }
  return ({task, ...data}) => {
    switch(task) {
      case "preview": return explore(data.job, {...data.gear, mode:data.gear.mode==="pace"?"pace":"target", compare_eagle:false})[0];
      case "plan": return plan(data);
      case "compare": return compare(data);
      case "floor": return floor(data);
      case "diagnose": return diagnose(data);
      case "verify": return verify(data.job, data.path, data.first, data.count, notify);
      case "replay": return inspect(data.job,data.path,data.seed);
      default: throw new Error("Unknown worker request.");
    }
  };
}

if (typeof module === "object") module.exports = createPlanner;
