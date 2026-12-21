"use strict";

function damageControls(){
  if(viewing||last.job.team!=="evanescia"||last.result.status!=="clear"||!last.result.details)return "";
  return `<div class="analysis" id="roll-check">
    <h4>Which crits and bounces matter?</h4>
    <p class="hint">Keep the exact inputs on seed ${last.job.seed}. Flip each uncertain crit and try every other legal target for each bounce, one change per replay.</p>
    <div id="roll-output" aria-live="polite">${last.damageRolls?damageReport(last.damageRolls):'<button type="button" class="secondary" data-damage-test>Test damage rolls</button>'}</div>
  </div>`;
}
function testDamage(){
  if(!last||busy||dirty||viewing)return;
  send({task:"rolls",job:last.job,path:last.result.path},"Testing individual crits and bounces…",d=>{
    if(d.seed!==last.job.seed||d.rows.some((row,i)=>{
      const item=last.result.details[row.event]?.[row.bounce?"bounces":"hits"]?.[row.packet];
      return i!==row.id||!item||item.target!==row.victim||(!row.bounce&&Number(item.crit)!==row.original);
    }))throw new Error("The roll analysis did not match the original timeline.");
    last.damageRolls=d;
    $("roll-output").innerHTML=damageReport(d);
  });
}
function rollEventTitle(index,r=last.result){
  const e=r.events[index];
  return `${last.job.stage==="pompom"?"P":"W"}${e.wave} · ${shortName(e.actor)} ${e.action}`;
}
function rollText(row){
  if(row.bounce)return `Bounce ${row.packet+1} · ${row.name} #${row.original+1}`;
  return `Hit ${row.packet+1} · ${row.name} · ${row.original?"CRIT":"No CRIT"}`;
}
function rollChoice(row,o){
  return o.label+(row.bounce?" #"+(o.choice+1):"");
}
function damageReport(d){
  if(!d.tests)return '<p class="hint">This replay has no uncertain crits or alternate bounce targets.</p>';
  const stats=(bounce,title)=>{
    const rows=d.rows.filter(r=>r.bounce===bounce);
    const cases=rows.flatMap(r=>r.options);
    const lost=cases.filter(o=>!o.clear).length;
    if(!cases.length)return "";
    return `<div class="audit-count"><span>${fmt(rows.length)} ${title}</span><span><b>${fmt(lost)} / ${fmt(cases.length)}</b> changes stop the clear</span></div>`;
  };
  const byEvent=new Map();
  for(const row of d.rows){
    if(!byEvent.has(row.event))byEvent.set(row.event,[]);
    byEvent.get(row.event).push(row);
  }
  const groups=Array.from(byEvent,([index,rows])=>{
    const e=last.result.events[index];
    const options=rows.flatMap(r=>r.options);
    const fails=options.filter(x=>!x.clear).length;
    const label=escapeText(rollEventTitle(index));
    const summary=fails?`${fails} of ${options.length} stop`:`All ${options.length} clear`;
    const lines=rows.map(row=>`<div class="damage-roll" data-probe="${row.id}">
      <p><b>${escapeText(rollText(row))}</b> · ${pct(row.chance)} original chance</p>
      ${row.options.map((o,i)=>{
        const desc=escapeText(rollChoice(row,o)),title=o.clear?"Win":"Miss";
        return `<div class="damage-option">
          <span>→ ${desc}</span>
          <span class="${o.clear?"kept":""}">${o.clear?"Clear · "+fmt(o.av,3)+" AV":escapeText(mismatchText(o))}</span>
          <button type="button" class="seed" data-roll="${row.id}" data-choice="${i}"
            aria-label="${title} · event ${index+1} · ${escapeText(rollText(row))} to ${desc}">${title}</button></div>`;
      }).join("")}</div>`).join("");
    return {fails,index,content:`<details class="roll-detail" data-action="${index}"${last.damageEvent===index?" open":""}>
      <summary><span>${label}<small>Event ${index+1} · ${fmt(e.av,3)} AV</small></span><b>${summary}</b>${icon("chevron")}</summary>
      ${lines}</details>`};
  });
  const quiet=groups.filter(g=>!g.fails);
  const shown=groups.filter(g=>g.fails).map(g=>g.content).join("");
  return `<div class="audit-data">${stats(false,"uncertain crit rolls")}${stats(true,"bounces with a choice")}</div>
    <p class="hint">These are individual changes on one run. Later targets, kills and prompts may change. Use the fresh trials above to estimate your odds.</p>
    ${shown}${quiet.length?`<details class="quiet-rolls"${quiet.some(g=>g.index===last.damageEvent)?" open":""}><summary>${quiet.length} events where every alternative clears ${icon("chevron")}</summary>${quiet.map(g=>g.content).join("")}</details>`:""}`;
}

