"use strict";
// Independent gauge calculation and physical per-piece constraints. Keep a
// sparse mix of budgets to exercise full, empty and partially locked gear.
const assert=require("node:assert/strict");
module.exports=function checkPace(run,db){
  const {setupFor,partner}=require("./profiles.js");
  const panels=[
    ...["evanescia","waveflair","nova","silver-wolf"].flatMap(id=>setupFor(db,"pompom",id).job.units),
    ...db.party.units.map(u=>partner(db,u.char_id))
  ];
  let cases=0,pieces=0,below=0;
  for(const panel of panels)for(const feet of ["auto","spd","atk"])
  for(const lines of [3,4])for(const speed_tier of [-1,0,1,2])for(const max_subs of [0,1,17,40,54]){
    const unit={...panel,initial_substats:lines,speed_tier,relic_mains:{feet}};
    const turns=1+cases%4,bonus=cases%5===1?6:0,eagle=cases%3;
    cases++;
    const r=run({op:"breakpoints",unit,max_subs,deadline:150,turns,eagle,bonus});
    assert(!r.error,r.error);
    assert(r.options.length>=1&&r.options.length<=3);
    for(const {unit:v,build:b} of r.options){
      const p=b.pace;
      assert.equal(b.spd,v.spd);
      const entry=v.planar_id==="308" && v.spd+bonus>=120-1e-9;
      assert.equal(p.entry,entry);
      const av=Math.max(0,10000*turns-(entry?4000:0)-(v.cavern_id==="110"?2500*eagle:0))/(v.spd+bonus);
      assert.equal(av,p.time);
      assert.equal(p.meets,av<150-1e-8);
      if(!p.meets)below++;
      assert.equal(b.pieces.length,6);
      assert(b.speed_rolls<=Math.min(max_subs,(b.pieces[3].main_key==="SpeedDelta"?5:6)*(lines+2)));
      for(const item of b.pieces){
        pieces++;
        assert.equal(item.lines.length,4);
        assert.equal(new Set(item.lines.map(l=>l.key)).size,4);
        assert(!item.lines.some(l=>l.key===item.main_key));
        assert(item.lines.every(l=>l.count<=lines+2));
        assert.equal(item.lines.reduce((n,l)=>n+l.count,0),lines+5);
      }
    }
  }
  console.log("Breakpoints · "+cases+" cases · "+pieces+" legal pieces · "+below+" below cutoff");
};
