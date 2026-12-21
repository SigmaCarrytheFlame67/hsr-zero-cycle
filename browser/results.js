"use strict";

function resultView(){
  const r=viewing||last.result;
  const as=last.job.stage==="pompom";
  return {r, as, setup:last.job, won:r.status==="clear", v:last.result.verification,
    inputs:r.events.filter(e=>e.input), wave:as?"Phase":"Wave", name:stages[last.job.stage].name};
}
// A resumed Silver Wolf volley is a solver decision without a new button.
function decisionLabel(index,policy){
  if(index==null)return "End of plan";
  let actions;
  if(policy){
    const group=last.branches.rows[policy.row];
    const id=policy.single?last.branches.fixed:group.plan;
    actions=last.branches.routes.find(x=>x.id===id).inputs.map(([actor,action,,auto])=>({actor,action,input:!auto}));
  }else actions=last.result.events.filter(e=>e.input||e.automatic_decision);
  const move=actions[index-1];
  if(!move)return "Decision "+index;
  const ordinal=move.input?"#"+actions.slice(0,index).filter(e=>e.input).length:"Automatic";
  return ordinal+" "+shortName(move.actor)+" "+move.action;
}
function mismatchText(r){
  const f=r.mismatch;
  if(!f)return r.reason;
  const where=(f.pass&&f.next!=null?"Pass before ":"")+decisionLabel(f.next,r.policy);
  return where+" · "+f.reason+(f.example?" · "+f.example:"");
}
function resultsBanner() {
  const {r,as,won,inputs,name,setup,v:baseline}=resultView();
  const v=r.recovery?r.recovery.sample:r.policy||baseline;
  const stats=r.recovery||last.stats;
  const checked=!!v?.count;
  const estimate=checked?pct(v.clears/v.count):"—";
  const status=won?"Simulated clear":r.status==="unsupported"?"Unmodeled mechanic":r.status==="none"?"No clear in range":viewing?"Replay stopped":"Search incomplete";
  const result=won?(as?`${fmt(r.av,3)} <small>AV used</small>`:"0 <small>cycles</small>"):("— <small>"+(as?"AV":"cycles")+"</small>");
  const avs=as?(won?fmt(2000-r.av,3)+" AV remaining":"Limit · "+fmt(setup.max_av,3)+" AV"):
    (r.waves||[]).map((av,i)=>`W${i+1} · ${fmt(av,3)}`).join(" / ")+" AV";
  const target=r.targets?.[0];
  const onTeam=setup.units.map(u=>shortName(nameOf(u)));
  const opening=!as||target===undefined?"":`<span>First hit <strong>${escapeText(onTeam[target]||openingName(target===11?4:target))}</strong></span>`;
  const buff=as?db.buffs.find(b=>b.id===setup.buff)?.name.split(" (")[0]:null;
  let detail="";
  if(!won){
    const hp=r.enemy_hp??r.hp;
    detail=`<div class="notice">${escapeText(mismatchText(r))}
    ${hp>0?`<br>${as?"Phase "+r.phase:"Wave "+r.waves?.length} · ${fmt(hp,0)} HP remaining${r.barrier>0?" + "+fmt(r.barrier,0)+" barrier":""}.`:""}
    ${!viewing&&r.status!=="none"?"Try more seeds, a wider beam or a different build.":""}</div>`;
  }
  return `<div class="panel outcome ${won?"success":"warning"}">
    <div class="head">
      <h1>${escapeText(name)}<span class="stage-kind">${as?" IV":" · "+stages[setup.stage].label.split(" · ")[0]}</span></h1>
      <div class="status-chip">${won?icon("check"):icon("clock")}${status}</div>
    </div>
    <div class="metrics">
      <div><strong>${result}</strong><span class="av-values">${avs}</span></div>
      <div><strong>${estimate}</strong><span>${checked?`${fmt(v.clears)} / ${fmt(v.count)} ${r.policy?"with this opening":(setup.forced?.length?"pinned":"fresh")+" trials"}`:(r.recovery?"Single-seed example":"No winning plan to test")}</span></div>
      <div><strong>${fmt(inputs.length)}</strong><span>Player inputs</span></div>
    </div>
    <div class="run-meta">
      <span>Seed <strong>${r.seed}</strong></span>${opening}
      ${buff?`<span>${escapeText(buff)}</span>`:""}
      ${r.policy?`<span>Route ${r.policy.letter} · ${r.policy.single?"fixed":"first-hit choice"}</span>`:`<span>${fmt(stats.expanded)} actions explored</span>
      <span>${fmt(stats.elapsed,0)} ms</span>`}
    </div>
    ${detail}
    ${recoveryControls(r)}
  </div>`;
}

