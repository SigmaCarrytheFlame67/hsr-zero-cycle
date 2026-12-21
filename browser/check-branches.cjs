"use strict";
const assert=require("node:assert/strict");
const {setupFor,teamOptions}=require("./profiles.js");
const createPlanner=require("./dist/planner.js");

module.exports=function checkBranches(run,db){
  // An opening must already be visible with an empty input list.
  for(const team of Object.keys(teamOptions("pompom"))){
    const {job}=setupFor(db,"pompom",team);
    const slots=run({...job,op:"openings",first:1,verify:24}).slots;
    assert.equal(slots.length,24);
    for(const [i,slot] of slots.entries()){
      const observed=run({...job,op:"replay",path:[],seed:1+i});
      const hit=observed.targets[0];
      assert.equal(slot,hit===11?4:hit??null);
      assert(!observed.events.some(e=>e.input));
      const t=observed.events.find(e=>e.targeting)?.targeting;
      if(slot==null){assert(!t);continue}
      assert.equal(t.slot,slot);
      assert.equal(t.natural,slot);
      assert.equal(t.pinned,false);
      assert(Math.abs(t.chances.reduce((a,b)=>a+b,0)-1)<1e-10);
      assert.equal(t.total,t.weights.reduce((a,b)=>a+b,0));
      assert.equal(t.chances[slot],t.weights[slot]/t.total);
      const other=(slot+1)%4;
      const alternate=run({...job,op:"replay",path:[],seed:1+i,forced:[other]});
      assert.deepEqual(alternate.events.find(e=>e.targeting)?.targeting,{...t,slot:other,pinned:true});
    }
    assert.match(run({...job,op:"openings",first:1,verify:4,forced:[2]}).error,/natural targeting/);
  }
  const plan=createPlanner(run);
  const data=plan({task:"plan",...setupFor(db,"pompom","waveflair")});
  const {job,result:{verification:v,path}}=data;
  const first=v.first+v.count+10000,attempts=32,trials=2000;
  const rankFirst=first+attempts,testFirst=rankFirst+512;
  const input={task:"branches",job,path,first,attempts,trials};
  const start=structuredClone(input);
  let searches=0,selection=false,testing=false;
  const branch=createPlanner(q=>{
    assert.deepEqual(q.units,job.units);
    assert.equal(q.buff,job.buff);
    assert.equal(q.max_av,job.max_av);
    assert.deepEqual(q.forced,[]);
    if(q.op==="search"){
      assert(!testing&&!selection);
      assert.equal(q.seed,first+searches++);
      for(const k of ["path","route","carry","condition"])assert(!Object.hasOwn(q,k));
    }
    if(q.op==="openings"||q.op==="verify"){
      if(q.first>=testFirst){
        assert(selection);
        testing=true;
      }else{
        if(q.op==="verify")selection=true;
        assert(!testing&&q.first>=rankFirst&&q.first+q.verify<=testFirst);
      }
    }
    return run(q);
  });
  const d=branch(input);
  assert.deepEqual(input,start);
  assert.equal(searches,attempts);
  assert(testing);
  assert.equal(d.testFirst,testFirst);
  assert.equal(d.rows.reduce((sum,r)=>sum+r.count,0),trials);
  assert.deepEqual(d.rows.flatMap(r=>r.wins).sort((a,b)=>a-b),d.wins);
  assert.equal(d.single+d.gained-d.lost,d.wins.length);
  assert.equal(d.wins.length,new Set(d.wins).size);
  assert.deepEqual([d.original,d.single,d.wins.length,d.gained,d.lost],[907,1081,1812,805,74]);
  const route=id=>d.routes.find(r=>r.id===id).path;
  for(const [key,{seed,slot}] of Object.entries(d.examples)){
    const row=d.rows.find(r=>r.slot===slot);
    const compare=plan({task:"replay",job,seed,path:route(d.fixed)});
    const adapted=plan({task:"replay",job,seed,path:route(row.plan)});
    assert.equal(compare.targets[0],slot);
    assert.equal(adapted.targets[0],slot);
    assert.equal(adapted.status==="clear",key==="gain");
    assert.equal(compare.status==="clear",key==="loss");
    if(key==="gain"){
      assert.equal(compare.mismatch.decision,43);
      assert.equal(compare.mismatch.next,19);
      assert.match(compare.mismatch.example,/125\.370 \/ 130 Energy/);
    }
  }
  // Independent cohort. Choose the action list from observations before
  // asking the engine whether that list wins. Never choose by the result.
  const observed=run({...job,op:"openings",first:50001,verify:10000}).slots;
  const assigned=observed.map(slot=>d.rows.find(r=>r.slot===slot).plan);
  const scored=new Map(d.routes.map(r=>{
    const batch=run({...job,op:"verify",path:r.path,first:50001,verify:10000}).verification;
    return [r.id,new Set(batch.wins)];
  }));
  assert.equal(scored.get(0).size,4488);
  assert.equal(scored.get(d.fixed).size,5536);
  assert.equal(assigned.filter((id,i)=>scored.get(id).has(50001+i)).length,9124);
  assert.throws(()=>branch({...input,job:{...job,forced:[0]}}),/natural targeting/);
  assert.throws(()=>branch({...input,first:2147483647}),/trial/);
  console.log("Opening policy · 4,488 original, 5,536 fixed and 9,124 adaptive / 10,000");
};
