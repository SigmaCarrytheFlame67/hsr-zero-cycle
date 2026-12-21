"use strict";

// Keep the parent in this tab only. A report or link must never recursively
// include the previous searches or turn them into hidden planning inputs.
const compareParents=new WeakMap();
function investmentPanel(){
  if(viewing)return "";
  const j=last.config.job,g=last.config.gear;
  const eid=j.units.some(u=>u.eidolon>0);
  const gear=g?.active.some(Boolean)&&(g.mode==="fixed"||g.max_subs>0);
  const parent=compareParents.has(last)?'<div class="replay-banner">Testing an alternative build. <button type="button" data-back-build>Back to comparison</button></div>':"";
  if(!eid&&!g)return parent;
  const slot=last.comparisons?.slot??3;
  const sets=g?`<div class="set-choice">
    <h4>Compare relic sets</h4>
    <div class="inline">
      <select id="set-slot" aria-label="Character for set comparison">${list(Object.fromEntries(j.units.map((u,i)=>[i,shortName(nameOf(u))])),slot)}</select>
      <button type="button" class="secondary" data-compare="sets">Test sets</button>
    </div><p class="hint">Try the equipped pair and a shortlist for this character. Build six pieces at the SPD target with up to ${g.max_subs} useful rolls. ${g.mode==="fixed"?"Teammates keep their fixed panels.":"Other slots marked for tuning also use Build relics. Main stat locks stay on."}</p>
  </div>`:"";
  const pinned=j.forced?.length?" The opening hit stays pinned.":"";
  const tail=gear?(g.mode==="fixed"?"Fixed panels switch to Tune SPD for the roll test.":"The roll test keeps your tuning mode.")+
    " "+g.active.filter(Boolean).length+" characters get generated pieces.":"";
  return parent+`<details id="compare" class="panel inspect">
    <summary>${icon("target")}<b>Compare investment</b><span>${[eid?"Eidolons":"",g?"Relics":""].filter(Boolean).join(" · ")}</span>${icon("chevron")}</summary>
    <div class="inner">
      <p>Search again from battle entry with the same Light Cones and seed ranges.${pinned}</p>
      <div class="audit-actions">
        ${eid?'<button type="button" class="secondary" data-compare="eidolons">Try fewer eidolons</button>':""}
        ${gear?'<button type="button" class="secondary" data-compare="rolls">Test roll budgets</button>':""}
      </div>
      ${tail?`<p class="hint">${escapeText(tail)}</p>`:""}
      ${sets}
      <div id="alternatives" aria-live="polite">${comparisonRows()}</div>
    </div>
  </details>`;
}
function comparisonRows(){
  const c=last.comparisons;
  if(!c)return "";
  const axis=c.axis,rows=c[axis]||[],rolls=axis==="rolls",sets=axis.startsWith("sets");
  if(!rows.length)return '<p class="hint">No completed tests yet.</p>';
  const winners=rows.filter(r=>r.verification);
  const order=r=>sets?Number(!r.option.current):rolls?r.option.max_subs:r.option.total;
  const best=winners.length?Math.min(...winners.map(order)):null;
  const bar=sets?escapeText(shortName(nameOf(last.config.job.units[c.slot])))+" · Set comparison":best===null?"No clear found so far":rolls?"Lowest successful cap · "+best+" rolls":"Lowest successful total · "+best+" eidolon"+(best===1?"":"s");
  const checks=rows.reduce((n,r)=>n+r.checked,0);
  const current=sets?"The current pair is rebuilt under the same roll limit. Each row uses the closest legal SPD.":rolls?"Useful rolls per selected character":last.config.job.units.map(u=>shortName(nameOf(u))).join(" / ");
  const line=(row,i)=>{
    const opt=row.option,v=row.verification;
    const name=sets?escapeText((db.caverns[opt.cavern_id]||"Mixed")+" + "+(db.planars[opt.planar_id]||"Mixed")):rolls?opt.max_subs+" rolls":opt.eidolons.map(n=>"E"+n).join(" · ");
    const value=v?(last.job.stage==="pompom"?fmt(row.av,3)+" AV":"0 cycles"):row.status==="unsupported"?"Unmodeled":"No clear found";
    const split=last.job.stage==="pompom"?"Phase "+row.phase:"Wave "+(row.waves?.length||1);
    const sample=v?fmt(v.clears)+"/"+fmt(v.count)+" replays":split+(row.hp>0?" · "+fmt(row.hp,0)+" left":"");
    const sub=sets?[(opt.current?"Current sets":""),fmt(row.spd[opt.slot],3)+" SPD",row.rolls[opt.slot]+" rolls",v?"Seed "+row.seed:""].filter(Boolean).join(" · "):v?"Seed "+row.seed:fmt(row.checked)+" searches";
    return `<div class="compare-row${v?" success":""}">
        <span><b>${name}</b><small>${sub}</small></span>
        <span><b>${value}</b><small>${sample}</small></span>
        <button type="button" class="secondary" data-build="${i}" aria-label="Open ${name}">Open</button>
      </div>`;
  };
  const sorted=rows.map((row,i)=>[row,i]).sort(([a],[b])=>Number(!!b.verification)-Number(!!a.verification)||order(a)-order(b));
  const indexed=sorted.map(([r,i])=>line(r,i));
  const brief=indexed.slice(0,12).join("");
  const more=indexed.length>12?`<details class="more-misses"><summary>Show ${fmt(indexed.length-12)} other tests ${icon("chevron")}</summary>${indexed.slice(12).join("")}</details>`:"";
  const n=c[axis+"Count"];
  const next=rows.length<n?`<button type="button" class="secondary" data-compare="${axis}" data-more="1">Test next ${Math.min(12,n-rows.length)}</button>`:"";
  return `<div class="comparison">
    <h4>${bar}</h4>
    <p>${fmt(rows.length)} / ${fmt(n)} settings · ${fmt(checks)} searches · ${fmt(winners.length)} successful</p>
    <p class="hint">${escapeText(current)}</p>
    <div class="compare-list">${brief}${more}</div>
    ${next}
    <p class="hint">${sets?"Only listed pairs are compared.":rolls?"Five-roll steps first, then the remaining caps.":"Totals count eidolons across the team. All cones stay fixed."} A miss only describes this search. Open a row to rerun its setup and inspect the rotation.</p>
  </div>`;
}
function compareInvestment(axis,more){
  if(!last||dirty||busy||viewing)return;
  const c=last.comparisons||={};
  if(axis==="sets"){
    c.slot=Number($("set-slot").value);
    axis="sets"+c.slot;
  }
  const sets=axis.startsWith("sets");
  const previous=c.axis;
  c.axis=axis;
  const rows=c[axis]||=[];
  const show=()=>{$("alternatives").innerHTML=comparisonRows()};
  show();
  if((!more&&previous!==axis&&rows.length)||rows.length===c[axis+"Count"])return;
  const start=rows.length;
  const limit=axis==="rolls"&&!start?Math.max(1,Math.ceil(last.config.gear.max_subs/5)+Number(last.config.gear.mode==="fixed")):12;
  send({task:"compare",config:clone(last.config),axis:sets?"sets":axis,slot:sets?c.slot:undefined,start,limit},sets?"Testing relic sets…":"Testing investment levels…",page=>{
    c[axis+"Count"]=page.count;
    rows.splice(start,rows.length-start,...page.rows);
    show();
  },d=>{
    c[axis+"Count"]=d.count;
    if(d.row){
      rows[d.completed-1]=d.row;
      show();
    }
  });
}
function openComparison(index){
  if(!last||dirty||busy||viewing)return;
  const c=last.comparisons,row=c?.[c.axis]?.[index];
  if(!row)return;
  const parent=last;
  const copy=clone(row.config);
  send({task:"plan",...copy},"Rebuilding this alternative from scratch…",data=>{
    if(data.result.status!==row.status||data.job.seed!==row.seed||Math.abs(data.result.av-row.av)>1e-8||
       row.verification&&data.result.verification.clears!==row.verification.clears)throw new Error("This test could not be reproduced.");
    const item={...data,config:copy};
    compareParents.set(item,parent);
    runs.set(item.job.stage,item);
    restore(item);
    $("results").scrollIntoView({block:"start"});
  });
}
function backToComparison(){
  const parent=compareParents.get(last);
  if(!parent||busy||dirty)return;
  runs.set(parent.job.stage,parent);
  restore(parent);
  $("compare").open=true;
  $("compare").scrollIntoView({block:"start"});
}
