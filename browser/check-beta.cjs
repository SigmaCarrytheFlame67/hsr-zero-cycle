// Integration tests for the files about to be published. No network, video
// inputs or Python runtime are available to the worker under test.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {join} = require("node:path");
const {createHash} = require("node:crypto");
const root = join(__dirname,"dist");
const read = name => fs.readFileSync(join(root,name), "utf8");
const rev = JSON.parse(read("version.json"));
const site = read("index.html");
const bytes = fs.readFileSync(join(root,"engine.wasm"));
assert.equal(rev.wasm_sha256,createHash("sha256").update(bytes).digest("hex"));
assert.equal(rev.commit,process.env.GITHUB_SHA||null);
assert.match(site,/beta\.js/);
assert(!site.includes("pyodide") && !read("planner-worker.js").includes("pyodide"));
if (rev.commit) assert(site.includes("beta.js?v="+rev.commit));
const engine = new WebAssembly.Module(bytes);
assert.deepEqual(WebAssembly.Module.imports(engine), []);
const run = require("./dist/engine.js")(new WebAssembly.Instance(engine));
const plan = require("./dist/planner.js")(req=>{
  if(req.op==="search") for(const key of ["path","route","condition","carry"]) {
    assert(!(key in req), "Search received playback inputs");
  }
  return run(req);
});
const db=JSON.parse(read("beta.json"));
for(const u of [...Object.values(db.presets).flat(),...db.moc.card,...db.party.units]){
  assert(db.names[u.char_id] && db.cones[u.cone_id]);
  assert(fs.statSync(join(root,"icons",u.char_id+".png")).size>1024);
}
function audit(job,result,first,count) {
  const path=result.path;
  const d=plan({task:"diagnose",job,path,first,count});
  const v=plan({task:"verify",job,path,first,count});
  assert.deepEqual(d.exact,v.wins);
  for(const x of d.examples){
    assert.equal(plan({task:"replay",job,path:x.path,seed:x.seed}).status,"clear");
    assert.equal(plan({task:"replay",job,path,seed:x.seed}).status,"stopped");
  }
  return d;
}
const eva={stage:"pompom",team:"evanescia",buff:"banana",max_av:0,width:48,
  units:db.presets.evanescia,tech_starter:0,use_tech:[true,true,true,true]};
const baseline=plan({task:"plan",job:{...eva,path:[["wait",-1,-1]]},first:1,attempts:32,trials:500});
const a=baseline.result;
assert.equal(a.status,"clear");
assert.equal(a.av,0);
assert.equal(a.seed,21);
assert.equal(a.path.length,34);
assert.equal(a.details.length,a.events.length);
assert.equal(a.details[14].bounces.length,6);
assert.equal(a.details[14].hits.length,7);
assert.equal(a.details[14].immune.length,12);
assert.equal(a.details[14].formation[0].locked,true);
assert.equal(a.details[14].gauge.length,4);
assert.equal(a.details[14].speed.length,4);
assert.equal(a.details[14].hits[0].name,"Fire Daybreak");
assert.equal(a.details[14].hits[0].crit,true);
assert.equal(a.details.flatMap(d=>d?.hits||[]).length,362);
assert(a.details.some(d=>d?.enhancements));
assert(a.details.some(d=>d?.energy?.some(g=>g.stored>0)));
assert.deepEqual(plan({task:"replay",job:eva,path:a.path,seed:a.seed}).details,a.details);
assert.equal(a.events.filter(e=>e.input).length,18);
assert.equal(a.verification.first,33);
assert.deepEqual(a.verification.by_opening,[0,13,0,0]);
assert.equal(a.verification.clears,13);
assert.equal(baseline.stats.checked,21);
assert.equal(baseline.stats.expanded,31666);
const testPin=plan({task:"verify",job:{...eva,forced:[1]},path:a.path,first:33,count:500});
assert.equal(testPin.clears,33);
const original=audit(eva,a,33,500);
assert.equal(original.extra.length,0);
assert.equal(original.failures[0].reason,"Energy short");
assert.equal(original.failures[0].count,221);
assert.equal(original.failures[0].next,4);
assert.equal(original.failures[0].seed,35);
assert.match(original.failures[0].example,/170\.886/);
assert.equal(audit({...eva,forced:[1]},a,33,500).extra.length,6);
const large=audit(eva,a,533,10000);
assert.equal(large.exact.length,113);
assert.equal(large.extra.length,34);
assert.equal(large.examples[0].seed,558);
assert.equal(large.examples[0].path.length,33);
const commands=path=>path.filter(m=>m[0]!=="wait");
for(const seed of large.extra) {
  const [retry]=audit(eva,a,seed,1).examples;
  assert.deepEqual(commands(retry.path),commands(a.path));
}
console.log("Next 10,000 seeds · 113 exact clears + 34 with different prompts and the same buttons");
for(const seed of a.verification.wins) {
  const replay=plan({task:"replay",job:eva,path:a.path,seed});
  assert.equal(replay.status,"clear");
  assert.equal(replay.av,0);
}
assert.equal(plan({task:"replay",job:eva,path:a.path,seed:1}).status,"stopped");
console.log("Evanescia · 0 AV from seed 1 · 13/500 natural · 33/500 pinned · "+baseline.stats.elapsed.toFixed(1)+" ms");