function diagnostics(){
  const {setup,v,as,won,r}=resultView();
  const stats=last.stats, tested=!!v?.count;
  const names=setup.units.map(u=>shortName(nameOf(u)));
  if(r.policy||r.recovery)return "";
  const disabled=dirty?' disabled':'';
  const targeting=last.result.events.find(e=>e.action==="Soulmend Shears")?.targeting;
  const pins=tested&&as&&v.openings?.some(Number)?`<h4>First enemy hit</h4>
    <p class="hint">${targeting?.pinned?"The target is pinned. Odds show the unforced draw.":"Target odds come from each character’s share of the team’s aggro."} Each rate counts clears among trials that hit that target.</p>
    <div class="rolls">${v.openings.map((n,i)=>{
      const success=v.by_opening[i];
      const rate=n?success/n:0;
      const odds=targeting?.chances?.[i];
      return `<div><span>${escapeText(names[i]||openingName(i))}${odds!=null?`<small>${pct(odds)} to be hit · ${fmt(targeting.weights[i])}/${fmt(targeting.total)}</small>`:""}</span><meter min="0" max="1" value="${rate}" aria-label="${escapeText(names[i]||openingName(i))} conditional clear rate"></meter>
        <b>${fmt(success)} / ${fmt(n)}</b><span>${n?pct(rate):"—"}</span></div>`;
    }).join("")}</div>
    <p class="hint">Test a different target on the same seeds. The simulation consumes the original draw before overriding it.</p>
    <div class="inline"><select id="pin" aria-label="First-hit test">${list({"":"Natural RNG",...Object.fromEntries(names.map((n,i)=>[i,n]))},setup.forced[0]??r.targets?.[0]??"")}</select>
      <button class="secondary" id="test-pin" type="button"${disabled}>Test hit</button></div>
    <p class="hint" id="pin-stats" aria-live="polite"></p>`:"";
  const sample=tested?`<p>Same inputs on seeds <b>${v.first}–${v.first+v.count-1}</b>.
    ${v.clears?"Exact replays stop if the next input is unavailable.":"No fresh win in this sample. A rare planning clear can still be valid."}</p>
    ${v.clears?`<div class="sample-seeds">Replay a win ${v.wins.slice(0,6).map(seed=>`<button type="button" class="seed" data-seed="${seed}"${disabled}>${seed}</button>`).join("")}</div>`:""}`:"";
  return `<details id="rng" class="panel inspect">
    <summary>${icon("bars")}<b>RNG &amp; replay</b>
      <span>${tested?fmt(v.clears)+(setup.forced?.length?" pinned clear":" fresh clear")+(v.clears===1?"":"s"):fmt(stats.checked)+" searches"}</span>
      ${icon("chevron")}</summary>
    <div class="inner">
      <p>Planned from scratch on ${fmt(stats.checked)} ${stats.checked===1?"attempt":"attempts"} starting at seed ${stats.first}. ${stats.tuning?`Winning candidates were ranked on a separate ${stats.tuning}-seed sample.`:""}
      ${stats.goal==="fast"?"The lowest AV found is shown. A faster route may exist.":""}</p>
      ${sample}
      <form id="replay-form" class="inline"><input id="replay-seed" required aria-label="Replay seed" type="number" min="0" max="2147483647" step="1" value="${r.seed}">
        <button class="secondary"${disabled}>Replay seed</button></form>
      ${tested?pairedControls():""}
      ${pins}
      ${hitControls()}
      ${damageControls()}
      ${tested?auditControls():""}
      <p class="hint">${tested?"Rates describe this modeled path and sample. ":""}Timings, targeting and damage may differ in game.</p>
    </div></details>`;
}

