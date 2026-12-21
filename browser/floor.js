"use strict";

// Store the latest run per side in this tab. A partial result on a new
// team replaces the older result, so it cannot accidentally claim a pair.
const runs=new Map();
const otherSetups=new Map();
function restore(run){
  last=run;
  config=clone(run.config);
  viewing=null;
  allEvents=false;
  dirty=false;
  $("results").classList.remove("dirty");
  $("activity").hidden=true;
  $("error").hidden=true;
  renderForm();
  renderResults();
}
function openSide(stage, partner=false){
  if(busy)stop(false);
  const previous=runs.get(stage);
  if(previous&&(!partner||!overlap(previous.job,last.job).length)){
    restore(previous);return;
  }
  if(partner){
    const option=otherSetups.get(stage);
    if(option&&!overlap(option.job,last.job).length){
      config=clone(option);changed();renderForm();
      if(largeSetup(config)){
        $("activity").textContent="Review the other side’s setup and run the search when ready.";
        return;
      }
      search(false);return;
    }
    const team=otherPreset(last.job);
    if(team){
      const next=setupFor(db,stage,team);
      floorSettings(next.job,last.job);
      config=next;changed();renderForm();search(false);return;
    }
  }
  setPreset(stage);
}
function otherPreset(job){
  return partnerPreset(db,job);
}
function floorState(run){
  const stage=stages[run.job.stage].other;
  if(!stage)return null;
  const other=runs.get(stage);
  const common=other?overlap(run.job,other.job):[];
  const paired=other&&!common.length;
  const complete=paired&&[run,other].every(r=>r.result.status==="clear"&&
    r.result.waves?.length===2&&r.result.waves.every(av=>av<150));
  return {other,stage,common,paired,complete};
}
// Mark only the two results from the same sample search. A later edit or
// new run on either side must remove the shared-build claim.
const samplePartners=new WeakMap();
function searchFourStar(stage,initial=false){
  if(busy||(!initial&&(!last||dirty||viewing))||!stages[stage]?.other)return;
  const setups=fourStarFloor(db,stage);
  send({task:"floor",setups},"Searching both Floor 12 sides…",records=>{
    const [a,b]=records;
    samplePartners.set(a,b);
    samplePartners.set(b,a);
    for(const r of records)runs.set(r.job.stage,r);
    restore(records.find(r=>r.job.stage===stage));
    if(!initial)$("results").scrollIntoView({block:"start"});
  });
}
function floorSummary(){
  if(viewing||last.job.stage==="pompom")return "";
  const {stage,other,common,paired,complete}=floorState(last);
  const sample=paired&&samplePartners.get(last)===other;
  const alternate=stages[last.job.stage].rotation===1036?"swarm-nightmare":"hoolay";
  const option=otherSetups.get(stage);
  const nextTeam=option&&!overlap(option.job,last.job).length?option.job.team:otherPreset(last.job);
  const preset=paired?other.job.team:nextTeam;
  const encounter=stages[stage];
  const crew=teamOptions(stage)[preset];
  const label=complete?"Floor 12 · 0 cycles":paired?"Floor 12 · partial":"Other side";
  const summary=common.length?`These teams both use ${common.map(u=>shortName(nameOf(u))).join(", ")}.${nextTeam?" Try "+crew+".":""}`:
    paired?`${encounter.label} · ${crew} · ${other.result.status==="clear"?other.result.waves.map(n=>fmt(n,3)).join(" / ")+" AV":"Incomplete"}`:
    nextTeam?`${encounter.label} · ${crew}`:"No other available preset has four different characters.";
  return `<div class="panel floor-check ${complete?"both":""}">
    <div class="floor-overview">
      <div><b>${complete?icon("check"):""}${label}</b><span>${escapeText(summary)}</span></div>
      ${paired||nextTeam?`<button class="secondary" type="button" id="other-side">${paired?"View":"Run"} ${encounter.label.split(" · ")[0]}</button>`:""}
    </div>
    ${!paired&&stage==="yabuli"&&preset?.startsWith("nova")?"<small>The Himeko presets struggled against Yabuli’s barrier. Try Hoolay with Waveflair to leave Silver Wolf available.</small>":""}
    ${paired?`<small>Two independent simulations with eight distinct characters. ${complete?"Both teams cleared both waves under 150 AV each.":"At least one side still needs a clear."}</small>`:""}
    ${sample?`<small>Four-star Light Cones · 35 useful rolls each. Both rotations use the same eight builds. You need two copies each of Today’s Good Luck (S3 + S4) and Mushy Shroomy’s Adventures (both S5).</small>
    <div class="audit-actions"><button type="button" class="secondary" data-four-star="${alternate}">Try ${stages[alternate].name} + ${stages[stages[alternate].other].name}</button></div>`:""}
    ${floorComparison(sample)}
  </div>`;
}
function activatePartner(){
  if(!last||dirty||busy)return;
  const stage=stages[last.job.stage].other;
  openSide(stage,true);
  const el=dirty&&!busy?$("setup"):$("results");
  el.scrollIntoView({block:"start"});
}


