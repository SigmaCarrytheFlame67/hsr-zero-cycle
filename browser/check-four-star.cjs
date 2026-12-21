"use strict";
const assert=require("node:assert/strict");
const profiles=require("./profiles.js");
const {cones}=require("../solver/engine/teams/cones.json");
const createPlanner=require("./dist/planner.js");

module.exports=function checkFourStar(run,db){
  const codec=require("./setups.js")(db,profiles);
  const seen=new Map();
  const plan=createPlanner(req=>{
    if(req.op==="search")assert(!req.path);
    return run(req);
  });
  assert.throws(()=>profiles.fourStarFloor(db,"pompom"));
  for(const stage of ["hoolay","swarm-nightmare"]){
    const setups=profiles.fourStarFloor(db,stage);
    assert.deepEqual(setups,profiles.fourStarFloor(db,profiles.stages[stage].other));
    const records=plan({task:"floor",setups});
    assert.equal(records.length,2);
    const all=records.flatMap(r=>r.job.units);
    assert.equal(new Set(all.map(u=>u.char_id)).size,8);
    assert.equal(all.reduce((n,u)=>n+u.eidolon,0),6);
    assert(all.every(u=>cones[u.cone_id].rarity===4));
    assert.deepEqual(all.filter(u=>u.cone_id==="21065").map(u=>u.superimposition).sort(),[3,4]);
    assert.deepEqual(all.filter(u=>u.cone_id==="21064").map(u=>u.superimposition),[5,5]);
    assert.equal(profiles.compatiblePairs(stage,records).length,1);
    for(const {config,job,result,builds} of records){
      assert.deepEqual(config,codec.parseShared(codec.serializeSetup(config)));
      assert.deepEqual([config.first,config.attempts,config.goal],[1,16,"repeat"]);
      assert.deepEqual([job.global_sw,job.global_aha,job.global_aha_base_spd,job.global_castorice,job.elite_energy],[true,true,94,false,15]);
      assert.equal(result.status,"clear");
      assert.equal(result.waves.length,2);
      assert(result.waves.every(av=>av<150));
      assert.equal(result.verification.count,2000);
      assert.equal(result.verification.first,145);
      assert(result.verification.clears>0);
      assert.deepEqual(plan({task:"replay",job,path:result.path,seed:job.seed}).events,result.events);
      assert.equal(builds.length,4);
      for(const b of builds){
        assert.equal(b.useful,35);
        assert.equal(b.pieces.length,6);
        for(const piece of b.pieces){
          assert.equal(piece.lines.length,4);
          assert.equal(new Set(piece.lines.map(l=>l.key)).size,4);
          assert(piece.lines.every(line=>line.key!==piece.main_key&&line.count<=6));
        }
      }
      const gear={units:job.units,builds};
      if(seen.has(job.team))assert.deepEqual(gear,seen.get(job.team));
      else seen.set(job.team,gear);
    }
  }
  assert.equal(seen.size,2);
  console.log("Floor 12 · two rotations · same eight builds · 48 relics · four-star cones");
};
