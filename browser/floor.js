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
    if(team){setPreset(stage,team);return}
  }
  setPreset(stage);
}
function otherPreset(job){
  const stage=stages[job.stage].other;
  const preferred=stages[stage].defaultTeam;
  return [preferred,...Object.keys(teamOptions(stage))].find(team=>
    !overlap(job,defaults(stage,team).job).length);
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
function floorSummary(){
  if(viewing||last.job.stage==="pompom")return "";
  const {stage,other,common,paired,complete}=floorState(last);
  const option=otherSetups.get(stage);
  const nextTeam=option&&!overlap(option.job,last.job).length?option.job.team:otherPreset(last.job);
  const preset=paired?other.job.team:nextTeam;
  const encounter=stages[stage];
  const crew=teamOptions(stage)[preset];
  const label=complete?"Floor 12 · 0 cycles":paired?"Floor 12 · partial":"Other side";
  const summary=common.length?`These teams both use ${common.map(u=>shortName(nameOf(u))).join(", ")}.${nextTeam?" Try "+crew+".":""}`:
    paired?`${encounter.label} · ${crew.split(" · ")[0]} · ${other.result.status==="clear"?other.result.waves.map(n=>fmt(n,3)).join(" / ")+" AV":"Incomplete"}`:
    nextTeam?`${encounter.label} · ${crew.split(" · ")[0]}`:"No other available preset has four different characters.";
  return `<div class="panel floor-check ${complete?"both":""}">
    <div class="floor-overview">
      <div><b>${complete?icon("check"):""}${label}</b><span>${escapeText(summary)}</span></div>
      ${paired||nextTeam?`<button class="secondary" type="button" id="other-side">${paired?"View":"Run"} ${encounter.label.split(" · ")[0]}</button>`:""}
    </div>
    ${paired?`<small>Two independent simulations with eight distinct characters. ${complete?"Both teams cleared both waves under 150 AV each.":"At least one side still needs a clear."}</small>`:""}
  </div>`;
}
function activatePartner(){
  if(!last||dirty||busy)return;
  const stage=stages[last.job.stage].other;
  openSide(stage,true);
  const el=dirty&&!busy?$("setup"):$("results");
  el.scrollIntoView({block:"start"});
}
