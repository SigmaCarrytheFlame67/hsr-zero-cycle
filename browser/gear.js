"use strict";

function tuning(i){
  return config.gear&&config.gear.mode!=="fixed"&&(i===undefined||config.gear.active[i]);
}
function mainStats(u){
  const labels={body:"Body",feet:"Feet",sphere:"Sphere",rope:"Rope"};
  return `<h4>Main stats</h4><div class="pair">${Object.entries(lockable).map(([k,opts])=>field("main_"+k,labels[k],opts,u.relic_mains?.[k]??"auto")).join("")}</div>`;
}

function renderGear(){
  const {job,gear:g}=config;
  if(job.team!==moa){
    $("build-mode").innerHTML=`<select id="gear-mode" aria-label="Build mode">${list(gearModes,g.mode)}</select>`;
  }else{
    $("build-mode").textContent=job.max_traces?"Max traces":"Recorded traces";
  }
  if(!tuning()){$("relic-controls").innerHTML="";return}
  const text={target:"Build the nearest six-piece setup for each SPD target.",
    sets:"Try each selected character’s set list at your SPD targets, then up to eight combined swaps. Each combination gets its own rotation search.",
    pace:"Find the slowest speed that meets a turn cutoff. Also test builds that spend fewer rolls on SPD.",
    nearby:"Try the targets above and nearby builds at ±0.1 SPD, one character at a time.",
    wide:"Also test ±0.3 and ±2.3 SPD targets and paired changes. Wide searches take longer."};
  const quality={0:"Low",1:"Medium",2:"High"};
  $("relic-controls").innerHTML=`<div class="gear-box">
    <p class="hint">${text[g.mode]} Other stats are rebuilt from the actual rolls.</p>
    <div class="pair">
      ${numberBox("max_subs","Useful rolls per unit",g.max_subs,0,54,1)}
      ${field("initial_substats","Starting lines",{3:"3 lines",4:"4 lines"},g.initial_substats)}
    </div>
    ${g.mode==="pace"?paceControls(job,g):""}
    <details class="gear-more"><summary>Relic options ${icon("chevron")}</summary>
      <div class="pair">
        ${field("speed_tier","SPD rolls",{"-1":"Mixed",0:"2.0",1:"2.3",2:"2.6"},g.speed_tier)}
        ${field("substat_tier","Other rolls",quality,g.substat_tier)}
      </div>
      <h4>Generate for</h4>
      <div class="pair locks">${slotNames().map((n,i)=>toggle("tune"+i,shortName(n),g.active[i])).join("")}</div>
      ${g.mode==="sets"?"":toggle("compare_eagle","Also try Eagle on each selected unit",g.compare_eagle)}
      <p class="hint">Unchecked slots keep their manual stats. Edit a character to lock a main stat.</p>
    </details>
    <button type="button" id="preview-gear" class="secondary">${g.mode==="sets"?"Preview starting sets":"Preview six pieces"}</button>
  </div>`;
  paceEnabled();
  $("preview-gear").onclick=()=>{
    if(!$("setup").reportValidity())return;
    send({task:"preview",job,gear:g},"Constructing six-piece builds…",data=>{
      $("preview-body").innerHTML=gearReport(data);
      $("preview-modal").showModal();
    });
  };
}

function gearReport({builds,units}) {
  if(!builds)return "";
  return paceSummary(builds)+builds.map((build,i)=>{
    if(!build)return "";
    const u=units[i];
    const pieces=build.pieces.map(p=>`<div class="piece"><div>
        <strong>${escapeText(p.slot)}</strong><span>${escapeText(p.main)} +${escapeText(p.main_text)}</span></div>
      <div class="lines">${p.lines.map(l=>`<span class="${l.counted?"useful":"filler"}">${escapeText(l.name)} ${escapeText(l.text)} <small>×${l.count}</small></span>`).join("")}</div>
      </div>`).join("");
    return `<details class="gear-unit">
      <summary>${portrait(u)}<span><strong>${escapeText(shortName(build.name))}</strong><small>${build.useful} useful / ${build.total} total · ${build.speed_rolls} SPD roll${build.speed_rolls===1?"":"s"}</small></span>
        <b>${fmt(u.spd,3)} SPD</b>${icon("chevron")}</summary>
      <div class="gear-data">
        <p>${escapeText(build.cavern)} · ${escapeText(build.planar)}</p>
        <div class="numbers">${["cr","cd","err","atk","hp","defense","dmg_bonus","res","be","healing"].map(k=>`<span>${escapeText(labels[k]||({res:"Effect RES %",be:"Break %",healing:"Healing %"})[k])} <b>${fmt(u[k],3)}</b></span>`).join("")}</div>
        ${pieces}
      </div></details>`
  }).join("")+`<p class="hint">Each × count includes the initial roll. Dim lines are filler. These theoretical pieces meet the roll limits. Account ownership is unknown.</p>`;
}
function setSummary(){
  if(last.config.gear?.mode!=="sets")return "";
  const swaps=last.job.units.flatMap((u,i)=>{
    const before=last.config.job.units[i];
    const labels=[];
    for(const [key,names] of [["cavern_id",db.caverns],["planar_id",db.planars]]){
      if(before[key]!==u[key])labels.push((names[before[key]]||"Mixed")+" → "+(names[u[key]]||"Mixed"));
    }
    return labels.length?[`<div><b>${escapeText(shortName(nameOf(u)))}</b><span>${escapeText(labels.join(" · "))}</span></div>`]:[];
  });
  return `<div class="picked-sets">${swaps.join("")||"The selected build uses the starting sets."}
    ${viewing?"":'<button type="button" class="secondary" data-keep-sets>Keep these sets</button><small>Copies these sets to the team and reruns Build relics. You can then tune SPD.</small>'}
  </div>`;
}
function applySets(){
  if(!last||dirty||busy||viewing||last.config.gear?.mode!=="sets")return;
  config=keepSets(last.config,last.job.units);
  renderForm();
  changed();
  search(false);
}
function generatedResults(){
  if(!last.builds)return "";
  return `<details class="panel inspect" id="gear-results"><summary>${icon("adjust")}<b>Generated builds</b>
    <span>${last.stats.panels} candidate${last.stats.panels===1?"":"s"}</span>${icon("chevron")}</summary><div class="inner">
    <p>SPD and stats used for this replay. Your entries on the left are the requested targets.</p>
    ${setSummary()}
    ${gearReport({builds:last.builds,units:last.job.units})}
  </div></details>`;
}