const gear={mode:"nearby",active:[true,true,true,true],max_subs:40,initial_substats:4,speed_tier:-1,substat_tier:1};
const generated=plan({task:"plan",job:eva,gear});
assert.equal(generated.result.status,"clear");
assert.equal(generated.result.av,0);
assert.equal(generated.builds[1].spd,176.892);
assert.equal(generated.builds[1].speed_rolls,14);
assert(generated.stats.panels>1);
for(const b of generated.builds){
  assert.equal(b.pieces.length,6);
  assert(b.useful<=b.budget);
  for (const piece of b.pieces) {
    assert.equal(piece.lines.length,4);
    assert.equal(new Set(piece.lines.map(l=>l.key)).size,4);
    for(const line of piece.lines) {
      assert.notEqual(piece.main_key,line.key);
      assert(line.count<=6);
    }
  }
}
console.log("Tuned 0 AV · 24 pieces · "+generated.stats.elapsed.toFixed(1)+" ms");

const checkedTeams=[];
function checkJob(job,attempts,mustClear){
  const {result,stats}=plan({task:"plan",job,attempts,goal:"repeat",trials:job.stage==="pompom"?500:2000});
  const replay=plan({task:"replay",job,path:result.path,seed:result.seed});
  assert.deepEqual(replay.events,result.events);
  assert.deepEqual(replay.waves,result.waves);
  assert.equal(result.events.some(e=>e.input),true);
  if(mustClear)assert.equal(result.status,"clear",job.stage+" · "+job.team);
  if(result.status==="clear"){
    assert.equal(replay.status,"clear");
    assert.equal(result.verification.first,1+attempts+128);
    assert.equal(result.verification.count,job.stage==="pompom"?500:2000);
    audit(job,result,result.verification.first,result.verification.count);
    if(job.stage==="pompom")assert(result.av<=job.max_av);
    else assert(result.waves.length===2&&result.waves.every(n=>n<150));
  }else{
    assert.equal(result.status,"incomplete");
    assert.equal(result.verification.count,0);
    assert(result.remaining>0);
  }
  if(job.stage!=="pompom")checkedTeams.push({job,result,stats});
  console.log(job.stage,job.team,result.status,result.seed,result.waves,result.verification.clears+"/"+result.verification.count,stats.elapsed.toFixed(1)+" ms");
}
const {setupFor,starterSetup,startingTeams,floorSetups,compatiblePairs,stages,teamOptions,overlap,partner,putMember,panelOptions,partnerPreset}=require("./profiles.js");
assert(read("beta.js").includes(fs.readFileSync(join(__dirname,"profiles.js"),"utf8").trim().replaceAll("\r\n","\n")));
require("./check-pace.cjs")(run,db);
require("./check-branches.cjs")(run,db);
require("./check-targets.cjs")(run,db,baseline);
require("./check-damage.cjs")(run,db);
require("./check-recovery.cjs")(run,db);
require("./check-sets.cjs")(run,db);
require("./check-four-star.cjs")(run,db);
const cfg=setupFor(db,"pompom","party");
const hero=plan({task:"plan",...cfg});
assert.equal(hero.result.status,"clear");
assert.equal(hero.job.seed,16);
assert(Math.abs(hero.result.av-209.70782834528814)<1e-7);
const partyAudit=audit(hero.job,hero.result,1001,1000);
assert.equal(partyAudit.failures[0].count,710);
assert.match(partyAudit.failures[0].example,/Tribbie had 114.131/);
const partyPreview=plan({task:"preview",job:cfg.job,gear:cfg.gear});
assert.equal(partyPreview.builds.flatMap(b=>b.pieces).length,24);
assert.equal(run({op:"search",...cfg.job,units:partyPreview.units,width:2}).error,undefined);
assert.equal(db.party.units.length,17);
console.log("17-character team builder · natural opening · "+hero.result.av.toFixed(3)+" AV");
const {parseShared,serializeSetup}=require("./setups.js")(db,require("./profiles.js"));
function roundtrip(c) {
  const raw=serializeSetup(c);
  assert(!raw.includes('"path"'));
  assert.deepEqual(parseShared(raw),c);
  return JSON.parse(raw);
}
for(const stage of Object.keys(stages))for(const team of Object.keys(teamOptions(stage)))roundtrip(setupFor(db,stage,team));
for(const id of Object.keys(startingTeams)){
  const c=starterSetup(db,"pompom",id);
  roundtrip(c);
  if(id==="boots"){
    const {builds,result}=plan({task:"plan",...c});
    assert.equal(result.status,"clear");
    assert(Math.abs(result.av-209.71951150752668)<1e-7);
    assert.deepEqual(builds.map(b=>b.speed_rolls),[14,14,5,20]);
    for(const b of builds){
      assert.equal(b.pieces[3].main_key,"SpeedDelta");
      assert(b.pieces[3].lines.every(l=>l.key!=="SpeedDelta"));
    }
  }
  if(id==="souldragon"){
    const {job,result:r}=plan({task:"plan",...c});
    assert.equal(r.status,"clear");
    assert(Math.abs(r.av-299.30373485035875)<1e-7);
    assert.equal(job.seed,4);
    assert.equal(r.events.filter(e=>e.actor==="Souldragon").length,11);
    assert(r.events.some(e=>e.resources?.[3]?.dragon?.[0]>0&&e.party_shield?.[0]>0));
    const t=r.events.find(e=>e.targeting).targeting;
    assert.deepEqual(t.weights,[75,75,100,150]);
    assert.equal(t.chances[3],.375);
    const u=c.job.units[3],options=panelOptions(db,"party",u);
    assert(["103","128"].every(key=>options.caverns.includes(key)));
    assert(["23051","21043"].every(key=>options.cones.includes(key)));
    u.cavern_id="103"; u.cone_id="21043";u.superimposition=5;
    roundtrip(c);
    assert.equal(plan({task:"preview",gear:c.gear,job:c.job}).builds[3].pieces.length,6);
  }
  if(["saber","welt"].includes(id)){
    const result=plan({task:"plan",...c}).result;
    assert.equal(result.status,"clear",id);
    assert(result.av<=c.job.max_av);
    assert.equal(result.active_dim_slot,id==="welt"?3:0);
  }
}
const dimensions=starterSetup(db,"hoolay","saber");
putMember(dimensions,2,partner(db,"1004"));
dimensions.job.active_dim_slot=2;
putMember(dimensions,0,dimensions.job.units[2]);
assert.equal(dimensions.job.active_dim_slot,0);
const dimSaved=roundtrip(dimensions);
const dimTrace=run({...dimensions.job,op:"search",width:1,seed:1});
assert.equal(dimTrace.active_dim_slot,0);
dimSaved.job.use_tech=[false,true,true,true];
assert.throws(()=>parseShared(JSON.stringify(dimSaved)));
putMember(dimensions,0,partner(db,"1213"));
assert.equal(dimensions.job.active_dim_slot,-1);
roundtrip(dimensions);
// Comparisons always search from the editable setup and retain rare winners.
const investment=setupFor(db);
const untouched=structuredClone(investment);
const reductions=plan({task:"compare",axis:"eidolons",config:investment});
assert.deepEqual(investment,untouched);
assert.equal(reductions.count,11);
assert.equal(reductions.end,11);
assert.equal(reductions.rows.reduce((n,r)=>n+r.checked,0),352);
assert(reductions.rows.every(r=>!r.verification));
assert(reductions.rows.every(r=>r.config.job.units.every((u,i)=>u.cone_id===untouched.job.units[i].cone_id)));
const budgets=plan({task:"compare",axis:"rolls",config:investment,limit:2});
assert.deepEqual(investment,untouched);
assert.equal(budgets.count,41);
assert.equal(budgets.rows[0].verification.clears,13);
const unusual=budgets.rows[1];
assert.equal(unusual.status,"clear");
assert.equal(unusual.seed,27);
assert.equal(unusual.av,0);
assert.deepEqual(unusual.rolls,[35,35,35,35]);
assert.deepEqual(unusual.verification,{first:33,count:500,clears:0});
roundtrip(unusual.config);
const restoreRare=plan({task:"plan",...unusual.config});
assert.equal(restoreRare.job.seed,unusual.seed);
assert.equal(restoreRare.result.av,unusual.av);
const moreRare=plan({task:"verify",job:restoreRare.job,path:restoreRare.result.path,first:533,count:10000});
assert.deepEqual(moreRare.wins,[1348,1491,1700,2158,4097,7997,10456]);
console.log("Investment comparison · 11 rank reductions and 35 useful rolls per character · 7/10000");
for(const id of ["acheron","ashveil"]){
  for(const stage of ["pompom","lance-of-fury"]){
    const config=starterSetup(db,stage,id);
    roundtrip(config);
    const {result}=plan({task:"plan",...config});
    assert.equal(result.status,"clear",stage+" "+id);
    const report=plan({task:"preview",job:config.job,gear:config.gear});
    assert.equal(report.builds.flatMap(b=>b.pieces).length,24);
    if(stage==="lance-of-fury"){
      assert.equal(result.verification.clears,1);
      assert.equal(result.verification.count,2000);
      assert.equal(result.waves.length,2);
      assert(result.waves.every(av=>av<150));
    }
    if(id==="acheron"){
      assert(result.events.some(e=>e.rainblades?.length===3&&e.target.includes("→")));
      const i=config.job.units.findIndex(u=>u.char_id==="1308");
      assert(result.events.every(e=>e.energy[i]<=9));
      config.job.all_targets=true;roundtrip(config);
      putMember(config,i,partner(db,"1106"));
      assert(!Object.hasOwn(config.job,"all_targets"));
      roundtrip(config);
    }else assert(result.events.some(e=>e.resources?.some(k=>k?.gluttony>0)));
  }
}
{
  const c=setupFor(db,"yabuli","evanescia");
  c.gear.mode="pace";c.goal="first";
  roundtrip(c);
  const query={op:"breakpoints",unit:c.job.units[0],turns:2,deadline:150};
  const crossing=run(query).options;
  assert.deepEqual(crossing.map(v=>v.unit.spd),[133.4,134.032,133.3]);
  assert.deepEqual(crossing.map(v=>v.build.speed_rolls),[11,0,12]);
  assert.deepEqual(crossing.map(v=>v.build.pace.meets),[true,true,false]);
  for(const v of crossing)assert(Math.abs(v.build.pace.time-20000/v.unit.spd)<1e-8);
  const impossible=run({...query,turns:12,max_subs:0}).options;
  assert.equal(impossible.length,1);
  assert.equal(impossible[0].build.pace.kind,"fastest");
  assert.equal(impossible[0].build.pace.minimum,null);
  assert.match(run({...query,deadline:0}).error,/AV cutoff/);
  assert.match(run({...query,eagle:0.5}).error,/integer/);
  const data=plan({task:"plan",...c});
  assert.equal(data.result.status,"clear");
  assert.equal(data.stats.checked,2);
  assert.equal(data.result.verification.clears,633);
  assert.deepEqual(data.builds.map(b=>b.speed_rolls),[0,0,0,0]);
  assert(data.builds.every(b=>b.pieces[3].main_key==="SpeedDelta"&&b.pace.meets));
  const edited=setupFor(db,"hoolay","party");
  const g=edited.gear;
  g.mode="pace";g.compare_eagle=true;
  g.pace.slots[0]={turns:3,bonus:6,eagle:1};
  g.pace.slots[2]={turns:2,bonus:-2.5,eagle:2};
  g.pace.entry=false;g.pace.slower=true;g.pace.deadline=140.5;g.active[3]=false;
  putMember(edited,2,edited.job.units[0]);
  assert.equal(g.pace.slots[2].turns,3);
  roundtrip(edited);
  const variants=run({...edited.job,gear:g,op:"variants"});
  assert(!variants.error);
  assert.equal(variants.teams.length,new Set(variants.teams.map(v=>v.join(","))).size);
  for(const ids of variants.teams){
    const team=ids.map(id=>variants.pool[id]);
    assert.deepEqual(team[3].unit,edited.job.units[3]);
    for(const [i,v] of team.slice(0,3).entries()){
      const p=v.build.pace,slot=g.pace.slots[i];
      assert(!p.entry);
      assert.equal(p.eagle,v.unit.cavern_id==="110"?slot.eagle:0);
      assert.equal(p.time,(slot.turns*10000-p.eagle*2500)/(v.unit.spd+slot.bonus));
      assert.equal(p.meets,p.time<140.5-1e-8);
    }
  }
  assert(variants.pool.some(v=>v.build?.pace.kind==="below"));
  const corrupt=JSON.parse(serializeSetup(edited));
  corrupt.gear.pace.slots[1].turns=12.3;
  assert.throws(()=>parseShared(JSON.stringify(corrupt)));
  console.log("AV breakpoint search · Yabuli · four SPD boots · 633/2000");
}
const edits=structuredClone(cfg);
edits.job.use_tech[3]=false;
edits.gear.active[3]=false;
putMember(edits,0,edits.job.units[3]);
assert.equal(edits.job.units[3].char_id,"1015");
assert.equal(edits.job.use_tech[0],false);
assert.equal(edits.gear.active[0],false);
putMember(edits,3,partner(db,"1217"));
edits.job.units[3].cone_id="21021";
edits.job.units[3].healing=22.24;
edits.job.units[0].relic_mains={feet:"spd"};
const saved=roundtrip(edits);
assert(!run({...edits.job,op:"search",width:1}).error);
const injected=structuredClone(saved);
injected.job.path=[["wait",-1,-1]];
injected.job.units[0].name="Unknown";
assert.deepEqual(parseShared(JSON.stringify(injected)),edits);
for(const mutate of [x=>x.units[0].char_id=x.units[2].char_id,x=>x.units[0].cone_id="23061",
  x=>x.width=0,x=>x.units[0].spd=700,x=>x.stage="moc-11",x=>x.team="constructor"]){
  const invalid=structuredClone(saved);
  mutate(invalid.job);
  assert.throws(()=>parseShared(JSON.stringify(invalid)));
}
// A low-damage panel leaves Decaying Shadow alive for a control roll.
// Both arms must take the original delay. Protection follows the attack.
{
  const {job}=setupFor(db,"hoolay","evanescia");
  for(const u of job.units)Object.assign(u,{eidolon:0,spd:100,res:0,cr:30,hp:5000,defense:2500,atk:1800});
  for(const enabled of [true,false]){
    const r=run({...job,op:"search",width:1,seed:8,global_sw:enabled});
    const hit=r.events.find(e=>e.action.includes("Imprisonment delays Aeon ★ Aha"));
    assert(hit);
    const activations=r.events.filter(e=>e.stage_notes?.some(s=>s.includes("Firewall activates")));
    assert.equal(activations.length,enabled?1:0);
    if(enabled)assert.equal(activations[0],hit);
  }
}
{
  const c=setupFor(db,"hoolay","nova-moc");
  Object.assign(c.job,{global_aha:true,global_castorice:true,global_sw:true,
    global_aha_base_spd:106,shared_shadow:true,width:24});
  roundtrip(c);
  const r=run({...c.job,op:"search",seed:16,verify:1000,first:1001});
  assert.equal(r.status,"clear");
  assert.equal(r.verification.clears,1);
  assert(r.events.some(e=>e.action.includes("Castorice saves Welt")));
  assert.equal(r.globals.instant_spd,106);
  for(const [disabled,expected] of [["global_aha","Cycle expired"],["global_castorice","Ally defeated"],["global_sw","Both waves cleared"]]){
    const repeat=run({...c.job,op:"replay",seed:16,path:r.path,[disabled]:false});
    assert.equal(repeat.stop||repeat.reason,expected);
  }
  const control=run({...c.job,op:"search",width:1,seed:2,global_aha:false});
  const original=control.events.findIndex(e=>e.action.includes("Imprisonment delays Trailblazer"));
  const protect=control.events.findIndex(e=>e.action.includes("Silver Wolf blocks subsequent control"));
  assert(original>=0&&protect>original&&control.events[original].av===control.events[protect].av);
}
const featured=run({op:"cones",team:"silver-wolf",stage:"pompom"});
assert.deepEqual(db.supported_cones,featured.supported);
assert.equal(Object.keys(featured.cones).length,35);
let coneChoices=0;
for(const team of ["silver-wolf","nova","waveflair"]){
  const c=setupFor(db,"hoolay",team);
  for(const u of c.job.units){
    const ids=panelOptions(db,team,u).cones;
    assert.equal(ids[0],u.cone_id);
    for(const id of ids){
      assert(db.cones[id]);
      u.cone_id=id;
      u.superimposition=3;
      roundtrip(c);
      coneChoices++;
    }
  }
  const panel=plan({task:"preview",job:c.job,gear:{...c.gear,mode:"target"}});
  assert.deepEqual(panel.units.map(u=>u.cone_id),c.job.units.map(u=>u.cone_id));
  assert(!run({...c.job,op:"search",width:1,units:panel.units}).error);
}
assert.equal(coneChoices,75);
for(const team of ["evanescia","silver-wolf","nova","waveflair"]){
  const c=setupFor(db,"pompom",team);
  Object.assign(c.job.units[3],{res:29.99,planar_id:"310",ehr:70,healing:34.56,be:60});
  roundtrip(c);
  assert(!run({...c.job,op:"search",seed:1,width:1}).error);
}
assert(read("beta.js").includes("Exact replays"));
const yt=setupFor(db);
for(const u of yt.job.units){
  for(const id of panelOptions(db,yt.job.team,u).cones){
    u.cone_id=id;u.superimposition=id==="21064"?5:1;
    roundtrip(yt);
    assert(!run({...yt.job,op:"replay",seed:21,path:[]}).error);
  }
}
for(const team of ["silver-wolf","nova","waveflair"]){
  const {job,attempts}=setupFor(db,"pompom",team);
  checkJob(job,attempts,true);
}
for (const [stage,s] of Object.entries(stages)) {
  if(!s.other)continue;
  const base=setupFor(db,stage);
  const other=setupFor(db,s.other);
  assert.equal(stages[s.other].other,stage);
  assert.deepEqual(overlap(base.job,other.job),[]);
  assert.equal(overlap(base.job,setupFor(db,s.other,base.job.team).job).length,4);
  for(const team of Object.keys(teamOptions(stage))){
    const {job,attempts}=setupFor(db,stage,team);
    const otherTeam=partnerPreset(db,job);
    const pair=setupFor(db,s.other,otherTeam);
    assert.equal(overlap(pair.job,job).length,0);
    if(s.other==="yabuli"&&team!=="evanescia")assert(!otherTeam.startsWith("nova"));
    checkJob(job,attempts,stage!=="yabuli"||!team.startsWith("nova"));
    if(team==="party"){
      const {builds,units}=plan({task:"preview",job,gear:gear});
      assert.equal(builds.flatMap(b=>b.pieces).length,24);
      const trace=plan({task:"replay",job:{...job,units,global_aha:true,global_sw:true},path:[],seed:1});
      assert(trace.details.some(d=>d?.formation?.length));
    }
    if(team==="evanescia") {
      const {result,builds}=plan({task:"plan",job,goal:"first",attempts:1,trials:25,gear:{...gear,mode:"target"}});
      assert.equal(builds.flatMap(b=>b.pieces).length,24);
      assert.equal(result.status,"clear");
      assert.equal(result.waves.length,2);
    }
  }
}
for(const stage of ["hoolay","swarm-nightmare"]){
  const other=stages[stage].other;
  const all=floorSetups(db,stage);
  assert.equal(all.length,12);
  assert(all.every(c=>c.goal==="repeat"&&c.attempts===32&&c.first===1&&c.trials===2000));
  const account={global_aha:true,global_aha_base_spd:108,global_sw:true,global_castorice:true,elite_energy:10};
  for(const c of floorSetups(db,stage,null,account)){
    for(const [k,v] of Object.entries(account))assert.equal(c.job[k],v);
    roundtrip(c);
  }
  const combos=compatiblePairs(other,checkedTeams);
  assert(combos.length>1);
  for(const {pair:[a,b]} of combos){
    assert.equal(a.job.stage,stage);
    assert.equal(b.job.stage,other);
    assert.equal(overlap(a.job,b.job).length,0);
    assert.equal(a.result.status,"clear");
    assert.equal(b.result.status,"clear");
  }
  const lock=combos[0].pair[0], eligible=floorSetups(db,stage,lock);
  assert(eligible.length>0&&eligible.length<6);
  assert(eligible.every(c=>c.job.stage===other&&!overlap(lock.job,c.job).length));
  // Ranking may only see the training clears. Reversing verification data
  // must leave the order unchanged.
  const rows=checkedTeams.map(r=>({...r,result:{...r.result,verification:{clears:2000-r.result.verification.clears}}}));
  const ids=groups=>groups.map(g=>g.pair.map(r=>r.job.team));
  assert.deepEqual(ids(compatiblePairs(stage,rows)),ids(combos));
  const slow={...lock,result:{...lock.result,waves:[1,150]}};
  assert.equal(compatiblePairs(stage,[slow,combos[0].pair[1]]).length,0);
}
const probeJobs=floorSetups(db,"hoolay").filter(c=>c.job.team==="evanescia").map(c=>({...c,attempts:1,trials:2}));
const probeRecords=plan({task:"floor",setups:probeJobs});
assert.equal(probeRecords.length,2);
assert.equal(probeRecords[0].result.verification.first,130);
assert(probeRecords.every(r=>r.stats.tuning===128&&r.stats.ranked>=0&&r.stats.ranked<=128));
assert.throws(()=>plan({task:"floor",setups:[setupFor(db)]}),/Floor 12/);
assert.throws(()=>floorSetups(db,"pompom"),/Floor 12/);
assert.match(run({stage:"moc-11",op:"search"}).error,/stage/);
assert(run({op:"replay",path:[["ult",99,99]]}).error);
assert(run({op:"verify",path:[],verify:10001}).error);
assert.throws(()=>plan({task:"plan",first:1,job:eva,attempts:-1}),/seeds/);
console.log("Packaged Rust engine and planning worker passed. "+bytes.length+" bytes.");
