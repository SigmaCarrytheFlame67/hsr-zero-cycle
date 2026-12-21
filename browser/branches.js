"use strict";

// The panel always reuses the actual winning build and stage buff.
// Alternate plans leave the main result and its original rates intact.
function openingName(slot){
  if(slot===null)return "No hit before input";
  if(slot===4)return "Summeretto’s flock";
  return shortName(nameOf(last.job.units[slot]));
}
function openingPanel(){
  const {job,result,branches:d}=last;
  if(job.stage!=="pompom"||result.status!=="clear"||job.forced?.length||!result.verification?.count||viewing&&!viewing.policy)return "";
  const headline=d?fmt(d.wins.length)+" / "+fmt(d.trials)+" adapted":"Compare rotations";
  const buttons=[32,128].map(n=>`<button class="secondary" type="button" data-branches="${n}"${viewing||d?.attempts===n?" disabled":""}>Try ${n} searches</button>`).join("");
  return `<details class="panel inspect" id="opening-panel">
    <summary>${icon("target")}<b>Plan by first hit</b><span>${headline}</span>${icon("chevron")}</summary>
    <div class="inner">
      <p>Keep this team, gear and buff. Find rotations that clear ${job.max_av===0?"at 0 AV":"within "+fmt(job.max_av,3)+" AV"}. Choose one after seeing who takes Soulmend Shears.</p>
      <div class="audit-actions">${buttons}</div>
      <div id="opening-output" aria-live="polite">${d?openingReport(d):'<p class="hint">The solver ranks plans on 512 seeds, then tests them on at least 2,000 different seeds. Only the first target can change the plan.</p>'}</div>
    </div></details>`;
}
function openingReport(d){
  const score=(label,n)=>`<div class="audit-count"><span>${label}</span><span><b>${fmt(n)} / ${fmt(d.trials)}</b> · ${pct(n/d.trials)}</span></div>`;
  const routeName=plan=>String.fromCharCode(65+d.routes.findIndex(r=>r.id===plan));
  const rowMarkup=d.rows.map((row,i)=>{
    const example=row.count?`<button class="seed" type="button" data-branch="${i}" data-trial="${row.example}">${row.wins.length?"View win":"View miss"}</button>`:"";
    const current=viewing?.policy?.row===i;
    return `<div class="policy-row${current?" active":""}">
      <div><b>${escapeText(openingName(row.slot))}</b><small>Route ${routeName(row.plan)}${row.plan===d.fixed?" · fixed":""}</small></div>
      <div>${fmt(row.wins.length)} / ${fmt(row.count)}<small>${row.count?pct(row.wins.length/row.count):"No observations"}</small></div>
      ${example}
    </div>`;
  }).join("");
  const examples=[["gain","Gained"],["loss","Lost"]].map(([key,label])=>{
    const x=d.examples[key];
    if(!x)return "";
    const row=d.rows.findIndex(r=>r.slot===x.slot);
    return `<button type="button" class="seed" data-branch="${row}" data-trial="${x.seed}">${label} · seed ${x.seed}</button>`;
  }).join("");
  const singleSeed=d.rows.findIndex(r=>r.count>0);
  const uniform=new Set(d.rows.filter(r=>r.count).map(r=>r.plan)).size===1;
  const fixedName=routeName(d.fixed);
  const fixed=singleSeed>=0?`<button type="button" class="seed" data-branch="${singleSeed}" data-trial="${d.rows[singleSeed].example}" data-single>Try fixed ${fixedName}</button>`:"";
  return `<div class="audit-data">
    <h4>Same ${fmt(d.trials)} fresh seeds · natural targeting</h4>
    ${score("Original rotation",d.original)}
    ${score("Best fixed in training · "+fixedName,d.single)}
    ${score("Choose after the first hit",d.wins.length)}
    <p>${uniform?"The same route was selected for every observed target.":`Compared with ${fixedName}, changing routes gained ${fmt(d.gained)} wins and lost ${fmt(d.lost)}.`}</p>
    <div class="audit-actions">${examples}${fixed}</div>
    <h4>Who took the hit?</h4>
    ${rowMarkup}
    <small class="hint">Each row counts only hits on that target. A replay uses a real trial with no target forced. All later commands and passes stay fixed.</small>
    <details class="more-misses"><summary>How the plans were chosen ${icon("chevron")}</summary>
      <p>${d.found} of ${d.attempts} new searches cleared on seeds ${d.first}–${d.first+d.attempts-1}. Including the original, ${d.distinct} distinct rotation${d.distinct===1?"":"s"} entered selection. The fixed plan and each target’s plan were chosen on seeds ${d.rankFirst}–${d.testFirst-1}. Results above use seeds ${d.testFirst}–${d.testFirst+d.trials-1}.</p>
      <p>Route A is the original. A tie keeps the best fixed plan. If the first input comes before any hit, the fixed plan is used. The selector sees no future targets, bounces or critical hits.</p>
    </details>
  </div>`;
}
function tryOpenings(attempts){
  if(busy||dirty||!last||viewing||![32,128].includes(attempts))return;
  const v=last.result.verification;
  // Reserve the next 10,000 seeds for the separate prompt analysis.
  const first=v.first+v.count+10000+(attempts===128?16384:0);
  send({task:"branches",first,attempts,trials:Math.max(2000,v.count),job:last.job,path:last.result.path},
    "Searching for rotations by first hit…",data=>{
      last.branches=data;
      $("opening-output").innerHTML=openingReport(data);
      $("opening-panel").scrollIntoView({block:"start"});
    });
}
function showOpening(row,seed,single=false){
  if(busy||dirty||!last?.branches)return;
  const d=last.branches,group=d.rows[row];
  if(!group||seed<d.testFirst||seed>=d.testFirst+d.trials)return;
  const choice=single?d.fixed:group.plan;
  const route=d.routes.find(p=>p.id===choice);
  if(!route)return;
  send({task:"replay",job:last.job,path:route.path,seed},"Replaying the observed first hit…",result=>{
    const slot=result.targets?.[0];
    if(group.slot!==null&&group.slot!==(slot===11?4:slot))throw new Error("First hit changed on replay.");
    if(!single&&(result.status==="clear")!==group.wins.includes(seed))throw new Error("First-hit result changed on replay.");
    const letter=String.fromCharCode(65+d.routes.indexOf(route));
    const policy={row,slot:group.slot,single,letter,clears:single?group.fixed:group.wins.length,count:group.count};
    viewing={...result,policy};
    allEvents=false;
    renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}
function openingBanner(r){
  const p=r.policy;
  const alternate=last.branches.rows[p.row].plan!==last.branches.fixed;
  const toggle=alternate?`<button class="quiet" type="button" data-branch="${p.row}" data-trial="${r.seed}"${p.single?"":" data-single"}>Try ${p.single?"adapted":"fixed"} on same seed</button>`:"";
  return `<div class="replay-banner">Route ${p.letter} · ${escapeText(openingName(p.slot))} · seed ${r.seed}
    ${toggle}<button class="quiet" data-seed="${last.job.seed}">Back to plan</button></div>`;
}
