"use strict";
const assert=require("node:assert/strict");
const {setupFor}=require("./profiles.js");
const createPlanner=require("./dist/planner.js");

module.exports=function checkDamage(run,db){
  const plan=createPlanner(run);
  let tested=0;
  for(const stage of ["pompom","hoolay","yabuli","swarm-nightmare","lance-of-fury"]){
    const cfg=setupFor(db,stage,"evanescia");
    const {job,result:r}=plan({task:"plan",...cfg,goal:"first"});
    assert.equal(r.status,"clear");
    const a=plan({task:"rolls",job,path:r.path});
    const cases=a.rows.flatMap(row=>row.options);
    assert.equal(a.tests,cases.length);
    const seen=new Set();
    for(const row of a.rows){
      const {id,event,packet,bounce,original}=row;
      assert(!seen.has(id));
      seen.add(id);
      const group=bounce?"bounces":"hits";
      const h=r.details[event][group][packet];
      assert.equal(h.target,row.victim);
      assert.equal(h.name,row.name);
      assert(row.chance>0&&row.chance<1);
      if(bounce){
        assert.equal(h.target,original);
        assert.equal(row.chance,1/(1+row.options.length));
      }else{
        assert.equal(Number(h.crit),original);
        assert.equal(row.chance,h.crit?h.rate:1-h.rate);
        assert.equal(row.options.length,1);
      }
      // The fast outcome table does not record a timeline. Compare every
      // alternative against a fresh full replay with damage and RNG details.
      for(const o of row.options){
        const roll_change={id,bounce,original,choice:o.choice};
        assert.notEqual(o.choice,original);
        const v=plan({task:"replay",job:{...job,roll_change},path:r.path,seed:job.seed});
        const next=v.details[event][group][packet];
        assert.equal(bounce?next.target:+next.crit,o.choice);
        assert.equal(v.status==="clear",o.clear);
        assert.equal(v.used,o.used);
        assert.equal(v.av,o.av);
        assert.deepEqual(v.mismatch,o.mismatch);
        assert.deepEqual(v.roll_change,roll_change);
        if(stage==="pompom"&&event===32&&packet===1&&!bounce){
          assert.equal(original,0);
          assert.deepEqual(v.events.slice(0,event),r.events.slice(0,event));
          assert.equal(Math.round(h.damage),34714);
          assert.equal(Math.round(next.damage),129573);
          assert.equal(r.details[34].hits.findIndex(h=>h.killed),8);
          assert.equal(v.details[34].hits.findIndex(h=>h.killed),1);
          assert.equal(v.mismatch.next,15);
          assert(v.mismatch.pass);
        }
        tested++;
      }
    }
    if(stage!=="pompom")continue;
    const crit=a.rows.filter(row=>!row.bounce);
    assert.equal(crit.length,48);
    assert.equal(crit.filter(row=>row.original).length,44);
    assert.equal(crit.filter(row=>!row.options[0].clear).length,7);
    const bounces=a.rows.filter(row=>row.bounce);
    assert.equal(bounces.length,40);
    assert.equal(bounces.filter(row=>row.options.every(o=>!o.clear)).length,6);
    assert.equal(bounces.flatMap(r=>r.options).length,98);
    assert.equal(bounces.flatMap(r=>r.options).filter(o=>!o.clear).length,22);
    assert.equal(a.tests,146);
    const first=a.rows[0];
    const change={id:0,bounce:first.bounce,original:first.original,choice:first.options[0].choice};
    const q={...job,op:"replay",path:r.path,roll_change:change};
    assert.match(run({...q,op:"search"}).error,/single replay/);
    assert.match(run({...q,verify:1}).error,/single replay/);
    assert.match(run({...q,roll_change:null}).error,/roll change/);
    assert.match(run({...q,roll_change:{...change,id:a.rows.length}}).error,/does not exist/);
    assert.match(run({...q,roll_change:{...change,choice:42}}).error,/does not exist/);
    assert.match(run({...q,roll_change:{...change,bounce:!first.bounce}}).error,/does not exist/);
    assert.match(run({...job,op:"rolls",path:[]}).error,/winning path/);
    const clean=plan({task:"replay",job,path:r.path,seed:job.seed});
    assert.deepEqual(clean.details,r.details);
  }
  console.log("CRIT and bounce changes · "+tested+" independently replayed on five encounters");
};