function paceControls(job,gear){
  const p=gear.pace;
  const zero=job.stage==="pompom"&&job.max_av===0;
  const rows=slotNames().map((name,i)=>{
    const s=p.slots[i];
    return `<div class="pace-row" id="pace-row-${i}">
      <span title="${escapeText(name)}">${escapeText(shortName(name))}</span>
      ${[["turns","Turns",1,12,1],["eagle","Eagle Ults",0,12,1],["bonus","SPD change",-50,300,"any"]].map(([key,label,min,max,step])=>
        `<input id="pace-${key}-${i}" type="number" step="${step}" min="${min}" max="${max}" required
          aria-label="${escapeText(shortName(name))} · ${label}" value="${s[key]}">`).join("")}
    </div>`;
  }).join("");
  return `<div class="pace-box">
    <div class="pace-cutoff">${numberBox("pace-deadline","Before AV",p.deadline,0.01,2000)}
      <p class="hint">${zero?"0 AV clears rely on advances and extra actions. This cutoff is only a planning aid.":"The turn must fall strictly before the cutoff. A new MoC wave resets its clock."}</p>
    </div>
    <div class="pace-row pace-header"><span>Character</span><span>Turns</span><span>Eagle Ults</span><span>SPD ±</span></div>
    ${rows}
    <p class="hint">Count full 25% advances from Eagle before the target turn. SPD ± is a constant flat change. The fight uses real buffs and Ult timing.</p>
    ${toggle("pace-entry","Include Vonwacq on entry",p.entry)}
    ${toggle("pace-slower","Also test one speed below each cutoff",p.slower)}
  </div>`;
}
function paceEnabled(){
  const g=config.gear;
  if(g?.mode!=="pace")return;
  g.active.forEach((active,i)=>{
    $("pace-row-"+i).classList.toggle("inactive",!active);
    for(const key of ["turns","eagle","bonus"]){
      const el=$("pace-"+key+"-"+i);
      const needsSet=key==="eagle"&&config.job.units[i].cavern_id!=="110"&&!g.compare_eagle;
      el.disabled=!active||needsSet;
      el.title=needsSet?"Equip Eagle or compare Eagle in Relic options.":"";
    }
  });
}
function paceSummary(builds){
  if(!builds.some(b=>b?.pace))return "";
  const rows=builds.map(b=>{
    if(!b?.pace)return "";
    const p=b.pace;
    const flags=[p.entry?"Vonwacq":"",p.eagle?"Eagle ×"+p.eagle:"",p.bonus?(p.bonus>0?"+":"")+fmt(p.bonus,3)+" SPD":""].filter(Boolean);
    const extra=flags.length?" · "+flags.join(" · "):"";
    const gap=p.deadline-p.time;
    const delta=Math.abs(gap)<0.00000001?"at cutoff":fmt(Math.abs(gap),4)+(gap>0?" AV early":" AV late");
    const result=p.minimum==null?"Fastest legal build misses this estimate.":`Minimum ${fmt(p.minimum,3)} SPD · Fewest SPD rolls ${p.rolls} at ${fmt(p.economy,3)} SPD`;
    const slow=p.below!=null&&p.minimum!=null?" · "+fmt(p.below,3)+" falls short":"";
    return `<div class="pace-estimate${p.meets?"":" late"}">
      <div><b>${escapeText(shortName(b.name))} · ${fmt(b.spd,3)} SPD</b><strong>${delta}</strong></div>
      <span>Turn ${p.turns} at ${fmt(p.time,4)} / ${fmt(p.deadline,3)} AV${extra}</span>
      <small>${result}${slow}</small>
    </div>`;
  }).join("");
  return `<div class="pace-results"><h4>Estimated turn timing</h4>${rows}
    <p class="hint">Estimates assume constant speed and no wasted advances. Check the combat log for the actual turn order.</p>
  </div>`;
}