function fightNotes() {
  const {as,setup,r}=resultView();
  const tech=setup.use_tech?setup.units.filter((u,i)=>setup.use_tech[i]).map(u=>shortName(nameOf(u))).join(", "):"";
  const entry=setup.use_tech?
    `<p><b>Initiate with ${escapeText(shortName(nameOf(setup.units[setup.tech_starter])))}.</b> Techniques · ${escapeText(tech||"None")}.</p>`:"";
  const account=[setup.global_castorice?"Castorice":null,
    setup.team==="silver-wolf"?"Silver Wolf (on team)":setup.global_sw?"Silver Wolf":null,
    setup.units.some(u=>u.char_id==="1511")?"Aha (on team)":setup.global_aha?"Aha ("+setup.global_aha_base_spd+" base SPD)":null
  ].filter(Boolean);
  const shadow=setup.stage==="hoolay"&&setup.team===moa?
    `<p>Decaying Shadow · ${setup.shared_shadow?"Imprisonment rolls on":"archived attacks without Imprisonment"}</p>`:"";
  const opening=as?"":`<p>Floor 12 · Rotation ${stages[setup.stage].rotation}. Each wave starts with 150 AV. ${escapeText(r.encounter?.turbulence||"")}</p>`;
  return `<details class="panel inspect"><summary>${icon("target")}<b>Setup &amp; model notes</b>${icon("chevron")}</summary>
  <div class="inner">${opening}${entry}${shadow}
  <p>Global passives · ${escapeText(account.join(", ")||"None enabled")}</p>
  <p>${setup.units.map(u=>escapeText(shortName(nameOf(u)))+" E"+u.eidolon+"S"+u.superimposition).join(" · ")}</p>
  ${(r.notes||[]).map(n=>`<p>${escapeText(n)}</p>`).join("")}
  <p>${as?"Fixed SPD refers to the displayed panel. Buffs and action advances change the actual turn order.":"Each side is tested independently. A complete floor needs two non-overlapping teams."}</p>
  <a href="https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/blob/main/docs/HELP_WANTED.md" target="_blank" rel="noopener">Report a mismatch ${icon("up-right")}</a></div>
  </details>`;
}