// The full records are kept only for this browser session. Sharing a pair
// saves two ordinary editable configurations, never search output.
const floorReports=new WeakMap();
function floorComparison(sample){
  const report=floorReports.get(last);
  const valid=last.result.status==="clear";
  const count=report?.pairs.length;
  const options=valid&&floorSetups(db,last.job.stage,last).length;
  const locked=options?'<button type="button" class="secondary" data-scan="lock">Keep this team</button>':"";
  const actions=`<div class="audit-actions">${locked}<button type="button" class="secondary" data-scan="all">Compare all presets</button></div>`;
  const summary=report?fmt(count)+" compatible "+(count===1?"pair":"pairs"):"Compare Floor 12 teams";
  const intro=options?"Keep this result and try compatible partners, or search six presets per side.":"Search six preset teams per side.";
  return `<details id="floor-options"><summary>${summary} ${icon("chevron")}</summary>
    <p>${intro} New searches keep your off-team passive switches and elite Energy setting. Each preset gets 32 planning seeds and 2,000 fresh replays for a clear.</p>
    ${actions}
    ${sample?"":`<p>Try both sides with Waveflair and Silver Wolf, four-star Light Cones and 35 useful rolls per character. This replaces both setups with the example builds and account settings.</p>
    <button type="button" class="secondary" data-four-star="${last.job.stage}">Try four-star cones</button>`}
    <div id="pair-output" aria-live="polite">${report?pairRows(report):""}</div>
  </details>`;
}
function pairRows(report){
  const roster=({job,result})=>{
    const v=result.verification;
    const names=job.units.map(u=>shortName(nameOf(u)));
    const name=job.team==="party"?names.slice(0,2).join(" + "):teamOptions(job.stage)[job.team].replace(" · Elation","").replace("Aventurine · ","");
    const line=names.map((n,i)=>n+" E"+job.units[i].eidolon).join(" · ");
    return `<div class="pair-roster"><strong>${escapeText(name)}</strong>
      <span>${fmt(v.clears)} / ${fmt(v.count)} <small>fresh wins</small></span>
      <small>${escapeText(line)}</small>
    </div>`;
  };
  const rows=report.pairs.map(({pair:[a,b],cost},i)=>{
    const active=runs.get(a.job.stage)===a&&runs.get(b.job.stage)===b;
    return `<div class="match-row">
      ${roster(a)}${roster(b)}
      <div class="use-pair"><button class="secondary" type="button" data-match="${i}"${active?" disabled":""}>${active?"Loaded":"Open pair"}</button>
        <small>${cost} eidolon${cost===1?"":"s"}</small></div>
    </div>`;
  });
  const total=report.records.length;
  const clears=report.records.filter(r=>r.result.status==="clear").length;
  const label=report.locked?"Keeping the "+stages[report.anchor].name+" result":"All preset teams";
  const empty='<p>No compatible double clear was found within these searches. Try different builds or a wider search.</p>';
  const [first,second]=report.sides.map(id=>stages[id].name);
  const extra=rows.length>4?`<details class="more-misses"><summary>Show ${rows.length-4} more pairs ${icon("chevron")}</summary>${rows.slice(4).join("")}</details>`:"";
  return `<h4>${label} · ${clears} of ${total} teams cleared</h4>
    ${!rows.length?empty:`<p>12-1 · ${first} &nbsp; / &nbsp; 12-2 · ${second}</p>
    <small>Ranked on 128 separate trials per new search. Shown below are the fresh results for each side. Both waves must clear before 150 AV each.</small>
    <div class="match-list">${rows.slice(0,4).join("")}${extra}</div>
    <small>Each pair has eight different characters. Check the equipment and eidolons before trying it in game.</small>`}`;
}
function scanFloor(lock){
  if(!last||dirty||busy||viewing)return;
  const anchor=last.job.stage;
  const other=stages[anchor].other;
  const sides=stages[anchor].label.startsWith("12-1")?[anchor,other]:[other,anchor];
  const setups=floorSetups(db,anchor,lock?last:null,last.job);
  if(!setups.length)return;
  const previous=floorReports.get(last);
  if(previous&&previous.locked===lock&&(!lock||previous.records[0]===last)){
    $("pair-output").innerHTML=pairRows(previous);
    toast("These teams have already been checked with the same settings.");
    return;
  }
  $("results").scrollIntoView({block:"start"});
  send({task:"floor",setups},"Comparing Floor 12 teams…",records=>{
    if(lock)records.unshift(last);
    const report={anchor,locked:lock,records,sides,pairs:compatiblePairs(anchor,records)};
    floorReports.set(last,report);
    renderResults();
    $("floor-options").open=true;
    $("floor-options").scrollIntoView({block:"start"});
  });
}
function selectFloorPair(index){
  if(!last||dirty||busy||viewing)return;
  const report=floorReports.get(last);
  const result=report?.pairs[index];
  if(!result)return;
  const selected=result.pair.find(r=>r.job.stage===last.job.stage);
  for(const r of result.pair){
    runs.set(r.job.stage,r);
    floorReports.set(r,report);
  }
  restore(selected);
  $("results").scrollIntoView({block:"start"});
}