// Compare the two traces up to their first changed defeat. No assumption
// that later events, damage packets or random draws still line up.
function firstChangedDefeat(a,b,start){
  const name=h=>h?.killed?h.name+" #"+(h.target+1):null;
  for(let i=start;i<Math.min(a.events.length,b.events.length);i++){
    const x=a.events[i],y=b.events[i];
    if(x.actor!==y.actor||x.action!==y.action||x.wave!==y.wave)break;
    const from=a.details[i]?.hits||[],to=b.details[i]?.hits||[];
    const foes=new Set([...from,...to].map(name).filter(Boolean));
    for(const foe of foes){
      const before=from.findIndex(h=>name(h)===foe),after=to.findIndex(h=>name(h)===foe);
      if(before===after)continue;
      const when=k=>k<0?"survives":"defeated on hit "+(k+1);
      return {event:i,text:`${rollEventTitle(i,a)} · ${foe} · ${when(before)} → ${when(after)}`};
    }
  }
}
function showDamage(id,i){
  if(!last||busy||dirty||viewing)return;
  const row=last.damageRolls?.rows[id],o=row?.options[i];
  if(!o)return;
  const roll_change={id,bounce:row.bounce,original:row.original,choice:o.choice};
  const job={...last.job,roll_change},seed=last.job.seed;
  send({task:"replay",job,seed,path:last.result.path},"Replaying the changed damage roll…",r=>{
    const item=r.details[row.event]?.[row.bounce?"bounces":"hits"]?.[row.packet];
    if(!item||(row.bounce?item.target:Number(item.crit))!==o.choice||
       (r.status==="clear")!==o.clear||Math.abs(r.av-o.av)>1e-7||o.used!==r.used)
      throw new Error("The changed roll failed to reproduce.");
    last.damageEvent=row.event;
    const title=rollEventTitle(row.event)+" · "+rollText(row)+" → "+rollChoice(row,o);
    const delta=row.bounce?"":fmt(last.result.details[row.event].hits[row.packet].damage,2)+" → "+fmt(item.damage,2)+" damage";
    const defeat=firstChangedDefeat(last.result,r,row.event);
    viewing={...r,damageTest:{id,title,delta,defeat,event:row.event}};
    renderResults();
    $("results").scrollIntoView({block:"start"});
  });
}
function damageBanner(r){
  const t=r.damageTest;
  return `<div class="replay-banner roll-banner"><div><b>${escapeText(t.title)}</b>
      ${t.delta?`<p>${escapeText(t.delta)}</p>`:""}
      ${t.defeat?`<p>${escapeText(t.defeat.text)}</p>`:""}
      <small>Seed ${r.seed} · rates refer to the original plan.</small>
      <div><button type="button" class="quiet" data-jump="${t.event}">View changed roll</button>
      ${t.defeat&&t.defeat.event!==t.event?`<button type="button" class="quiet" data-jump="${t.defeat.event}">View changed defeat</button>`:""}</div>
    </div><button type="button" class="quiet" data-seed="${last.job.seed}">Back to plan</button></div>`;
}
