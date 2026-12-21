"use strict";

// An intervention is local to this replay. The setup, saved plan, original
// verification sample and visible target pins stay untouched.
function hitControls(){
  if(viewing||last.result.status!=="clear"||last.job.stage!=="pompom"||!last.result.targets?.length)return "";
  return `<div class="analysis" id="hit-check">
    <h4>Which enemy hits matter?</h4>
    <p class="hint">Change the target of one attack at a time on seed ${last.job.seed}. Keep the same actions, passes and build.</p>
    <div id="hit-test-output" aria-live="polite">${last.hitTests?hitReport(last.hitTests):'<button class="secondary" type="button" data-hit-test>Test every hit</button>'}</div>
  </div>`;
}
function hitReport(d){
  const required=d.rows.filter(r=>r.options.every(x=>x.original||!x.clear)).length;
  const line=d.rows.map((r,i)=>{
    const winners=r.options.filter(x=>x.clear);
    const all=winners.length===r.options.length;
    const summary=all?"Any target":winners.length===1?"Only "+openingName(r.slot):winners.length+" of "+r.options.length+" targets";
    return `<details class="roll-detail" data-row="${i}"${i===(last.hitRow??0)?" open":""}>
      <summary><span>${i+1}. ${escapeText(r.actor)} · ${fmt(r.av,3)} AV<small>${escapeText(r.action)} → ${escapeText(openingName(r.slot))}</small></span>
        <b>${escapeText(summary)}<small>${pct(r.weight)} of target odds</small></b>${icon("chevron")}</summary>
      ${r.options.map(o=>{
        const status=o.clear?`Clear · ${fmt(o.av,3)} AV`:mismatchText(o);
        const name=escapeText(openingName(o.slot));
        const button=(label,adjusted=false)=>`<button class="seed" data-hit="${i}" data-slot="${o.slot}" aria-label="${label} · hit ${i+1} · ${name}"${adjusted?" data-passes":""} type="button">${label}</button>`;
        return `<div class="hit-case">
          <span>${name}<small>${pct(o.chance)}${o.original?" · Original":""}</small></span>
          <span class="${o.clear?"kept":""}">${escapeText(status)}${o.adjusted?"<small>Clears with different passes</small>":""}</span>
          <div>${o.original?"":button(o.clear?"Win":"Miss")}${o.adjusted?button("Adjusted",true):""}</div>
        </div>`;
      }).join("")}</details>`;
  }).join("");
  return `<p class="target-summary">${required===0?"Every hit has at least one alternative.":d.rows.length===1?"Only the original target clears.":required+" of "+d.rows.length+" hits require the original target."} <span>Exact inputs · seed ${d.seed}</span></p>
    ${line}<p class="hint">Each percentage adds up the aggro chances of targets that keep this exact clear. A change can affect later rolls. Don’t multiply these numbers to estimate a run’s success rate.</p>`;
}
function testHits(){
  if(!last||busy||dirty||viewing)return;
  const {job,result:{path}}=last;
  send({task:"hitTests",job,path},"Testing one target at a time…",d=>{
    last.hitTests=d;
    $("hit-test-output").innerHTML=hitReport(d);
  });
}
function changeDescription(t){
  return "Hit "+(t.index+1)+" · "+openingName(t.original)+" → "+openingName(t.slot);
}
function showTarget(index,slot,adjusted){
  if(!last||busy||dirty||viewing)return;
  const row=last.hitTests?.rows[index],choice=row?.options[slot];
  if(!choice?.forced||adjusted&&!choice.adjusted)return;
  const job={...last.job,forced:choice.forced},seed=last.hitTests.seed;
  const path=adjusted?choice.adjusted:last.result.path;
  send({task:"replay",job,path,seed},"Replaying the changed target…",r=>{
    const sample=r.events.filter(e=>e.targeting)[index]?.targeting;
    if(!sample?.pinned||sample.slot!==slot||(r.status==="clear")!==(adjusted||choice.clear))
      throw new Error("The changed hit failed to reproduce.");
    last.hitRow=index;
    viewing={...r,adjusted,change:{index,original:row.slot,slot,forced:job.forced,path}};
    renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}