function timing(e) {
  return e.cue||e.timing||"";
}
function detailFor(r,idx,units) {
  const e=r.events[idx];
  const resources=[
    ["SP",e.sp],["Punchline",e.pl??e.punchline],["Wishpower",e.wish],["Fox",e.fox],["Party Trick",e.party],
    ["Overflow",e.overflow],["Pommy",e.pommy],["MMR",e.mmr],["Mem",e.mem],["Assist",e.assist],
    ["Damage",e.damage||undefined],["Enemy HP",e.enemy_hp??e.hp],["Toughness",e.tough??e.toughness],
    ["Barrier",e.barrier||undefined],["Antibac",e.stacks],
  ].filter(([,v])=>typeof v==="number");
  const numbers=resources.map(([k,v])=>`<span>${k} <b>${fmt(v,2)}</b></span>`).join("");
  const ult=e.ultimate;
  const tags=Array.isArray(e.stage_notes)?e.stage_notes.slice():[];
  if(ult)tags.push(`Evanescia · ${fmt(ult.held,2)} CB held · ${ult.effective} effective · ${ult.boost}× · ${ult.bounces} bounces`);
  if(e.refund)tags.push(`Overflow refund +${fmt(e.refund,2)} Energy`);
  if(e.break)tags.push("Weakness Break");
  if(e.boost)tags.push("Party Trick ready");
  if(e.firewall?.some(Boolean))tags.push("Firewall · "+units.filter((u,i)=>e.firewall[i]).map(u=>shortName(nameOf(u))).join(", "));
  e.moon_cocoon?.forEach((left,i)=>{
    if(left)tags.push(shortName(nameOf(units[i]))+" · Mooncocoon · "+left+" normal turn"+(left>1?"s":"")+" left");
  });
  if(e.rainblades?.length)tags.push("Rainblade order · "+e.target);
  for(const counters of e.resources||[]){
    if(counters?.knots){
      const knots=counters.knots.flatMap((v,i)=>v?["#"+(i+1)+" ×"+v]:[]);
      tags.push("Acheron · Crimson Knot "+(knots.join(", ")||"none")+" · "+counters.reserve+" in reserve · Thunder Core "+counters.thunder);
    }
    if(counters?.dragon){
      const [spd,gauge]=counters.dragon;
      const bond=counters.bond==null?"Unassigned":shortName(nameOf(units[counters.bond]));
      tags.push("Bondmate · "+bond+" · "+counters.enhanced+" enhanced actions left");
      if(spd>0)tags.push("Souldragon · "+fmt(spd,2)+" SPD · "+fmt(gauge/spd,3)+" AV to turn");
    }
    if(counters?.gluttony!=null){
      const bait=counters.bait==null?"none":"#"+(-9-counters.bait);
      tags.push("Ashveil · Bait "+bait+" · "+counters.charges+" Charges · "+counters.gluttony+" Gluttony ("+counters.gained+" gained)"+(counters.pending?" · Rancor queued":""));
    }
  }
  return `<div class="step-info">
    <div class="numbers">${numbers}</div>
    ${Array.isArray(e.energy)?`<div class="energies">${units.map((u,i)=>{
      const resource=u.char_id==="1511"&&e.wish!==undefined?e.wish+" Wish":
        u.char_id==="1308"?fmt(e.energy[i],2)+" / 9 Dream":fmt(e.energy[i],2)+" Energy";
      const health=e.party_hp?.[i]??e.health?.[i];
      return `<div><small>${escapeText(shortName(nameOf(u)))}</small><b>${resource}</b>${Number.isFinite(health)?`<small>${fmt(health,1)} HP</small>`:""}${e.party_shield?.[i]>0?`<small>${fmt(e.party_shield[i],1)} shield</small>`:""}${e.cb?`<small>${fmt(e.cb[i],2)} CB</small>`:""}</div>`;
    }).join("")}</div>`:""}
    ${tags.map(t=>`<p>${escapeText(t)}</p>`).join("")}
    ${eventInspection(r,idx,units)}
  </div>`;
}
function findUnit(actor,units){
  return units.find(u=>shortName(nameOf(u))===shortName(actor)||
    (u.char_id==="8008"&&actor.includes("Trailblazer"))||(u.char_id==="1511"&&actor==="Aeon Aha"));
}
function promptHold(e){
  return !e.input&&(e.action==="Pass"||e.action==="Hold Ultimates");
}
function endingLabel(held){
  return "New ending"+(held?" · "+held+" prompt"+(held===1?"":"s")+" already passed":"");
}
function stepsHtml() {
  const {r,setup,wave,won}=resultView();
  const units=setup.units;
  let n=0, phase=0, html="",held=0;
  for (let idx=0; idx<r.events.length;idx++){
    const e=r.events[idx];
    if(idx===r.recovery?.startIndex){
      html+=`<div class="new-ending" tabindex="-1">${endingLabel(allEvents?0:held)}</div>`;
      held=0;
    }
    if(promptHold(e))held++;
    if(!allEvents&&!e.input)continue;
    const actor=shortName(e.actor||"Stage");
    if(e.input)n++;
    if(e.wave!==phase){
      phase=e.wave;
      html+=`<div class="phase">${wave} ${phase}</div>`;
    }
    const unit=findUnit(e.actor||"",units);
    const title=`<span class="cmd"><strong>${escapeText(actor)}</strong>
        <span>${escapeText(e.action)}</span>${e.target?`<span class="target-name"> → ${escapeText(shortName(e.target))}</span>`:""}</span>`;
    const cue=timing(e);
    const description=[held&&e.input&&(!allEvents)?"Hold "+held+" prompt"+(held>1?"s":""):"",cue,...(allEvents?e.stage_notes||[]:[])].filter(Boolean).join(" · ");
    if(e.input)held=0;
    html+=`<details class="step ${e.input?"":"auto"}" data-event="${idx}"><summary>
      <span class="ordinal">${e.input?String(n).padStart(2,"0"):"·"}</span>
      ${unit?portrait(unit):`<span class="other">${icon("bolt")}</span>`}
      <span class="step-text">${title}${description?`<span class="cue">${escapeText(description)}</span>`:""}</span>
      <span class="time">${fmt(e.av,3)} AV</span>${icon("chevron")}</summary></details>`;
  }
  if(!html)html='<p class="empty">No player input is available in this window. Switch to All events to inspect the opening.</p>';
  if(won)html+=`<div class="finish">${icon("check")} Both ${wave.toLowerCase()}s cleared</div>`;
  return html;
}
function renderSteps(){
  $("timeline").innerHTML=stepsHtml();
  for (const b of document.querySelectorAll("[data-display]")) b.setAttribute("aria-pressed",String((b.dataset.display==="all")===allEvents));
}
function copySteps(){
  const {r,as,setup,wave,won,name}=resultView();
  const text=[`HSR 4.7 · ${name} · seed ${r.seed} · ${won?(as?fmt(r.av,3)+" AV":"0 cycles"):"partial replay"}`,
    setup.units.map(u=>`${shortName(nameOf(u))} E${u.eidolon}S${u.superimposition} (${fmt(u.spd,3)})`).join(" / ")];
  if(setup.use_tech){
    text.push(`${as?setup.buff:"Floor 12"} · initiate with ${nameOf(setup.units[setup.tech_starter])} · techniques ${setup.units.filter((u,i)=>setup.use_tech[i]).map(u=>shortName(nameOf(u))).join(", ")||"none"}`);
    if(as&&setup.units[r.targets?.[0]])text.push(`First hit → ${nameOf(setup.units[r.targets[0]])}`);
  }
  let phase=0,n=0,held=0;
  for(const [idx,e] of r.events.entries()){
    if(idx===r.recovery?.startIndex){
      text.push("",endingLabel(allEvents?0:held));
      held=0;
    }
    if(promptHold(e))held++;
    if(!e.input&&!allEvents)continue;
    if(phase!==e.wave){phase=e.wave;text.push("",wave+" "+phase)}
    const desc=[held&&e.input&&!allEvents?"hold "+held:"",timing(e),...(allEvents?e.stage_notes||[]:[])].filter(Boolean).join(", ");
    if(e.input)held=0;
    text.push(`${e.input?++n+".":"·"} [${fmt(e.av,3)} AV] ${e.actor} ${e.action}${e.target?" → "+e.target:""}${desc?" ("+desc+")":""}`);
  }
  if(viewing?.policy)text.splice(1,0,"Route "+r.policy.letter+" · "+openingName(r.policy.slot)+" · "+(r.policy.single?"fixed":"first-hit choice"));
  if(r.mismatch)text.push("Stopped at "+mismatchText(r));
  if(viewing?.recovery)text.splice(1,0,"Replanned after "+r.recovery.kept+" player inputs on seed "+r.seed+(r.recovery.condition?" · "+r.recovery.condition:""));
  if(viewing?.damageTest)text.splice(1,0,"Damage test · "+viewing.damageTest.title);
  if(viewing?.change)text.splice(1,0,"Target test · "+changeDescription(viewing.change));
  if(viewing?.adjusted)text.splice(1,0,"Replayed with adjusted passes and the original player inputs.");
  copyText(text.join("\n"),"Rotation copied");
}

