"use strict";
const assert=require("node:assert/strict");
const profiles=require("./profiles.js");
const {setupFor,partner,putMember,panelOptions}=profiles;
const createPlanner=require("./dist/planner.js");

module.exports=function checkSets(run,db){
  const codec=require("./setups.js")(db,profiles);
  const plan=createPlanner(run);
  let pairs=0;
  const verify=(c,slot)=>{
    const before=structuredClone(c),u=c.job.units[slot];
    const allowed=panelOptions(db,c.job.team,u);
    const result=plan({task:"compare",axis:"sets",slot,config:c});
    assert.deepEqual(c,before);
    assert.equal(result.rows.length,result.count);
    const ids=new Set();
    for(const row of result.rows){
      const opt=row.option;
      assert.equal(opt.slot,slot);
      assert(allowed.caverns.includes(opt.cavern_id));
      assert(allowed.planars.includes(opt.planar_id));
      const key=opt.cavern_id+"-"+opt.planar_id;
      assert(!ids.has(key));
      ids.add(key);
      const copy=codec.parseShared(codec.serializeSetup(row.config));
      assert.deepEqual(copy,row.config);
      assert.equal(copy.gear.mode,"target");
      assert.equal(copy.gear.compare_eagle,false);
      assert.equal(copy.job.units[slot].cavern_id,opt.cavern_id);
      assert.equal(copy.job.units[slot].planar_id,opt.planar_id);
      assert.equal(copy.job.units[slot].cone_id,u.cone_id);
      assert.equal(copy.job.units[slot].eidolon,u.eidolon);
      if(c.gear.mode==="fixed")for(let i=0;i<4;i++)if(i!==slot){
        assert.equal(copy.gear.active[i],false);
        assert.equal(row.rolls[i],null);
        assert.deepEqual(copy.job.units[i],c.job.units[i]);
      }
      const {builds}=plan({task:"preview",job:copy.job,gear:copy.gear});
      const b=builds[slot];
      assert.equal(b.pieces.length,6);
      assert.equal(b.spd,row.spd[slot]);
      assert.equal(b.useful,row.rolls[slot]);
      assert(b.useful<=copy.gear.max_subs);
      assert(b.pieces.every(p=>p.lines.every(l=>l.key!==p.main_key&&l.count<=6)));
    }
    assert(result.rows[0].option.current);
    if(u.char_id==="1506")assert.deepEqual([...ids],["129-325"]);
    return result;
  };
  for(const team of Object.keys(db.presets).concat("party")){
    const base=setupFor(db,"pompom",team);
    for(const [i,u] of (team==="party"?db.party.units:base.job.units).entries()){
      const c=structuredClone(base);
      const slot=team==="party"?0:i;
      if(team==="party")putMember(c,slot,partner(db,u.char_id));
      c.attempts=1;c.trials=1;c.goal="fast";c.job.width=1;
      pairs+=verify(c,slot).count;
    }
  }
  const pearl=verify(setupFor(db),3);
  assert.equal(pearl.count,10);
  assert.deepEqual(pearl.rows.filter(o=>o.verification).map(o=>[o.option.cavern_id,o.option.planar_id,o.seed,o.av,o.verification.clears]),[["133","310",21,0,13]]);
  const other=setupFor(db,"yabuli","evanescia");
  other.gear.mode="nearby";other.gear.compare_eagle=true;
  other.gear.active=[false,true,false,true];
  other.job.units[1].relic_mains={feet:"spd"};
  other.job.units[1].planar_id="329";
  other.attempts=1;other.trials=1;other.goal="first";other.job.width=1;
  const row=verify(other,1).rows[0];
  assert.deepEqual(row.config.gear.active,[false,true,false,true]);
  assert.equal(row.config.job.units[1].relic_mains.feet,"spd");
  assert.equal(row.config.job.units[1].planar_id,"329");
  assert.throws(()=>plan({task:"compare",axis:"sets",slot:4,config:other}),/slot/);
  const source=setupFor(db);
  source.gear.mode="sets";
  const variants=c=>run({op:"variants",stage:c.job.stage,team:c.job.team,units:c.job.units,gear:c.gear});
  const auto=plan({task:"plan",...source});
  assert.equal(auto.result.status,"clear");
  assert.equal(auto.job.seed,14);
  assert.equal(auto.result.av,0);
  assert.equal(auto.stats.panels,39);
  assert.equal(auto.result.verification.clears,6);
  assert.deepEqual(auto.builds.map(b=>b.speed_rolls),[1,26,15,12]);
  assert.equal(auto.job.units[1].cavern_id,"110");
  assert.equal(auto.job.units[1].planar_id,"308");
  const kept=profiles.keepSets(source,auto.job.units);
  assert.equal(kept.gear.mode,"target");
  assert.equal(source.gear.mode,"sets");
  assert.equal(source.job.units[1].cavern_id,"130");
  for(const cfg of [source,kept])assert.deepEqual(codec.parseShared(codec.serializeSetup(cfg)),cfg);
  const again=plan({task:"plan",...kept});
  assert.deepEqual(auto.builds,again.builds);
  assert.deepEqual(auto.job,again.job);
  assert.deepEqual(auto.result.path,again.result.path);
  assert.deepEqual(auto.result.verification,again.result.verification);
  require("./check-paired.cjs")(run,db,source,auto);
  for(let mask=1;mask<=15;mask++){
    const cfg=setupFor(db,"yabuli");
    cfg.gear.mode="sets";
    cfg.gear.compare_eagle=true;
    cfg.gear.active=cfg.gear.active.map((_,i)=>!!(mask&(1<<i)));
    cfg.job.units.forEach(u=>u.relic_mains={feet:"spd"});
    const {pool,teams}=variants(cfg);
    assert.equal(new Set(teams.map(row=>row.join())).size,teams.length);
    let expectedSingles=1;
    cfg.gear.active.forEach((yes,i)=>{
      const ids=new Set(teams.map(row=>row[i]));
      if(!yes){
        assert.equal(ids.size,1);
        const p=pool[teams[0][i]];
        assert.deepEqual(p.unit,cfg.job.units[i]);
        assert.equal(p.build,null);
        return;
      }
      const {options}=run({op:"alternatives",axis:"sets",team:cfg.job.team,units:cfg.job.units,slot:i,limit:64});
      expectedSingles+=options.length-1;
      const key=u=>u.cavern_id+"-"+u.planar_id;
      assert.deepEqual([...ids].map(id=>key(pool[id].unit)),options.map(key));
      for(const id of ids){
        const {build:b}=pool[id];
        assert.equal(b.pieces.length,6);
        assert.equal(b.pieces[3].main_key,"SpeedDelta");
        assert(b.pieces[3].lines.every(l=>l.key!=="SpeedDelta"));
        assert(b.pieces.every(p=>p.lines.every(l=>l.key!==p.main_key&&l.count<=6)));
        assert(b.useful<=40);
        assert(teams.some(row=>row[i]===id&&row.every((v,k)=>k===i||v===teams[0][k])));
      }
    });
    assert(teams.length>=expectedSingles&&teams.length<=expectedSingles+8);
    if(cfg.gear.active.filter(Boolean).length>1)assert(teams.length>expectedSingles);
  }
  const trials=plan({task:"compare",axis:"rolls",limit:1,config:{...source,attempts:1,trials:1}});
  assert.equal(trials.rows[0].config.gear.mode,"sets");
  console.log("Auto sets · 15 slot masks · selected sets replay under Build relics");
  console.log("Relic shortlists · "+pairs+" rebuilt set pairs · round-trip and legal pieces");
};
