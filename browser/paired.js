"use strict";

// One reference per encounter, in this tab only. Do not nest runs in the
// JSON report or propagate a selected path back into the planner.
const savedRuns=new Map(), pairedSources=new WeakMap(), pairVisits=new WeakMap();
function sampleSource(run){
  const {job,result:{path,verification:v}}=run;
  return {job,path,next:v.first+v.count};
}
function referenceFor(run){
  const parent=compareParents.get(run);
  return savedRuns.get(run.job.stage)||(parent?.result.status==="clear"?parent:null);
}
function planCard(run,title,wins,count){
  const {job,stats,config}=run;
  const names=job.units.map(u=>shortName(nameOf(u)));
  const goal={first:"First clear",fast:"Lowest AV",repeat:"Repeatability"}[stats.goal];
  const team=names.map((n,i)=>n+" E"+job.units[i].eidolon).join(" · ");
  const conditions=[goal,gearModes[config.gear?.mode]];
  if(job.stage==="pompom"){
    conditions.push(job.max_av+" AV limit",db.buffs.find(o=>o.id===job.buff)?.name.split(" (")[0],
      job.forced?.length?"Hit "+names[job.forced[0]]:"Natural hits");
  }
  return `<div class="pair-plan"><b>${title} · Seed ${job.seed}</b>
    ${count?`<strong>${fmt(wins)} / ${fmt(count)} · ${pct(wins/count)}</strong>`:""}
    <span>${escapeText(team)}</span>
    <small>${escapeText(conditions.filter(Boolean).join(" · "))}</small></div>`;
}
function pairDifferences(a,b){
  const commands=run=>{
    const list=[];
    let holds=0;
    for(const e of run.result.events){
      if(promptHold(e))holds++;
      if(!e.input)continue;
      const cue=[holds?"hold "+holds:"",timing(e)].filter(Boolean).join(", ");
      list.push(shortName(e.actor)+" "+e.action+(e.target?" → "+shortName(e.target):"")+(cue?" ("+cue+")":""));
      holds=0;
    }
    return list;
  };
  const x=commands(a),y=commands(b),lines=[];
  for(let i=0;i<Math.max(x.length,y.length);i++){
    if(x[i]===y[i])continue;
    lines.push({n:i+1,left:x[i]||"End of plan",right:y[i]||"End of plan"});
  }
  const line=row=>`<div class="pair-change"><span><b>A #${row.n}</b> ${escapeText(row.left)}</span>
    <span><b>B #${row.n}</b> ${escapeText(row.right)}</span></div>`;
  const fields=["eidolon","cone_id","superimposition","cavern_id","planar_id","spd","hp","atk","defense","cr","cd","dmg_bonus","err","ehr","res","be","healing"];
  const names={cone_id:"Light Cone",cavern_id:"Cavern",planar_id:"Planar"};
  const prop=(key,value)=>{
    if(value==null)return "Preset";
    if(key==="cone_id")return db.cones[value]||value;
    if(key==="cavern_id")return db.caverns[value]||"Mixed";
    if(key==="planar_id")return db.planars[value]||"Mixed";
    return fmt(value,4);
  };
  const panels=a.job.units.flatMap((left,i)=>{
    const right=b.job.units[i],name=shortName(nameOf(left));
    if(left.char_id!==right.char_id)return [`<div class="pair-change"><b>Slot ${i+1}</b> ${escapeText(name)} → ${escapeText(shortName(nameOf(right)))}</div>`];
    const changes=fields.flatMap(k=>{
      const from=prop(k,left[k]),to=prop(k,right[k]);
      if(from===to)return [];
      return [`<span>${escapeText(names[k]||labels[k]||k)} · ${escapeText(from)} → ${escapeText(to)}</span>`];
    });
    return changes.length?[`<div class="pair-change"><b>${escapeText(name)}</b>${changes.join("")}</div>`]:[];
  });
  return `<div class="pair-changes">
    ${panels.length?`<details><summary>Panel changes · A → B ${icon("chevron")}</summary>${panels.join("")}</details>`:'<small>Same displayed equipment and stats.</small>'}
    ${lines.length?`<b>First different input</b>${line(lines[0])}`:"<b>Same displayed buttons, targets and cues.</b>"}
    ${lines.length>1?`<details><summary>${lines.length-1} more differences by input number ${icon("chevron")}</summary>${lines.slice(1).map(line).join("")}</details>`:""}
  </div>`;
}
function pairedControls(){
  if(viewing||last.result.status!=="clear"||pairVisits.has(last))return "";
  const saved=referenceFor(last);
  const current=saved?.job===last.job;
  const d=saved&&pairedSources.get(last)===saved?last.headToHead:null;
  const label=savedRuns.has(last.job.stage)?"Saved":"Original";
  const actions=`<div class="audit-actions">
    ${!current?`<button type="button" class="secondary" data-save-plan>${saved?"Use current as A":"Save as plan A"}</button>`:""}
    ${savedRuns.has(last.job.stage)?'<button type="button" class="quiet" data-clear-plan>Clear saved plan</button>':""}
  </div>`;
  const start=current?"Saved as A for this encounter. Change the build, team or search goal, run again and return here.":"Save this rotation, then run a different setup on this encounter. The saved plan stays in this tab until reload.";
  let content;
  if(!saved||current){
    content=`<p class="hint">${start}</p>${actions}`;
  }else{
    const different=last.job.stage==="pompom"&&(saved.job.max_av!==last.job.max_av||
      saved.job.buff!==last.job.buff||JSON.stringify(saved.job.forced)!==JSON.stringify(last.job.forced));
    const cards=planCard(saved,"A · "+label,d?.a.length,d?.count)+planCard(last,"B · Current",d?.b.length,d?.count);
    content=`<div class="pair-plans">${cards}</div>${pairDifferences(saved,last)}
      ${different?'<p class="notice">Stage settings differ. Each plan uses its own AV limit, buff and hit settings.</p>':""}
      <p class="hint">Both rotations replay the same seeds with their original buttons and passes. Their targets and later rolls can differ.</p>
      ${d?pairedReport(d):""}
      <div class="audit-actions">
        ${!d?'<button type="button" class="secondary" data-paired="500">Compare 500 seeds</button>':""}
        ${d?.count!==10000?`<button type="button" class="secondary" data-paired="10000">${d?"Expand to 10,000":"Compare 10,000"}</button>`:""}
      </div>${actions}`;
  }
  return `<div id="paired" class="analysis"><h4>Compare two plans</h4>${content}</div>`;
}
function pairedReport(d){
  const diff=d.b.length-d.a.length;
  const headline=diff?`${diff>0?"B":"A"} cleared ${fmt(Math.abs(diff))} more ${Math.abs(diff)===1?"time":"times"}`:"Both plans cleared equally often";
  const names={a:"Only A",b:"Only B",both:"Both",neither:"Neither"};
  const rows=d.rows.map(row=>{
    const fail=["a","b"].filter(k=>row[k]&&!row[k].won).map(k=>{
      const r=row[k];
      return `<small>${k.toUpperCase()} stopped · ${escapeText(r.example||r.reason)}</small>`;
    }).join("");
    return `<div class="pair-row"><span><b>${names[row.key]}</b> · ${fmt(row.count)}</span>
      ${row.count?`<div class="pair-seed">Seed ${row.seed}
      ${["a","b"].map(k=>`<button type="button" class="seed" aria-label="Replay ${k.toUpperCase()} on seed ${row.seed}" data-side-replay="${k}" data-sample="${row.seed}">View ${k.toUpperCase()}</button>`).join("")}</div>${fail}`:""}</div>`;
  }).join("");
  return `<div class="pair-report"><b>${headline}</b>
    <p class="hint">Seeds ${d.first}–${d.first+d.count-1} · Choose a sample to see the same seed on either side.</p>${rows}</div>`;
}
function redrawPaired(){
  $("paired").outerHTML=pairedControls();
  $("paired").scrollIntoView({block:"nearest"});
}
function savePlan(clear){
  if(!last||busy||dirty||viewing)return;
  const stage=last.job.stage;
  if(clear)savedRuns.delete(stage);
  else savedRuns.set(stage,last);
  pairedSources.delete(last);
  delete last.headToHead;
  redrawPaired();
}
function comparePlans(count){
  if(!last||busy||dirty||viewing)return;
  const a=referenceFor(last);
  if(!a||a.job===last.job)return;
  send({task:"paired",a:sampleSource(a),b:sampleSource(last),count},"Replaying both plans…",d=>{
    const prev=pairedSources.get(last)===a?last.headToHead:null;
    if(prev&&["a","b"].some(k=>JSON.stringify(prev[k])!==JSON.stringify(d[k].filter(n=>n<prev.first+prev.count))))
      throw new Error("The extended comparison changed an earlier replay.");
    last.headToHead={...d,reference:{config:a.config,job:a.job,path:a.result.path}};
    pairedSources.set(last,a);
    redrawPaired();
  });
}
function pairedReplay(side,seed){
  if(!last||busy||dirty||viewing||!last.headToHead?.rows.some(r=>r.seed===seed))return;
  const parent=last;
  const run=side==="a"?pairedSources.get(last):last;
  if(!run)return;
  const {job,config,stats,result,builds}=run;
  send({task:"replay",job,path:result.path,seed},"Opening comparison replay…",r=>{
    if((r.status==="clear")!==parent.headToHead[side].includes(seed))throw new Error("The sample outcome changed.");
    const entry={job,config,stats,result,builds};
    pairVisits.set(entry,{parent,side,seed});
    restore(entry);
    viewing=r;
    renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}
function pairBanner(){
  const visit=pairVisits.get(last);
  if(!visit)return "";
  return `<div class="replay-banner">Plan ${visit.side.toUpperCase()} · Comparison sample
    <button type="button" data-pair-back>Back to both plans</button></div>`;
}
function pairedBack(){
  const visit=pairVisits.get(last);
  if(!visit||busy||dirty)return;
  restore(visit.parent);
  $("rng").open=true;
  $("paired").scrollIntoView({block:"start"});
}
