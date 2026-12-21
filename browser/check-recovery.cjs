"use strict";
const assert=require("node:assert/strict");
const {setupFor}=require("./profiles.js");
const createPlanner=require("./dist/planner.js");

module.exports=function checkRecovery(run,db){
  const original=createPlanner(run);
  const trials=[
    // team, stage, planning seed, changed seed, locked decisions, locked inputs
    ["evanescia","pompom",21,558,26,14],
    ["waveflair","pompom",1,33,10,6],
    ["nova","pompom",8,1,60,49],
    ["party","pompom",16,16,92,72],
    ["nova-moc","hoolay",9,55,71,29],
    ["nova-moc","swarm-nightmare",5,33,71,28],
    ["silver-wolf","lance-of-fury",19,33,20,20]
  ];
  for(const [team,stage,from,seed,n,kept] of trials){
    const config=setupFor(db,stage,team),job={...config.job,seed:from};
    const path=run({...job,op:"search"}).path;
    const prefix=path.slice(0,n);
    const blocked=original({task:"replay",job,seed,path:team==="party"?prefix:path});
    assert.equal(blocked.status,"stopped");
    assert.equal(blocked.mismatch.decision,n+1);
    assert.equal(blocked.events.filter(e=>e.input).length,kept);
    const first=config.first+config.attempts+(config.goal==="repeat"?128:0)+config.trials+50000;
    const query={task:"recover",seed,job,prefix,compare:{path,first}};
    const saved=structuredClone(query);
    const ops=[];
    const plan=createPlanner(q=>{
      ops.push(q.op);
      if(q.op==="resume"){
        assert.deepEqual(q.path,prefix);
        assert.equal(q.seed,seed);
        assert.equal(q.verify,0);
        assert.deepEqual(q.units,job.units);
        for(const key of ["route","condition","carry","compare"])assert(!Object.hasOwn(q,key));
      }
      return run(q);
    });
    const {r,found}=plan(query);
    assert(found);
    assert.deepEqual(query,saved);
    assert.deepEqual(ops,["resume","replay","replay","verify","verify"]);
    assert.equal(r.status,"clear");
    assert.equal(r.recovery.keep,n);
    assert.equal(r.recovery.kept,kept);
    assert.equal(r.recovery.startIndex,blocked.events.length);
    assert.deepEqual(r.events.slice(0,blocked.events.length),blocked.events);
    assert.deepEqual(r.path.slice(0,n),prefix);
    assert.equal(r.recovery.sample.count,500);
    assert.equal(r.recovery.sample.first,first);
    if(stage!=="pompom"){
      assert.equal(r.waves.length,2);
      assert(r.waves.every(x=>x<150));
    }
    const q={...job,op:"resume",seed,path:prefix};
    assert(run({...q,path:[...prefix,["illegal",-1,-1]]}).error);
    assert(run({...q,verify:1}).error);
    if(team==="evanescia"){
      assert.equal(r.av,0);
      assert.equal(r.path.length,33);
      assert.deepEqual([r.recovery.old,r.recovery.sample.clears],[13,2]);
      assert.equal(r.events[r.recovery.firstInput].actor,"Evanescia");
      const earlier=original({...query,rewind:3});
      assert.equal(earlier.r.recovery.kept,13);
      const miss=original({task:"replay",job,seed:35,path});
      const fail=original({task:"recover",job,seed:35,prefix:path.slice(0,miss.used)});
      assert.equal(fail.found,false);
      assert.match(run({...q,path}).error,/Prefix stopped before decision 27/);
      const untouched=run({...q,op:"search",seed:from,path:[["illegal",-1,-1]]});
      assert.deepEqual(untouched.path,path);
    }
    if(team==="waveflair"){
      assert.deepEqual([r.recovery.old,r.recovery.sample.clears],[228,13]);
      assert(Math.abs(r.av-112.64831752587669)<1e-8);
    }
  }
  console.log("Recoveries · four search engines · unchanged events and independent prefix checks");
};
