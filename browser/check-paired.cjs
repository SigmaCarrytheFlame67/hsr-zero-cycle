"use strict";

const assert=require("node:assert/strict");
const createPlanner=require("./dist/planner.js");
const {setupFor}=require("./profiles.js");

module.exports=function checkPaired(run,db,config,opener){
  const plan=createPlanner(run);
  const record=({job,result:r})=>({job,path:r.path,next:r.verification.first+r.verification.count});
  const a=record(opener);
  const ranked=plan({task:"plan",...config,goal:"repeat"});
  const b=record(ranked);
  assert.equal(ranked.job.seed,17);
  assert.deepEqual(ranked.builds,opener.builds);
  assert.notDeepEqual(a.path,b.path);
  const calls=[];
  const compare=createPlanner(req=>{
    assert(["verify","diagnose","replay"].includes(req.op));
    return run(req);
  },d=>calls.push(d));
  const options={task:"paired",a,b,count:500};
  const before=structuredClone(options);
  const small=compare(options);
  assert.deepEqual(before,options);
  const full=compare({...options,count:10000});
  assert.deepEqual(calls.at(-1),{type:"progress",phase:"paired",now:20000,total:20000});
  assert.equal(full.first,60661);
  assert.equal(small.first,full.first);
  assert.deepEqual([full.a.length,full.b.length],[66,232]);
  assert.deepEqual(full.rows.map(x=>x.count),[57,223,9,9711]);
  for(const side of ["a","b"]){
    const {job,path}=options[side];
    const {verification}=run({...job,path,op:"verify",first:full.first,verify:10000});
    assert.deepEqual(full[side],verification.wins);
    assert.deepEqual(small[side],full[side].filter(n=>n<small.first+500));
    for(const row of full.rows){
      const sample=plan({task:"replay",job,path,seed:row.seed});
      assert.equal(sample.status==="clear",row.key==="both"||row.key===side);
      assert.equal(row[side].won,sample.status==="clear");
      if(!row[side].won)assert.equal(row[side].example,sample.mismatch?.example);
    }
  }
  const same=compare({...options,b:a,count:50});
  assert.equal(same.rows[0].count+same.rows[1].count,0);
  assert.equal(same.rows[0].seed,undefined);
  assert.throws(()=>compare({...options,b:{...b,path:[]}}),/winning plans/);
  assert.throws(()=>compare({...options,count:10001}),/trials/);
  assert.throws(()=>compare({...options,a:{...a,next:2147483647}}),/comparison seed/);
  // Compare across two different engines on the same side of Floor 12.
  const moc=team=>record(plan({task:"plan",...setupFor(db,"yabuli",team),goal:"first",trials:1}));
  const left=moc("evanescia"), right=moc("waveflair");
  assert.throws(()=>compare({...options,b:right}),/same encounter/);
  const floor=compare({task:"paired",a:left,b:right,count:100});
  assert.equal(floor.rows.reduce((n,r)=>n+r.count,0),100);
  for(const [k,r] of [["a",left],["b",right]]){
    assert.deepEqual(floor[k],plan({task:"verify",...r,first:floor.first,count:100}).wins);
  }
  console.log("Same-seed comparison · 57 only A · 223 only B · 9 both · Floor 12 cross-team replay");
};
