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
        if (!sample[key]) sample[key] = [];
        batch[key].forEach((n,i) => sample[key][i] = (sample[key][i]||0)+n);
      }
      if (report) report({type:"progress", phase:"verify", now:sample.count, total:count});
    }
    return sample;
  }

  // Hold both exact decision streams fixed, including waits. Starting with
  // the same RNG seed does not imply the same target or later draw order.
  function paired({a,b,count}){
    if(!a?.job?.stage||a.job.stage!==b?.job?.stage)
      throw new Error("Choose two plans for the same encounter.");
    integer(count,"Comparison trials",1,10000);
    // Beyond both planning, ranking, verification, diagnostic, branching
    // and recovery samples. A 10k test expands the same 500-seed prefix.
    const first=Math.max(a.next,b.next)+60000;
    integer(first,"First comparison seed",0,2147483647);
    integer(first+count-1,"Final comparison seed",0,2147483647);
    const load=(record,offset)=>{
      const {job,path}=record;
      if(job.roll_change||!Array.isArray(path)||
        invoke({...job,op:"replay",path,seed:job.seed,verify:0}).status!=="clear")
        throw new Error("Compare two reproducible winning plans.");
      const v=verify(job,path,first,count,d=>notify({type:"progress",phase:"paired",now:offset+d.now,total:count*2}));
      const wins=new Set(v.wins);
      if(wins.size!==v.clears||v.wins.some(s=>!Number.isInteger(s)||s<first||s>=first+count))
        throw new Error("Invalid comparison seeds.");
      return wins;
    };
    const left=load(a,0),right=load(b,count);
    const groups={a:[],b:[],both:[],neither:[]};
    for(let seed=first;seed<first+count;seed++){
      const x=left.has(seed),y=right.has(seed);
      groups[x?(y?"both":"a"):(y?"b":"neither")].push(seed);
    }
    // Verify every example offered by the UI against the detailed replay.
    const rows=Object.entries(groups).map(([key,seeds])=>{
      const seed=seeds[0];
      if(seed===undefined)return {key,count:0};
      const test=({job,path},wins)=>{
        const r=inspect(job,path,seed);
        if(wins.has(seed)!==(r.status==="clear"))throw new Error("The example disagrees with the exact replay count.");
        return r.status==="clear"?{won:true,av:r.av}:{won:false,reason:r.mismatch?.reason||r.reason,example:r.mismatch?.example};
      };
      return {key,count:seeds.length,seed,a:test(a,left),b:test(b,right)};
    });
    return {first,count,a:[...left],b:[...right],rows};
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

  // Rewind to battle entry for each alternative. Preserve the prefix and
  // ask Rust to consume its ordinary target draw before overriding one slot.
  // New reactions can change the number of RNG draws later in the fight.
  function hitTests({job,path,seed=job.seed}){
    if(job.stage!=="pompom")throw new Error("Target tests require a King Pom-Pom rotation.");
    integer(seed,"Replay seed",0,2147483647);
    const base={...job,seed,path,op:"replay",verify:0,trace:false};
    const original=invoke(base);
    if(original.status!=="clear")throw new Error("The original rotation must clear on this seed.");
    const list=r=>r.events.filter(e=>e.targeting);
    const hits=list(original);
    if(!hits.length||hits.length!==original.targets?.length||hits.length>512)
      throw new Error("The replay needs a complete set of single-target events.");
    const rows=hits.map((e,i)=>{
      const t=e.targeting;
      const options=t.chances.map((chance,slot)=>{
        if(slot===t.slot)return {slot,chance,original:true,clear:true,av:original.av};
        const forced=Array.from({length:Math.max(job.forced?.length||0,i+1)},(_,k)=>k===i?slot:job.forced?.[k]??null);
        const changed={...job,forced};
        const r=invoke({...base,forced});
        const rolls=list(r),sample=rolls[i]?.targeting;
        if(!sample?.pinned||sample.slot!==slot||sample.natural!==t.natural||
           rolls[i].av!==e.av||rolls[i].action!==e.action||rolls[i].actor!==e.actor||
           rolls.slice(0,i).some((a,k)=>a.targeting.slot!==hits[k].targeting.slot))
          throw new Error("The target test diverged before the requested change.");
        const result={slot,chance,clear:r.status==="clear",av:r.av,forced};
        if(!result.clear){
          const audit=diagnose({job:changed,path,first:seed,count:1});
          if(audit.exact.length)throw new Error("Target verification and replay disagree.");
          result.mismatch=audit.failures[0];
          result.reason=r.reason||r.status;
          if(audit.extra.length)result.adjusted=audit.examples[0].path;
        }
        return result;
      });
      notify({type:"progress",phase:"targets",now:i+1,total:hits.length});
      const weight=options.filter(x=>x.clear).reduce((sum,x)=>sum+x.chance,0);
      return {actor:e.actor,action:e.action,av:e.av,slot:t.slot,weight,options};
    });
    return {seed,rows};
  }

  // Only the chosen prefix reaches the resume engine. The old ending is
  // available solely for the paired trial after the new route is locked.
  function recover({job,seed,prefix,rewind=0,compare}){
    integer(seed,"Replay seed",0,2147483647);
    integer(rewind,"Inputs to reconsider",0,3);
    if(!Array.isArray(prefix)||prefix.length>1024)throw new Error("Choose a valid starting point.");
    const base={...job,seed,verify:0,trace:false};
    for(const k of ["path","route","condition","carry","first"])delete base[k];
    let keep=prefix.length,expanded=0,tried=0;
    // A volley may resume automatically across a boss phase. Rewind by
    // visible buttons, ignoring any such internal action and any passes.
    const rewinds=[];
    if(rewind){
      const state=invoke({...base,op:"replay",path:prefix});
      const commands=state.events.filter(e=>e.input||e.automatic_decision);
      let index=0;
      for(const [i,move] of prefix.entries()){
        if(move[0]!=="wait"&&commands[index++]?.input)rewinds.push(i);
      }
      if(index!==commands.length)throw new Error("The replay and player commands do not align.");
    }
    const start=performance.now();
    for(let back=0;back<=rewind;back++){
      if(back){
        if(!rewinds.length)break;
        keep=rewinds.pop();
      }else if(rewind)continue;
      const fixed=prefix.slice(0,keep);
      tried++;
      const answer=invoke({...base,op:"resume",path:fixed});
      expanded+=answer.expanded;
      if(answer.status!=="clear")continue;
      const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
      if(!same(answer.path.slice(0,keep),fixed))throw new Error("The solver changed an earlier input.");
      const r=inspect(base,answer.path,seed,answer);
      if(r.status!=="clear"||Math.abs(r.av-answer.av)>1e-8||
          (r.used??r.executed??answer.path.length)!==answer.path.length)
        throw new Error("The recovered rotation failed its independent replay.");
      const before=invoke({...base,op:"replay",path:fixed});
      if(!same(before.events,answer.events.slice(0,before.events.length)))
        throw new Error("An earlier event changed during recovery.");
      const kept=before.events.filter(e=>e.input).length;
      const startIndex=before.events.length;
      const firstInput=r.events.findIndex((e,i)=>i>=startIndex&&e.input);
      const recovery={tried,expanded,back,kept,keep,startIndex,firstInput};
      if(compare&&!job.roll_change&&!job.forced?.some(i=>i!=null)){
        const count=500;
        let first=compare.first;
        if(seed>=first&&seed<first+count)first=seed+1;
        if(first>=0&&first+count-1<=2147483647){
          const old=verify(base,compare.path,first,count);
          const test=verify(base,answer.path,first,count);
          recovery.old=old.clears;
          recovery.sample=test;
        }
      }
      recovery.elapsed=performance.now()-start;
      return {found:true,r:{...r,recovery}};
    }
    return {found:false,tried,expanded};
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
    if(!expected&&!job.roll_change&&path.length&&r.status!=="clear"){
      const {audit}=invoke({...job,op:"diagnose",path,first:seed,verify:1});
      if(audit?.failures?.length)r.mismatch=audit.failures[0];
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
  // Pick a single plan per observable opening. The solver sees RNG while
  // constructing candidates. The policy may see only the first enemy target,
  // recorded before any input. All ranking precedes the fresh comparison.
  function branches({job,path,first,attempts=32,trials=2000}) {
    if(job.stage!=="pompom"||job.buff==="auto"||job.forced?.length)
      throw new Error("Use a settled Pom-Pom build with natural targeting.");
    const tuning=512,rankFirst=first+attempts,testFirst=rankFirst+tuning;
    integer(first,"First planning seed",0,2147483647);
    integer(attempts,"Opening searches",1,128);
    integer(trials,"Opening trials",1,10000);
    integer(testFirst+trials-1,"Last opening trial",0,2147483647);
    const base={...job,forced:[]},start=performance.now();
    for(const k of ["path","route","condition","carry","trace","seed","first","verify","op"])delete base[k];
    const update=(step,fraction)=>notify({type:"progress",phase:"branches",step,now:fraction,total:1});
    const observe=(first,count)=>{
      const r=invoke({...base,op:"openings",first,verify:count});
      if(r.first!==first||r.slots.length!==count||r.slots.some(i=>i!==null&&(!Number.isInteger(i)||i<0||i>4)))
        throw new Error("Missing opening observations.");
      return r.slots;
    };
    // The route is chosen once using the target available on an empty
    // prefix. No replay of a candidate can change which group it belongs to.
    const rankSlots=observe(rankFirst,tuning);
    const groups=[0,1,2,3];
    if(rankSlots.includes(4)||job.team==="waveflair")groups.push(4);
    groups.push(null);
    const bank=[],seen=new Set();
    const add=(moves,seed)=>{
      const key=JSON.stringify(moves);
      if(seen.has(key))return;
      seen.add(key);
      bank.push({path:moves,seed});
    };
    add(path,job.seed);
    let expanded=0,found=0;
    for(let j=0;j<attempts;j++){
      update("Finding rotations",0.5*j/attempts);
      const candidate=invoke({...base,op:"search",seed:first+j,verify:0});
      expanded+=candidate.expanded;
      if(candidate.status==="clear"){
        found++;
        add(candidate.path,first+j);
      }
    }
    for(const [i,c] of bank.entries()){
      update("Choosing by opening hit",0.5+0.3*i/bank.length);
      const v=verify(base,c.path,rankFirst,tuning,false);
      const counts=new Map(groups.map(k=>[k,0]));
      for(const seed of v.wins){
        const slot=rankSlots[seed-rankFirst];
        counts.set(slot,counts.get(slot)+1);
      }
      c.score=v.clears;
      c.by=counts;
    }
    // Ties prefer the same plan for all targets, then the current plan.
    let fixed=0;
    bank.forEach((b,i)=>{if(b.score>bank[fixed].score)fixed=i});
    const choices=new Map();
    for(const slot of groups){
      let best=fixed;
      if(slot!==null)bank.forEach((b,i)=>{if(b.by.get(slot)>bank[best].by.get(slot))best=i});
      choices.set(slot,best);
    }
    const keep=Array.from(new Set([0,fixed,...choices.values()]));
    // Neither the opening labels nor the outcomes below inform selection.
    const slots=observe(testFirst,trials);
    const tested=new Map();
    for(const [n,i] of keep.entries()){
      update("Comparing on fresh seeds",0.8+0.2*n/keep.length);
      tested.set(i,new Set(verify(base,bank[i].path,testFirst,trials,false).wins));
    }
    const rows=groups.map(slot=>({
      slot,plan:choices.get(slot),count:0,original:0,fixed:0,wins:[],example:null,
      training:bank[choices.get(slot)].by.get(slot)
    }));
    const bySlot=new Map(rows.map(row=>[row.slot,row]));
    let gained=0,lost=0;
    const examples={};
    const wins=[];
    slots.forEach((slot,i)=>{
      const seed=testFirst+i,row=bySlot.get(slot);
      if(!row)throw new Error("Unexpected opening target.");
      row.count++;
      row.original+=Number(tested.get(0).has(seed));
      const once=tested.get(fixed).has(seed),ok=tested.get(row.plan).has(seed);
      row.fixed+=Number(once);
      if(ok){
        if(!once){gained++;examples.gain??={seed,slot}}
        row.wins.push(seed);wins.push(seed);
      }else if(once){lost++;examples.loss??={seed,slot}}
      if(row.example===null||ok&&row.wins.length===1)row.example=seed;
    });
    const routes=keep.map(id=>{
      const c=bank[id];
      const replay=invoke({...base,op:"replay",seed:c.seed,path:c.path,verify:0});
      if(replay.status!=="clear")throw new Error("An opening route failed its own replay.");
      const inputs=replay.events.filter(e=>e.input||e.automatic_decision).map(e=>[e.actor,e.action,e.target,!!e.automatic_decision]);
      return {id,seed:c.seed,path:c.path,inputs,training:c.score,av:replay.av};
    });
    return {first,attempts,found,expanded,distinct:bank.length,rankFirst,tuning,testFirst,trials,fixed,
      routes,rows:rows.filter(r=>r.count||r.slot!==null&&r.slot!==4),wins,gained,lost,
      examples,original:tested.get(0).size,single:tested.get(fixed).size,elapsed:performance.now()-start};
  }
  function compare({config,axis,slot,start=0,limit=12}){
    // The input is the editable setup. Never pass a previous result, selected
    // panel, winning seed, path or diagnostic to the next optimization.
    const {job,gear}=config;
    const {options,count,end}=invoke({op:"alternatives",axis,slot,team:job.team,units:job.units,gear,start,limit});
    const rows=[];
    for(const option of options){
      const candidate=structuredClone(config);
      if(axis==="eidolons"){
        candidate.job.units.forEach((u,i)=>u.eidolon=option.eidolons[i]);
      }else if(axis==="sets"){
        // Only the named pair is tested on each row. Rebuild even the
        // current pair under the same SPD targets and main-stat locks.
        const u=candidate.job.units[slot];
        u.cavern_id=option.cavern_id;
        u.planar_id=option.planar_id;
        if(gear.mode==="fixed")candidate.gear.active.fill(false);
        candidate.gear.active[slot]=true;
        candidate.gear.mode="target";
        candidate.gear.compare_eagle=false;
      }else{
        Object.assign(candidate.gear,option);
      }
      const progress=(fraction,row)=>notify({type:"progress",phase:"compare",axis,
        now:rows.length+fraction,total:options.length,completed:start+rows.length,count,row});
      progress(0);
      const p=plan(candidate,d=>progress(d.phase==="verify" ? 0.9+0.1*d.now/d.total : 0.9*d.now/d.total));
      const r=p.result,v=r.verification,ok=r.status==="clear";
      if(axis==="sets"&&(!p.builds?.[slot]||p.job.units[slot].cavern_id!==option.cavern_id||p.job.units[slot].planar_id!==option.planar_id))
        throw new Error("The requested set did not match the constructed panel.");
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
      case "branches": return branches(data);
      case "floor": return floor(data);
      case "recover": return recover(data);
      case "rolls": return invoke({...data.job,op:"rolls",path:data.path,verify:0});
      case "hitTests": return hitTests(data);
      case "diagnose": return diagnose(data);
      case "paired": return paired(data);
      case "verify": return verify(data.job, data.path, data.first, data.count, notify);
      case "replay": return inspect(data.job,data.path,data.seed);
      default: throw new Error("Unknown worker request.");
    }
  };
}

if (typeof module === "object") module.exports = createPlanner;
