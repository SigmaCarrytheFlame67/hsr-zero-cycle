"use strict";
const assert=require("node:assert/strict");
const {setupFor,starterSetup}=require("./profiles.js");
const createPlanner=require("./dist/planner.js");

module.exports=function checkTargets(run,db,baseline){
  const plan=createPlanner(run);
  const test=({job,result})=>{
    const before=structuredClone(job);
    const args={task:"hitTests",job,path:result.path};
    const d=plan(args);
    assert.deepEqual(job,before);
    assert.equal(d.seed,job.seed);
    assert.equal(d.rows.length,result.targets.length);
    for(const [i,row] of d.rows.entries()){
      const slots=result.targets.map(v=>v===11?4:v);
      assert.equal(row.slot,slots[i]);
      const orig=row.options.filter(x=>x.original);
      assert.equal(orig.length,1);
      assert.equal(orig[0].slot,row.slot);
      for(const x of row.options){
        if(x.original)continue;
        const branch={...job,forced:x.forced};
        const r=plan({task:"replay",job:branch,path:result.path,seed:d.seed});
        assert.equal(x.clear,r.status==="clear");
        assert.equal(x.av,r.av);
        assert.deepEqual(r.targets.slice(0,i),result.targets.slice(0,i));
        const t=r.events.filter(e=>e.targeting)[i].targeting;
        assert(t.pinned);
        assert.equal(t.slot,x.slot);
        assert.equal(x.chance,t.chances[x.slot]);
        assert.equal(t.natural,result.events.filter(e=>e.targeting)[i].targeting.natural);
        if(!x.clear)assert.deepEqual(r.mismatch,x.mismatch);
        if(x.adjusted){
          const alt=plan({task:"replay",job:branch,path:x.adjusted,seed:d.seed});
          assert.equal(alt.status,"clear");
          assert.equal(alt.events.filter(e=>e.targeting)[i].targeting.slot,x.slot);
        }
      }
    }
    return d.rows;
  };
  const [first]=test(baseline);
  assert.equal(first.slot,1);
  assert.equal(first.weight,.25);
  assert.equal(first.options[0].mismatch.next,3);
  assert.equal(first.options[2].mismatch.next,4);
  assert.match(first.options[3].mismatch.example,/170\.886 \/ 180 Energy/);
  const dragon=plan({task:"plan",...starterSetup(db,"pompom","souldragon")});
  const rows=test(dragon);
  assert.deepEqual(rows.map(r=>r.weight),[.1875,.375,.5625,.1875,.625,1,1]);
  assert.match(rows[1].options[0].mismatch.example,/133\.150 \/ 135 Energy/);
  assert.equal(rows[2].options.filter(x=>x.adjusted).length,2);
  const pins=[null,3,null,1];
  const pinned=test({...dragon,job:{...dragon.job,forced:pins}});
  assert.deepEqual(pinned[1].options[2].forced,[null,2,null,1]);
  assert.deepEqual(pins,[null,3,null,1]);
  // Lower damage lets the Daybreaks attack while the flock is present.
  const c=setupFor(db,"pompom","waveflair");
  c.attempts=1;c.goal="first";
  Object.assign(c.job,{width:6,max_av:800});
  for(const u of c.job.units){u.atk*=.75;u.cd*=.75;u.eidolon=0}
  const w=plan({task:"plan",...c}),bird=test(w);
  assert.equal(bird[0].options.length,4);
  assert.equal(bird[1].options[4].chance,.2);
  assert.equal(bird[1].weight,1);
  assert(run({...c.job,op:"search",forced:[4]}).error);
  const ignored=run({...c.job,op:"replay",path:[],seed:1,forced:[4]});
  assert(!ignored.events.find(e=>e.targeting).targeting.pinned);
  assert.throws(()=>plan({task:"hitTests",job:{...w.job,stage:"hoolay"},path:[]}),/King Pom-Pom/);
  assert.throws(()=>plan({task:"hitTests",job:w.job,path:[]}),/original rotation/);
  console.log("Single-hit changes · 25% Yao Guang · 7 Dan Heng hits · 5 targets during Fever");
};
