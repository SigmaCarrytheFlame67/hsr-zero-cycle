"use strict";

// A stopped replay is a separate exploration in this tab. Do not replace
// the saved search result, feed it to a new search, or change its trial count.
const stoppedReplays=new WeakMap();
function recoveryControls(r){
  if(!viewing||!r.mismatch||r.status==="clear"||r.recovery||!r.path)return "";
  const kept=r.events.filter(e=>e.input).length;
  const earlier=kept&&!r.change&&!r.damageTest;
  const hint=r.change||r.damageTest?"The changed roll stays in place.":"The original plan and its trial results will stay available.";
  const ended=["The rotation ended","AV limit reached","Encounter ended","An ally fell"].includes(r.mismatch.reason);
  if(ended&&!earlier)return "";
  return `<div class="recovery-actions">
    <h4>Find a new ending</h4>
    <p class="hint">${ended?"The attempt ended. Try changing an earlier input.":"Continue on this seed from the first unavailable command. Keep all earlier buttons and passes."} ${hint}</p>
    <div class="audit-actions">
      ${!ended?'<button type="button" class="secondary" data-recover="0">Continue here</button>':""}
      ${earlier?`<button type="button" class="secondary" data-recover="3">Replan up to ${Math.min(3,kept)} input${kept===1?"":"s"} earlier</button>`:""}
    </div>
    <p class="hint" id="recovery-status" aria-live="polite"></p>
  </div>`;
}
function recoverRun(rewind){
  if(!last||busy||dirty||!viewing?.mismatch||viewing.recovery)return;
  const prior=viewing,job={...last.job},seed=prior.seed;
  if(prior.change)job.forced=prior.change.forced;
  if(prior.roll_change)job.roll_change=prior.roll_change;
  if(rewind&&(prior.change||prior.roll_change))return;
  const n=prior.mismatch.decision-1;
  if(n<0||n>prior.path.length||n!==(prior.used??prior.executed??n)){
    showError("The stopped replay did not identify its last legal command.");return;
  }
  const prefix=prior.path.slice(0,n);
  const v=last.result.verification;
  // The training, next 10,000 and first-hit cohorts all remain untouched.
  const compare=v?.count?{path:prior.path,first:v.first+v.count+50000}:null;
  send({task:"recover",job,prefix,seed,rewind,compare},"Searching from the last legal input…",d=>{
    if(!d.found){
      $("recovery-status").textContent=`No ending found within this search. Tried ${d.tried} starting point${d.tried===1?"":"s"} and explored ${fmt(d.expanded)} actions.`;
      return;
    }
    const r=d.r,re=r.recovery;
    if(!re.back&&JSON.stringify(prior.events)!==JSON.stringify(r.events.slice(0,prior.events.length)))
      throw new Error("The new path changed the earlier combat log.");
    if(prior.change)re.condition=changeDescription(prior.change);
    if(prior.damageTest)re.condition=prior.damageTest.title;
    if(prior.policy)re.sourceRoute=prior.policy.letter;
    re.forced=job.forced;
    re.rejected=prior.mismatch;
    re.oldPath=prior.path;
    stoppedReplays.set(r,{prior,allEvents});
    viewing=r;allEvents=false;renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}
function backToStop(){
  const entry=stoppedReplays.get(viewing);
  if(!entry||busy||dirty)return;
  viewing=entry.prior;allEvents=entry.allEvents;renderResults();
  $("results").scrollIntoView({block:"start"});
}
function recoveryBanner(r){
  const a=r.recovery,v=a.sample;
  const start=a.firstInput>=0?r.events[a.firstInput]:null;
  const next=start?`#${a.kept+1} ${shortName(start.actor)} ${start.action}${start.target?" → "+start.target:""}`:"Automatic actions finish the fight";
  const heading=a.back?`Replanned ${a.back} input${a.back===1?"":"s"} earlier`:"Continued from the stopped replay";
  const desc=v?`On the same ${fmt(v.count)} fresh seeds (${v.first}–${v.first+v.count-1}), the old plan cleared ${fmt(a.old)} times and this one cleared ${fmt(v.clears)} times.`:"Tested only on this seed.";
  return `<div class="replay-banner roll-banner"><div>
    <b>${heading} · seed ${r.seed}</b>
    <p>Kept ${a.kept} player inputs · ${a.keep} decisions including passes</p>
    ${a.condition?`<p>${escapeText(a.condition)}</p>`:""}
    <p>Next · ${escapeText(next)}</p>
    <small>${desc} The new ending uses this seed’s future rolls.</small>
    <div class="audit-actions">
      <button type="button" class="quiet" data-go-ending>Jump to new ending</button>
      <button type="button" class="quiet" data-back-stop>Back to miss</button>
    </div></div>
    <button type="button" class="quiet" data-seed="${last.job.seed}">Back to plan</button>
  </div>`;
}
function jumpEnding(){
  if(!viewing?.recovery)return;
  if(viewing.recovery.firstInput<0){allEvents=true;renderSteps()}
  const divider=$("timeline").querySelector(".new-ending");
  if(divider){divider.focus();divider.scrollIntoView({block:"center"})}
}