function renderResults(){
  const {inputs,won,r}=resultView();
  const inspecting=$("rng")?.open;
  const branches=$("opening-panel")?.open;
  const comparing=$("compare")?.open;
  const oldScroll=window.scrollY;
  $("output").innerHTML=`
    ${pairBanner()}
    ${viewing?.recovery?recoveryBanner(r):viewing?.damageTest?damageBanner(r):viewing?.policy?openingBanner(r):viewing?`<div class="replay-banner">${viewing.change?escapeText(changeDescription(viewing.change))+" · ":""}${viewing.adjusted?"Adjusted prompts on":"Replaying"} seed ${r.seed} · rates refer to the original plan. <button class="quiet" data-seed="${last.job.seed}">Back to plan</button></div>`:""}
    ${resultsBanner()}
    ${floorSummary()}
    ${generatedResults()}
    ${diagnostics()}
    ${openingPanel()}
    ${investmentPanel()}
    <div class="panel rotation">
      <div class="head"><h2>${won?"Rotation":"Partial rotation"}</h2>
        <div class="tools">
          <button type="button" class="quiet" id="copy-steps" title="Copy the visible rotation">${icon("copy")}Copy</button>
          <button type="button" class="quiet" id="share" title="Copy a link to reproduce this search">${icon("chain")}Share</button>
          <button type="button" class="icon-button" id="download" aria-label="Download result JSON" title="Download result JSON">${icon("down")}</button>
        </div>
      </div>
      <div class="filters"><div role="group" aria-label="Show events" class="segments">
        <button data-display="inputs">Inputs · ${inputs.length}</button>
        <button data-display="all">All events · ${r.events.length}</button>
      </div><small>Expand for stats</small></div>
      <div id="timeline"></div>
    </div>
    ${fightNotes()}`;
  renderSteps();
  $("jump").hidden=false;
  $("jump").textContent=won?("View clear ↓"):"View attempt ↓";
  if($("rng"))$("rng").open=!!inspecting;
  if($("opening-panel"))$("opening-panel").open=!!branches&&!viewing?.policy;
  if($("compare"))$("compare").open=!!comparing&&!!last.comparisons;
  if($("replay-form"))$("replay-form").onsubmit=e=>{e.preventDefault();replay(Number($("replay-seed").value))};
  if($("test-pin"))$("test-pin").onclick=()=>testPin($("pin").value===""?null:Number($("pin").value));
  if($("other-side"))$("other-side").onclick=activatePartner;
  $("copy-steps").onclick=copySteps;
  $("share").onclick=share;
  $("download").onclick=download;
  $("timeline").addEventListener("toggle",event=>{
    const el=event.target;
    if(el.open&&el.dataset.event&&!el.querySelector(".step-info")){
      const index=Number(el.dataset.event);
      el.insertAdjacentHTML("beforeend",detailFor(r,index,last.job.units));
      if(r.damageTest?.event===index){
        const roll=last.damageRolls.rows[r.damageTest.id];
        const packet=el.querySelectorAll(".packet-list .hit")[roll.packet];
        if(!roll.bounce&&packet){
          el.querySelector(".packet-list").open=true;
          packet.open=true;
          packet.classList.add("changed-roll");
        }
      }
    }
  },true);
  if(viewing===null&&oldScroll===0)window.scrollTo(0,0);
}
$("output").addEventListener("click",e=>{
  const button=e.target.closest("button");
  if(!button)return;
  if(button.dataset.jump){
    allEvents=true;renderSteps();
    const dest=$("timeline").querySelector(`[data-event="${Number(button.dataset.jump)}"]`);
    if(dest){dest.open=true;dest.querySelector("summary").focus();dest.scrollIntoView({block:"center"})}
  }
  if(button.dataset.display){allEvents=button.dataset.display==="all";renderSteps()}
  if(button.dataset.seed)replay(Number(button.dataset.seed));
  if(button.hasAttribute("data-back-stop"))backToStop();
  if(button.hasAttribute("data-go-ending"))jumpEnding();
  if(button.dataset.recover!==undefined)recoverRun(Number(button.dataset.recover));
  if(button.hasAttribute("data-hit-test"))testHits();
  if(button.hasAttribute("data-damage-test"))testDamage();
  if(button.dataset.roll!==undefined)showDamage(Number(button.dataset.roll),Number(button.dataset.choice));
  if(button.dataset.hit!==undefined)showTarget(Number(button.dataset.hit),Number(button.dataset.slot),button.hasAttribute("data-passes"));
  if(button.dataset.branches)tryOpenings(Number(button.dataset.branches));
  if(button.dataset.branch!==undefined)showOpening(Number(button.dataset.branch),Number(button.dataset.trial),button.hasAttribute("data-single"));
  if(button.dataset.adjusted)replay(Number(button.dataset.adjusted),true);
  if(button.dataset.audit)runAudit(button.dataset.audit==="more");
  if(button.dataset.fourStar)searchFourStar(button.dataset.fourStar);
  if(button.dataset.scan)scanFloor(button.dataset.scan==="lock");
  if(button.dataset.match!==undefined)selectFloorPair(Number(button.dataset.match));
  if(button.dataset.compare)compareInvestment(button.dataset.compare,!!button.dataset.more);
  if(button.dataset.build!==undefined)openComparison(Number(button.dataset.build));
  if(button.hasAttribute("data-back-build"))backToComparison();
  if(button.hasAttribute("data-keep-sets"))applySets();
  if(button.hasAttribute("data-save-plan"))savePlan(false);
  if(button.hasAttribute("data-clear-plan"))savePlan(true);
  if(button.dataset.paired)comparePlans(Number(button.dataset.paired));
  if(button.dataset.sideReplay)pairedReplay(button.dataset.sideReplay,Number(button.dataset.sample));
  if(button.hasAttribute("data-pair-back"))pairedBack();
});
