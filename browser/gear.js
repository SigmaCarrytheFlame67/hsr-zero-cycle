"use strict";

const gearModes={fixed:"Fixed SPD",target:"Build relics",nearby:"Tune SPD",wide:"Wide tuning"};
const commonMains={auto:"Auto",atk:"ATK %",hp:"HP %",def:"DEF %"};
const lockable={
  body:{...commonMains,cr:"CRIT Rate",cd:"CRIT DMG",heal:"Healing",ehr:"Effect Hit Rate"},
  feet:{...commonMains,spd:"SPD"},sphere:{...commonMains,element:"Elemental DMG"},
  rope:{...commonMains,err:"Energy Regen",be:"Break Effect"},
};

function gearDefaults(){
  return {mode:"fixed",active:[true,true,true,true],max_subs:40,initial_substats:4,substat_tier:1,speed_tier:-1,compare_eagle:false};
}
function tuning(i){
  return config.gear&&config.gear.mode!=="fixed"&&(i===undefined||config.gear.active[i]);
}
function mainStats(u){
  const labels={body:"Body",feet:"Feet",sphere:"Sphere",rope:"Rope"};
  return `<h4>Main stats</h4><div class="pair">${Object.entries(lockable).map(([k,opts])=>field("main_"+k,labels[k],opts,u.relic_mains?.[k]??"auto")).join("")}</div>`;
}

function renderGear(){
  const {job,gear:g}=config;
  if(job.stage==="pompom"){
    $("build-mode").innerHTML=`<select id="gear-mode" aria-label="Build mode">${list(gearModes,g.mode)}</select>`;
  }else{
    $("build-mode").textContent=job.max_traces?"Max traces":"Recorded traces";
  }
  if(!tuning()){$("relic-controls").innerHTML="";return}
  const text={target:"Build the nearest six-piece setup for each SPD target.",
    nearby:"Try the targets above and nearby builds at ±0.1 SPD, one character at a time.",
    wide:"Also test ±0.3 and ±2.3 SPD targets and paired changes. Wide searches take longer."};
  const quality={0:"Low",1:"Medium",2:"High"};
  $("relic-controls").innerHTML=`<div class="gear-box">
    <p class="hint">${text[g.mode]} Other stats are rebuilt from the actual rolls.</p>
    <div class="pair">
      ${numberBox("max_subs","Useful rolls per unit",g.max_subs,0,54,1)}
      ${field("initial_substats","Starting lines",{3:"3 lines",4:"4 lines"},g.initial_substats)}
    </div>
    <details class="gear-more"><summary>Relic options ${icon("chevron")}</summary>
      <div class="pair">
        ${field("speed_tier","SPD rolls",{"-1":"Mixed",0:"2.0",1:"2.3",2:"2.6"},g.speed_tier)}
        ${field("substat_tier","Other rolls",quality,g.substat_tier)}
      </div>
      <h4>Generate for</h4>
      <div class="pair locks">${slotNames().map((n,i)=>toggle("tune"+i,shortName(n),g.active[i])).join("")}</div>
      ${toggle("compare_eagle","Also try Eagle on each selected unit",g.compare_eagle)}
      <p class="hint">Unchecked slots keep their manual stats. Edit a character to lock a main stat.</p>
    </details>
    <button type="button" id="preview-gear" class="secondary">Preview six pieces</button>
  </div>`;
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
  return builds.map((build,i)=>{
    if(!build)return "";
    const u=units[i];
    const pieces=build.pieces.map(p=>`<div class="piece"><div>
        <strong>${escapeText(p.slot)}</strong><span>${escapeText(p.main)} +${escapeText(p.main_text)}</span></div>
      <div class="lines">${p.lines.map(l=>`<span class="${l.counted?"useful":"filler"}">${escapeText(l.name)} ${escapeText(l.text)} <small>×${l.count}</small></span>`).join("")}</div>
      </div>`).join("");
    return `<details class="gear-unit">
      <summary>${portrait(u)}<span><strong>${escapeText(shortName(build.name))}</strong><small>${build.useful} useful / ${build.total} total · ${build.speed_rolls} SPD rolls</small></span>
        <b>${fmt(u.spd,3)} SPD</b>${icon("chevron")}</summary>
      <div class="gear-data">
        <p>${escapeText(build.cavern)} · ${escapeText(build.planar)}</p>
        <div class="numbers">${["cr","cd","err","atk","hp","defense","dmg_bonus","res","be","healing"].map(k=>`<span>${escapeText(labels[k]||({res:"Effect RES %",be:"Break %",healing:"Healing %"})[k])} <b>${fmt(u[k],3)}</b></span>`).join("")}</div>
        ${pieces}
      </div></details>`
  }).join("")+`<p class="hint">Each × count includes the initial roll. Dim lines are filler. These theoretical pieces meet the roll limits. Account ownership is unknown.</p>`;
}
function generatedResults(){
  if(!last.builds)return "";
  return `<details class="panel inspect" id="gear-results"><summary>${icon("adjust")}<b>Generated builds</b>
    <span>${last.stats.panels} candidate${last.stats.panels===1?"":"s"}</span>${icon("chevron")}</summary><div class="inner">
    <p>SPD and stats used for this replay. Your entries on the left are the requested targets.</p>
    ${gearReport({builds:last.builds,units:last.job.units})}
  </div></details>`;
}
