"use strict";

// Only the selected event is rendered. The compact guide stays a list of
// player commands, even when the simulation produces hundreds of hits.
function section(label,html,extra=""){
  if(!html)return "";
  return `<details class="breakdown ${extra}"><summary>${escapeText(label)}${icon("chevron")}</summary>${html}</details>`;
}
function targetTitle(h) {
  const target=h.name||("Target "+((h.target??0)+1));
  return target.replace(/^Blood of the Fallen God: /,"");
}
function hitDescription(h,units,i){
  const n=(key,value)=>`<span>${key} <b>${escapeText(value)}</b></span>`;
  const who=units[h.actor]?shortName(nameOf(units[h.actor])):h.actor===4?"Alloy Pommy":"Stage";
  const belongs=units[h.stats]&&h.stats!==h.actor?" · uses "+shortName(nameOf(units[h.stats]))+"’s stats":"";
  const kind=h.elation?"Elation":({ordinary:"Direct",elation:"Elation",true:"True",break_tick:"Break",ult:"Ultimate",fua:"Follow-up",aha:"Aha"})[h.kind]||h.kind||"Hit";
  const annotations=[
    h.bounce?"Bounce "+h.bounce:"",kind,h.broke?"Break":"",h.killed?"Defeat":""
  ].filter(Boolean).join(" · ");
  const flags=h.crit===true?"CRIT":h.crit===false&&h.kind!=="true"?"No crit":"";
  const amount=h.barrier_loss>0?h.barrier_loss:h.damage;
  const text=`<span class="hit-target"><b>${escapeText(targetTitle(h))}</b><small>${escapeText(annotations)}</small></span>
    <span class="hit-value"><b>${fmt(amount,1)}</b><small class="${h.crit?"crit":""}">${h.barrier_loss>0?"Shield · ":""}${flags}</small></span>`;
  const stats=[
    n("Raw DMG",fmt(h.damage,3)),
    Number.isFinite(h.loss??h.hp_loss)&&n("HP lost",fmt(h.loss??h.hp_loss,3)),
    h.barrier_loss>0&&n("Shield lost",fmt(h.barrier_loss,3)),
    h.break_damage>0&&n("Break DMG",fmt(h.break_damage,3)),
    Number.isFinite(h.tough_before)&&n("Toughness",fmt(h.tough_before,3)+" → "+fmt(h.tough_after,3)),
    Number.isFinite(h.tough)&&n("Toughness after",fmt(h.tough,3)),
    Number.isFinite(h.instant_credit)&&h.instant_credit>0&&n("Aha tally",fmt(h.instant_credit,3))
  ].filter(Boolean);
  const f=h.factors;
  if(f){
    stats.push(n("Base",fmt(f.base,3)),n("Coefficient",pct(h.coef)),n("Multiplier","×"+fmt(f.mult,4)),
        n("CRIT Rate",pct(h.rate)),n("CRIT DMG",pct(h.cd)));
    if(Number.isFinite(f.points)){
      stats.push(n("Elation",pct(f.elation)),n("Count",fmt(f.points)),n("Merrymake",pct(f.merry)));
    }else stats.push(n("DMG bonus",pct(f.boost)));
    stats.push(n("DEF multiplier","×"+fmt(h.def_mult,5)),n("RES",pct(h.res)),n("RES PEN",pct(h.pen)),
      n("Vulnerability",pct(h.vuln)),n("Reduction",pct(h.reduction)),n("Toughness multiplier","×"+fmt(h.stance,3)));
  }
  return `<details class="hit"><summary><span>${i+1}</span>${text}${icon("chevron")}</summary>
    <div class="hit-info"><b>${escapeText(who+belongs)}</b><div class="numbers">${stats.join("")}</div></div></details>`;
}
function eventInspection(r,idx,units) {
  const d=r.details?.[idx]||{},e=r.events[idx];
  const hits=d.hits||[];
  const who=i=>units[i]?shortName(nameOf(units[i])):"Stage";
  let html="";
  if(e.targeting){
    const t=e.targeting;
    const pinned=t.pinned?" · Pinned instead of "+openingName(t.natural):"";
    html+=`<p class="hit-odds"><b>${escapeText(openingName(t.slot))}</b> · ${fmt(t.weights[t.slot])} of ${fmt(t.total)} aggro · ${pct(t.chances[t.slot])} target chance${escapeText(pinned)}</p>`;
  }
  if(e.action==="Queue Ultimate"){
    const resolved=r.events.findIndex((after,j)=>j>idx&&after.actor===e.actor&&/Ultimate resolves/i.test(after.action));
    if(resolved>=0)html+=`<button type="button" class="jump-event" data-jump="${resolved}">View Ultimate resolution →</button>`;
  }
  if(d.enhancements)for(const p of d.enhancements){
    html+=`<p>Party Trick · ${fmt(p.before,3)} + ${fmt(p.gain,3)} crossed 480. ${fmt(p.after,3)} left.${p.already_ready?" Boost already active.":" Boost ready."}</p>`;
  }
  if(d.transfers?.length)html+=`<p>CB to Evanescia · ${d.transfers.map(t=>escapeText(who(t.from))+" +"+fmt(t.share,3)+(t.extra?" (+ "+fmt(t.extra,3)+" from E2)":"")).join(" · ")}</p>`;
  const energy=(d.energy||[]).map(g=>{
    const parts=[];
    if(g.base)parts.push(fmt(g.base,3)+" × "+fmt(g.err*100,3)+"%");
    if(g.fixed)parts.push(fmt(g.fixed,3)+" fixed");
    if(g.fox>1e-8)parts.push("Fox +"+fmt(g.fox,3));
    if(g.stored>1e-8)parts.push("Stored +"+fmt(g.stored,3));
    const excess=g.base*g.err+g.fixed-g.gained-g.stored;
    if(excess>1e-6)parts.push(fmt(excess,3)+" lost to cap");
    return `<div class="gain"><span>${escapeText(who(g.actor))} · ${escapeText(g.source)}</span>
      <b>${fmt(g.before,3)} → ${fmt(g.after,3)}</b><small>${parts.join(" · ")}</small></div>`;
  });
  if(energy.length)html+=section("Energy gains · "+energy.length,energy.join(""));
  if(d.gains?.length&&!energy.length){
    const grants=d.gains.map(([i,base,fixed,gained])=>`<p>${escapeText(who(i))} · ${fmt(base,3)} base + ${fmt(fixed,3)} fixed${Number.isFinite(gained)?" → +"+fmt(gained,3):""}</p>`);
    html+=section("Stage Energy · "+grants.length,grants.join(""));
  }
  for(const [i,target,damage] of d.ticks||[])html+=`<p>${escapeText(who(i))} · Break damage ${fmt(damage,2)} to target ${target+1}</p>`;
  if(d.bounces?.length){
    const changed=r.damageTest?.event===idx?last.damageRolls.rows[r.damageTest.id]:null;
    const labels=d.bounces.map((b,i)=>{
      const blocked=d.immune?.some(h=>h.bounce===b.index)&&!hits.some(h=>h.bounce===b.index);
      const label=escapeText(targetTitle(b))+(blocked?" (immune)":"");
      return changed?.bounce&&i===changed.packet?`<b class="changed-roll">${label}</b>`:label;
    });
    html+=`<p class="bounces"><b>Bounces</b> ${labels.join(" → ")}</p>`;
  }
  if(d.immune?.length){
    const grouped=new Map();
    for(const h of d.immune)grouped.set(h.name,1+(grouped.get(h.name)||0));
    html+=`<p>Field immunity blocked ${d.immune.length} hit${d.immune.length===1?"":"s"} before CRIT checks · ${[...grouped].map(([name,count])=>escapeText(name)+" ×"+count).join(" · ")}</p>`;
  }
  if(hits.length){
    const count=hits.filter(h=>h.crit===true).length;
    const eligible=hits.filter(h=>typeof h.crit==="boolean"&&h.kind!=="true").length;
    const label=hits.length+" damage "+(hits.length===1?"entry":"entries")+(eligible?" · "+count+" crit"+(count===1?"":"s"):"");
    html+=section(label,hits.map((h,i)=>hitDescription(h,units,i)).join(""),"packet-list");
  }
  if(d.gauge&&d.speed){
    const clock=(name,g,s)=>`<div class="gain"><span>${escapeText(name)}</span><b>${fmt(g/s,3)} AV</b><small>${fmt(g,2)} distance ÷ ${fmt(s,3)} SPD</small></div>`;
    const allies=d.gauge.map((g,i)=>clock(who(i),g,d.speed[i])).join("");
    const aha=d.instant?.[1]>0?clock("Aha Instant",...d.instant):"";
    html+=section("Action values",allies+aha+'<p>Current distance at the listed speed. Extra turns, queued actions and buffs can change who acts next.</p>');
  }
  if(d.formation?.length)html+=section("Enemy state · "+d.formation.length,d.formation.map(t=>{
    const flags=[t.locked?"Toughness locked":"",t.field?"Field active":"",t.exposed?"Exposed":""].filter(Boolean);
    if(Number.isFinite(t.toughness))flags.unshift(fmt(t.toughness,3)+" Toughness");
    return `<div class="gain"><span>${escapeText(targetTitle(t))}</span><b>${fmt(t.hp,0)} HP</b>${flags.length?`<small>${flags.join(" · ")}</small>`:""}</div>`;
  }).join(""));
  return html;
}
