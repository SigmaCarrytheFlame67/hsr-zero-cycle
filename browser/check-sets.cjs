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
  console.log("Relic shortlists · "+pairs+" rebuilt set pairs · round-trip and legal pieces");
};
