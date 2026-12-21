"use strict";

// The exact path stays the headline. Adaptive results differ only in the
// number of passable windows encountered between player commands.
function auditControls(){
  const v=last.result.verification;
  if(!v?.count)return "";
  const d=last.audit;
  const more=v.first+v.count+9999<=2147483647;
  return `<div class="analysis">
    <h4>Where does the rotation fail?</h4>
    <div class="audit-actions">
      <button type="button" class="secondary" data-audit="sample">Analyze ${fmt(v.count)} trials</button>
      ${more?'<button type="button" class="secondary" data-audit="more">Test next 10,000</button>':""}
    </div>
    <div id="audit-result" aria-live="polite">${d?auditReport(d):""}</div>
  </div>`;
}

function auditReport(d) {
  const exact=d.exact.length, recovered=d.extra.length;
  const actions=last.result.events.filter(e=>e.input);
  const value=n=>`<b>${fmt(n)} / ${fmt(d.count)}</b> · ${pct(n/d.count)}`;
  const when=i=>{
    const e=actions[i-1];
    return e?`#${i} ${shortName(e.actor)} ${e.action}`:"End of plan";
  };
  const rows=d.failures.map(f=>{
    const desc=(f.pass?"Pass before ":"")+when(f.next);
    return `<div class="failure">
      <span><b>${escapeText(f.reason)}</b><small>${escapeText(desc)}</small></span>
      <span>${fmt(f.count)} <small>${pct(f.count/d.count)}</small></span>
      <button class="seed" type="button" data-seed="${f.seed}" title="Replay exact seed ${f.seed}">Seed ${f.seed}</button>
      ${f.example?`<small class="why">Seed ${f.seed} · ${escapeText(f.example)}</small>`:""}
    </div>`;
  });
  return `<div class="audit-data">
    <p>Seeds <b>${d.first}–${d.first+d.count-1}</b> · ${last.job.forced?.length?"Pinned opening":"Natural targeting"} · ${d.first===last.result.verification.first?"Original sample":"Separate sample"}</p>
    <div class="audit-count"><span>Exact prompts</span><span>${value(exact)}</span></div>
    <div class="audit-count"><span>Allow prompt changes</span><span>${value(exact+recovered)}</span></div>
    <p class="hint">${recovered?`${fmt(recovered)} extra clear${recovered===1?"":"s"}.`:"No extra clears."} The second test keeps every button and target in order until victory. It can pass an extra prompt or skip a pass when the game already needs the next action.</p>
    ${exact&&d.first!==last.result.verification.first?`<div class="sample-seeds">Exact replays ${d.exact.slice(0,8).map(seed=>`<button type="button" class="seed" data-seed="${seed}">${seed}</button>`).join("")}</div>`:""}
    ${recovered?`<div class="sample-seeds">Adjusted replays ${d.examples.map(a=>`<button type="button" class="seed" data-adjusted="${a.seed}">${a.seed}</button>`).join("")}</div>`:""}
    ${rows.length?`<h4>First mismatch in exact replays</h4>
      ${rows.slice(0,4).join("")}
      ${rows.length>4?`<details class="more-misses"><summary>${rows.length-4} more groups ${icon("chevron")}</summary>${rows.slice(4).join("")}</details>`:""}
      <p class="hint">Each trial is counted once at its first mismatch. The example seed shows one possible cause. Percentages use all ${fmt(d.count)} trials.</p>`:""}
  </div>`;
}
function runAudit(extend){
  if(!last || busy || dirty)return;
  const {job,result:{path,verification:v}}=last;
  const first=extend?v.first+v.count:v.first, count=extend?10000:v.count;
  send({task:"diagnose",job,path,first,count},`Checking prompts on ${fmt(count)} trials…`,d=>{
    if(!extend&&JSON.stringify(v.wins)!==JSON.stringify(d.exact))throw new Error("Replay seeds differ from the verified result.");
    last.audit=d;
    $("audit-result").innerHTML=auditReport(d);
  });
}
