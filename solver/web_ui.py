"""Interactive Web UI for the HSR 4.7 Cold-Start Bilevel Optimizer.

Includes all 99 characters, 172 light cones, 34 cavern sets, and 30 planar sets
from solver/data/starrailres/, plus boss encounter selection (currently AS 4.7
King Pom-Pom Difficulty IV). Press Enter anywhere to run the optimizer with
live Server-Sent Events (SSE) progress streaming.

    python solver/web_ui.py
    # Opens http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import time
import json
import queue
import threading
import uuid
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import roster
import universal_sim

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>HSR 4.7 Bilevel Optimizer</title>
<style>
  :root {
    --bg: #0f111a; --panel: #171a26; --card: #1e2233; --border: #2c324a;
    --text: #e6e9f2; --muted: #8b93ad; --accent: #6c8cff; --accent2: #a855f7;
    --ok: #34d399; --warn: #fbbf24; --bad: #f87171;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); }
  header { padding: 14px 22px; background: var(--panel); border-bottom: 1px solid var(--border); display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
  h1 { margin: 0; font-size: 18px; letter-spacing: 0.3px; }
  .sub { color: var(--muted); font-size: 12px; }
  .controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 12px 22px; background: #131622; border-bottom: 1px solid var(--border); }
  label.ctl { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: var(--muted); }
  select, input[type="number"], input[type="text"] {
    background: var(--bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 6px 8px; font-size: 13px; outline: none;
  }
  select:focus, input:focus { border-color: var(--accent); }
  button.run-btn {
    margin-left: auto; background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #fff; border: none; border-radius: 8px; padding: 10px 18px; font-size: 14px;
    font-weight: 600; cursor: pointer; display: flex; align-items: center; gap: 8px;
  }
  button.run-btn:disabled { opacity: 0.55; cursor: wait; }
  button.stop-btn {
    background: linear-gradient(135deg, #ef4444, #dc2626);
    color: #fff; border: none; border-radius: 8px; padding: 10px 14px; font-size: 13px;
    font-weight: 600; cursor: pointer; display: none; align-items: center; gap: 6px;
  }
  button.stop-btn:disabled { opacity: 0.5; cursor: wait; }
  button.pause-btn {
    background: linear-gradient(135deg, #f59e0b, #d97706);
    color: #fff; border: none; border-radius: 8px; padding: 10px 14px; font-size: 13px;
    font-weight: 600; cursor: pointer; display: none; align-items: center; gap: 6px;
  }
  button.pause-btn.resume { background: linear-gradient(135deg, #22c55e, #16a34a); }
  button.pause-btn:disabled { opacity: 0.5; cursor: wait; }
  .kbd { background: rgba(0,0,0,0.3); padding: 2px 6px; border-radius: 4px; font-size: 11px; font-family: monospace; }
  main { padding: 16px 22px; display: grid; gap: 16px; }
  .team-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px; display: flex; flex-direction: column; gap: 8px; }
  .card-head { display: flex; justify-content: space-between; align-items: center; }
  .slot-title { font-weight: 700; font-size: 14px; }
  .badge { font-size: 10px; padding: 2px 7px; border-radius: 999px; font-weight: 600; }
  .badge.full { background: rgba(52,211,153,0.16); color: var(--ok); border: 1px solid rgba(52,211,153,0.4); }
  .badge.gen { background: rgba(251,191,36,0.15); color: var(--warn); border: 1px solid rgba(251,191,36,0.35); }
  .row { display: grid; grid-template-columns: 1fr auto; gap: 6px; align-items: end; }
  .field { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--muted); }
  .stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  .stats-grid input { width: 100%; padding: 5px 6px; font-size: 12px; }
  .output-wrap { display: grid; grid-template-columns: 1.1fr 1fr; gap: 14px; }
  @media (max-width: 960px) { .output-wrap { grid-template-columns: 1fr; } }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }
  .panel h2 { margin: 0 0 10px; font-size: 14px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; display: flex; justify-content: space-between; align-items: center; }
  .stopwatch { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; color: var(--ok); display: inline-flex; align-items: center; gap: 6px; text-transform: none; letter-spacing: 0; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--muted); display: inline-block; }
  .dot.live { background: var(--ok); box-shadow: 0 0 8px var(--ok); animation: pulse 1s infinite; }
  @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
  .tick-line { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; color: var(--accent); margin-bottom: 6px; min-height: 16px; }
  .log { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; max-height: 360px; overflow-y: auto; white-space: pre-wrap; line-height: 1.45; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
  .kpi { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; }
  .kpi .v { font-size: 18px; font-weight: 700; color: var(--ok); }
  .kpi .k { font-size: 11px; color: var(--muted); }
  .steps { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; max-height: 290px; overflow-y: auto; display: grid; gap: 3px; }
  .step-item { padding: 3px 6px; background: rgba(255,255,255,0.03); border-radius: 4px; }
  .rot-tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
  .rot-tab { background: rgba(255,255,255,0.05); border: 1px solid var(--border); color: var(--muted); border-radius: 6px; padding: 4px 8px; font-size: 11px; cursor: pointer; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
  .rot-tab:hover { border-color: var(--accent); color: var(--text); }
  .rot-tab.active { background: rgba(99,102,241,0.22); border-color: var(--accent); color: var(--text); font-weight: 600; }
  .rng-bar { display: none; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; padding: 6px 8px; background: rgba(255,255,255,0.03); border: 1px solid var(--border); border-radius: 6px; font-size: 11px; color: var(--muted); }
  .rng-bar select { font-size: 11px; padding: 3px 6px; }
  .sw-disclaimer { display: none; padding: 8px 12px; border-radius: 8px; background: rgba(251,191,36,0.10); border: 1px solid rgba(251,191,36,0.38); color: #fde68a; font-size: 12px; line-height: 1.45; }
  .spd-disclaimer { padding: 8px 12px; border-radius: 8px; background: rgba(99,102,241,0.10); border: 1px solid rgba(99,102,241,0.35); color: #c7d2fe; font-size: 12px; line-height: 1.45; }
  .slot-flags { display: flex; gap: 8px; align-items: center; font-size: 11px; color: var(--muted); }
  .slot-flags label { display: inline-flex; gap: 3px; align-items: center; cursor: pointer; }
  .filter-inp { width: 100%; font-size: 11px; padding: 4px 6px; margin-bottom: 2px; }
  .shortcuts { display:flex; align-items:center; flex-wrap:wrap; gap:14px; }
  .shortcuts a, .shortcuts button { color:#b1c5ff; font-size:13px; }
  .shortcuts button { background:#212c4c; border:1px solid #425785; padding:8px 12px; font-weight:600; border-radius:6px; cursor:pointer; }
  .shortcuts button:hover { background:#2d3c66; }
  .hint { font-size:13px; line-height:1.55; color:#bac8e2; }
  .hint strong { color:#8ce4cc; }
  .panel, .card, main, .field { min-width:0; }
  .controls select, .controls label { max-width:100%; }
  .steps { white-space:pre-wrap; overflow-wrap:anywhere; }
  .kpis .v { overflow-wrap:anywhere; }
  @media(max-width:680px){ .team-grid, .output-wrap {grid-template-columns:minmax(0,1fr)} .kpis {grid-template-columns:repeat(2,1fr)} main, .controls, header {padding:12px} }
  .gear-controls { display:flex; gap:10px 16px; align-items:end; flex-wrap:wrap; }
  .gear-controls .ctl { flex:0 1 auto; }
  .gear-info { font-size:12px; line-height:1.5; color:var(--muted); }
  .gear-block { margin:10px 0; padding:12px; border-radius:10px; border:1px solid var(--border); }
  .gear-block[hidden], .gear-controls[hidden] { display:none; }
  #opening-data { margin:0 0 10px; font-size:12px; line-height:1.6; }
  #opening-data summary { cursor:pointer; color:#80ded2; }
  #opening-data table { width:100%; border-collapse:collapse; margin:8px 0; }
  #opening-data th, #opening-data td { text-align:right; border-bottom:1px solid var(--border); padding:4px; }
  #opening-data th:first-child, #opening-data td:first-child { text-align:left; }
  #opening-data select { font-size:12px; margin-left:5px; }
  .gear-panel { margin-top:8px; }
  .gear-panel summary { padding:6px 0; cursor:pointer; font-weight:600; font-size:12px; }
  .gear-panel .grid { display:grid; gap:6px; grid-template-columns:repeat(auto-fit,minmax(185px,1fr)); }
  .gear-piece { background:rgba(100,116,139,.09); border-radius:7px; padding:8px; font-size:12px; font-variant-numeric:tabular-nums; }
  .gear-row { display:flex; justify-content:space-between; gap:8px; margin:4px 0; }
  .gear-row small { display:block; color:var(--muted); line-height:1.45; }
  .gear-row.spd { color:#93c5fd; font-weight:600; }
  .gear-row.filler { color:var(--muted); }
  .gear-prefs { margin-top:8px; font-size:12px; }
  .gear-prefs summary { cursor:pointer; }
  .gear-prefs .stats-grid { grid-template-columns:1fr 1fr; }
  .gear-prefs select { width:100%; }
</style>
</head>
<body>
<header>
  <div>
    <h1>HSR 4.7 · King Pom-Pom IV</h1>
    <div class="sub" id="db-counts">Loading 4.7 database...</div>
  </div>
  <div class="shortcuts">
    <a href="/original" target="_blank" rel="noopener">Original rotation ↗</a>
    <a href="/reference" target="_blank" rel="noopener">Video combat log ↗</a>
    <a href="/moc" target="_blank" rel="noopener">MoC · Hoolay replay ↗</a>
    <button type="button" id="eva-demo" disabled>Reset Evanescia 0 AV preset</button>
  </div>
</header>

<div class="controls">
  <label class="ctl">
    Boss Encounter
    <select id="encounter"></select>
  </label>
  <label class="ctl">
    AS Buff
    <select id="as_buff"></select>
  </label>
  <label class="ctl">
    Team Preset
    <select id="preset"></select>
  </label>
  <label class="ctl">
    Speed Mode
    <select id="speed_mode">
      <option value="auto_all">Auto (Algorithm Decides All Speeds)</option>
      <option value="custom">Custom / Per-Slot Auto</option>
      <option value="fixed" selected>Fixed Panel SPD</option>
    </select>
  </label>
  <label class="ctl">
    Beam Width
    <input id="beam_width" type="number" value="48" min="8" max="64" style="width:74px" />
  </label>
  <label class="ctl">
    Verify Seeds
    <input id="verify_seeds" type="number" value="500" min="20" max="10000" style="width:90px" />
  </label>
  <label class="ctl">
    Top Clears
    <span style="display:flex;gap:4px;align-items:center;">
      <select id="top_k_mode" style="width:104px">
        <option value="1">Top 1</option>
        <option value="5" selected>Top 5</option>
        <option value="10">Top 10</option>
        <option value="25">Top 25</option>
        <option value="custom">Custom...</option>
      </select>
      <input id="top_k_custom" type="number" value="25" min="1" max="200" style="width:62px;display:none;" />
    </span>
  </label>
  <label class="ctl">
    Useful rolls per unit
    <select id="max_subs" style="width:136px">
      <option value="30">Up to 30</option>
      <option value="35">Up to 35</option>
      <option value="40" selected>Up to 40</option>
      <option value="45">Up to 45</option>
      <option value="50">Up to 50</option>
      <option value="54">Up to 54</option>
    </select>
  </label>
  <label class="ctl" title="Beam is fast but keeps only the best Beam Width states at each step, so nothing it finds is proven best. Exhaustive then tries every action sequence on the best build for each proof seed and reports PROVEN, NONE, or INCOMPLETE if it runs out of time.">
    Search Mode
    <select id="search_mode" style="width:150px">
      <option value="zero" selected>First 0 AV clear</option>
      <option value="beam">Beam (fast, unproven)</option>
      <option value="exhaustive">Beam + Exhaustive proof</option>
    </select>
  </label>
  <label class="ctl zero-ctl" style="display:none" title="Exact uses every recorded pass. Match windows keeps all moves and targets, and waits for the same type of Ultimate prompt.">Verification timing
    <select id="timing"><option value="fixed">Exact inputs</option><option value="window">Match windows</option></select>
  </label>
  <label class="ctl zero-ctl" style="display:none">First seed
    <input id="seed_start" type="number" min="0" value="1" style="width:76px">
  </label>
  <label class="ctl zero-ctl" style="display:none">Seeds to search
    <input id="plan_seeds" type="number" min="1" max="10000" value="32" style="width:84px">
  </label>
  <label class="ctl proof-ctl" style="display:none" title="Seeds 1..N. A proof is for one seed's RNG stream: the best exact route on that seed.">
    Proof Seeds
    <input id="proof_seeds" type="number" value="4" min="1" max="50" style="width:62px" />
  </label>
  <label class="ctl proof-ctl" style="display:none" title="Per seed. When it runs out, that seed is INCOMPLETE: best found so far plus what an unexplored branch could still reach.">
    Proof Time/Seed (s)
    <input id="proof_time" type="number" value="60" min="5" max="3600" style="width:72px" />
  </label>
  <button class="run-btn" id="run-btn">Run search <span class="kbd">Enter</span></button>
  <button class="pause-btn" id="pause-btn" title="Pause the search; Resume picks up where it left off">Pause</button>
  <button class="stop-btn" id="stop-btn" title="Stop now and keep the best clears found so far">Stop</button>
</div>

<main>
  <div class="hint" id="global-passives">
    <strong>Off-team passives</strong>
    <label><input type="checkbox" id="global_castorice"> Castorice · Mooncocoon</label>
    <label><input type="checkbox" id="global_sw"> Silver Wolf LV.999 · Firewall</label>
    <label><input type="checkbox" id="global_aha"> Aeon ★ Aha · Instant SPD</label>
    <label id="global-aha-details" hidden>Aha's base SPD
      <select id="global_aha_base_spd">
        <option value="94">94 · No signature</option>
        <option value="106">106 · S1</option>
        <option value="108">108 · S2</option>
        <option value="110">110 · S3</option>
        <option value="112">112 · S4</option>
        <option value="114">114 · S5</option>
      </select>
    </label>
    <span class="sub">Characters on the team always supply their own passive.</span>
  </div>
  <div class="hint" id="zero-note" hidden><strong>Fixed build · 0 AV</strong> &nbsp; Search stops at the first win. The timeline shows that seed. The clear rate uses fresh seeds. Match windows lets the number of passes change while keeping the same moves and targets. A missed search can still have a solution.</div>
  <div class="team-grid" id="team-grid"></div>
  <section class="gear-block" id="gear-settings" hidden>
    <div class="gear-controls">
      <label class="ctl">Initial lines
        <select id="initial_substats"><option value="4">4 per piece</option><option value="3">3 per piece</option></select>
      </label>
      <label class="ctl">SPD rolls
        <select id="speed_tier"><option value="-1">Any legal mix</option><option value="0">2.0</option><option value="1">2.3</option><option value="2">2.6</option></select>
      </label>
      <label class="ctl">Other useful rolls
        <select id="substat_tier"><option value="0">Low</option><option value="1" selected>Mid</option><option value="2">High</option></select>
      </label>
      <button type="button" class="btn" id="preview-gear">Preview six pieces</button>
    </div>
    <p class="gear-info">Auto slots use your stats as targets. Every trial equips six +15 five-star pieces and recalculates the panel. SPD boots cannot roll SPD. A four-line start allows up to six rolls of one stat, a three-line start up to five. Fixed slots keep their entered panels.</p>
    <div id="preview-pieces" aria-live="polite"></div>
  </section>
  <div class="spd-disclaimer" id="spd-disclaimer">
    <strong>Decimal SPD Note:</strong> In-game stat screens round SPD <em>down</em> to a whole number (e.g., two units both displaying <strong>167</strong> may actually be <strong>167.2</strong> vs <strong>167.3</strong>, changing turn order and exact AV breakpoints). For accurate Fixed SPD runs, check your characters' exact decimal SPD on a tool like <a href="https://fribbels.github.io/hsr-optimizer" target="_blank" rel="noopener noreferrer" style="color:#93c5fd;text-decoration:underline;">Fribbels HSR Optimizer</a> and enter the decimal values directly.
  </div>
  <div class="sw-disclaimer" id="sw-disclaimer">
    <strong>SW999 RNG Note:</strong> Silver Wolf LV.999 has high micro-RNG (Top Loot Box item rolls: +20% DMG / +2 SP / +3 Punchline, decaying SP-spend trigger chances 100% &rarr; 20% &rarr; 4%, and EBA bounce spread). Because enumerating every micro-RNG branch is infeasible, clear consistency is evaluated via Monte Carlo across your Verify Seeds, and the timeline displays the exact rolled item &amp; trigger chance on the sample seed.
  </div>
  <div class="output-wrap">
    <div class="panel">
      <h2>
        <span>Live Search Progress</span>
        <span class="stopwatch"><span class="dot" id="sw-dot"></span><span id="sw-time">Idle</span></span>
      </h2>
      <div class="tick-line" id="tick-line"></div>
      <div class="log" id="log">Ready. Select your team, light cones, relic & planar sets, then press Enter.</div>
    </div>
    <div class="panel">
      <h2>Rotation &amp; replay <label class="sub"><input type="checkbox" id="only-inputs"> Inputs only</label>
        <label class="sub"><input type="checkbox" id="debug-log"> Debug</label></h2>
      <div class="kpis" id="kpis">
        <div class="kpi"><div class="v" id="k-av10">—</div><div class="k">Best remaining AV</div></div>
        <div class="kpi"><div class="v" id="k-rate">—</div><div class="k">Clear rate</div></div>
        <div class="kpi"><div class="v" id="k-med">—</div><div class="k">Median remaining AV</div></div>
        <div class="kpi"><div class="v" id="k-buff">—</div><div class="k">Stage buff</div></div>
      </div>
      <div class="sub" id="k-speeds" style="margin-bottom:8px;">Panel SPD: —</div>
      <div id="result-pieces"></div>
      <details id="opening-data" hidden>
        <summary id="opening-summary">Opening hit and 0 AV replays</summary>
        <div id="opening-body"></div>
      </details>
      <div class="rng-bar" id="rng-bar"></div>
      <div class="sub" id="rng-note" style="margin:-4px 0 8px;font-size:12px;"></div>
      <div class="rot-tabs" id="rot-tabs"></div>
      <div class="steps" id="steps"></div>
    </div>
  </div>
</main>

<script>
let DB = null;
let running = false;

function optHtml(items, labelFn, disableFn = null) {
  return items.map(it => {
    const dis = disableFn && disableFn(it) ? ' disabled' : '';
    return `<option value="${it.id}"${dis}>${labelFn(it)}</option>`;
  }).join('');
}

function filterSelect(selectEl, items, query, labelFn, disableFn = null) {
  const cur = selectEl.value;
  const q = query.trim().toLowerCase();
  const filtered = q ? items.filter(it => labelFn(it).toLowerCase().includes(q)) : items;
  const list = filtered.length ? filtered : items;
  selectEl.innerHTML = optHtml(list, labelFn, disableFn);
  if (list.some(it => it.id === cur && !(disableFn && disableFn(it)))) {
    selectEl.value = cur;
  } else {
    const firstEnabled = list.find(it => !(disableFn && disableFn(it)));
    if (firstEnabled) selectEl.value = firstEnabled.id;
  }
}

function buildCards() {
  const grid = document.getElementById('team-grid');
  grid.innerHTML = '';
  const readyCount = DB.characters.filter(c => c.full_kit).length;
  const charLabel = c => c.full_kit
    ? `${c.name} (${c.element} · ${c.path}) ★`
    : `${c.name} (${c.element} · ${c.path}) [Unavailable]`;
  const charDisabled = c => !c.full_kit;
  const coneLabel = lc => `${lc.name} (${lc.rarity}★ ${lc.path})${lc.full_kit ? ' ★' : ''}`;
  const setLabel = s => `${s.name}${s.full_kit ? ' ★' : ''}`;

  for (let i = 0; i < 4; i++) {
    const card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = `
      <div class="card-head">
        <span class="slot-title">Slot ${i + 1}</span>
        <span class="slot-flags">
          <label title="This unit attacks to enter combat"><input type="radio" name="tech_starter" id="enter-${i}" value="${i}" ${i === 0 ? 'checked' : ''} />Enter</label>
          <label title="Use this unit's Technique before battle"><input type="checkbox" id="tech-${i}" checked />Tech</label>
          <span class="badge full" id="badge-${i}">Full Kit</span>
        </span>
      </div>
      <div class="row">
        <div class="field">
          Character (${readyCount} Ready / ${DB.characters.length})
          <input class="filter-inp" placeholder="Filter character..." data-filter="char-${i}" />
          <select id="char-${i}">${optHtml(DB.characters, charLabel, charDisabled)}</select>
        </div>
        <div class="field">
          Eidolon
          <select id="eid-${i}">${[0,1,2,3,4,5,6].map(e => `<option value="${e}">E${e}</option>`).join('')}</select>
        </div>
      </div>
      <div class="row">
        <div class="field">
          Light Cone (172) <span class="sub" title="A star after the Path marks dedicated passive logic. Conditional effects still need testing.">★ passive logic</span>
          <input class="filter-inp" placeholder="Filter light cone..." data-filter="cone-${i}" />
          <select id="cone-${i}">${optHtml(DB.light_cones, coneLabel)}</select>
        </div>
        <div class="field">
          Superimp
          <select id="sup-${i}">${[1,2,3,4,5].map(s => `<option value="${s}">S${s}</option>`).join('')}</select>
        </div>
      </div>
      <div class="field">
        Cavern Relic Set (34)
        <select id="cav-${i}">${optHtml(DB.cavern_sets, setLabel)}</select>
      </div>
      <div class="field">
        Planar Ornament Set (30)
        <select id="pln-${i}">${optHtml(DB.planar_sets, setLabel)}</select>
      </div>
      <div class="stats-grid">
        <div class="field" id="spd-wrap-${i}">
          <span style="display:flex;justify-content:space-between;align-items:center;">SPD <label style="display:flex;gap:2px;align-items:center;cursor:pointer;color:var(--accent);font-size:10px;"><input id="auto-spd-${i}" type="checkbox" checked />Auto</label></span>
          <input id="spd-${i}" type="number" step="0.001" placeholder="Auto" disabled />
        </div>
        <div class="field">CR%<input id="cr-${i}" type="number" step="0.1" /></div>
        <div class="field">CD%<input id="cd-${i}" type="number" step="0.1" /></div>
        <div class="field">ATK<input id="atk-${i}" type="number" step="1" /></div>
        <div class="field">HP<input id="hp-${i}" type="number" step="1" /></div>
        <div class="field">DEF<input id="def-${i}" type="number" step="1" /></div>
        <div class="field">DMG%<input id="dmg-${i}" type="number" step="0.1" /></div>
        <div class="field">ERR%<input id="err-${i}" type="number" step="0.1" /></div>
      </div>
      <details class="gear-prefs" id="gear-locks-${i}" hidden>
        <summary>Auto SPD and main stats</summary>
        <div class="stats-grid">
          <label class="field">SPD target<input id="goal-${i}" type="number" min="1" step="0.001" placeholder="Preset" /></label>
          ${['feet','body','sphere','rope'].map(piece => {
            const available = {feet:['SPD'], body:['CR','CD','EHR','Heal'], sphere:['Element'], rope:['ERR','BE']};
            return '<label class="field">' + piece[0].toUpperCase() + piece.slice(1) +
              '<select id="main-' + piece + '-' + i + '"><option value="auto">Auto</option>' +
              [...available[piece], 'ATK%', 'HP%', 'DEF%'].map(x =>
                  '<option value="' + x.toLowerCase() + '">' + x + '</option>').join('') + '</select></label>';
          }).join('')}
        </div>
      </details>
    `;
    grid.appendChild(card);

    card.querySelector(`[data-filter="char-${i}"]`).addEventListener('input', e => {
      filterSelect(document.getElementById(`char-${i}`), DB.characters, e.target.value, charLabel, charDisabled);
    });
    card.querySelector(`[data-filter="cone-${i}"]`).addEventListener('input', e => {
      filterSelect(document.getElementById(`cone-${i}`), DB.light_cones, e.target.value, coneLabel);
    });
    document.getElementById(`char-${i}`).addEventListener('change', () => onCharChange(i));
    document.getElementById(`auto-spd-${i}`).addEventListener('change', () => {
      // Unchecking/checking any slot switches top dropdown to custom/all-auto/all-fixed automatically
      const checks = [0,1,2,3].map(k => document.getElementById(`auto-spd-${k}`).checked);
      const sel = document.getElementById('speed_mode');
      if (checks.every(Boolean)) sel.value = 'auto_all';
      else if (checks.every(x => !x)) sel.value = 'fixed';
      else sel.value = 'custom';
      syncSlotSpeedUI(i);
    });
  }
}

function syncSlotSpeedUI(i) {
  const chk = document.getElementById(`auto-spd-${i}`);
  const inp = document.getElementById(`spd-${i}`);
  chk.disabled = document.getElementById('search_mode').value === 'zero';
  inp.disabled = chk.checked;
  document.getElementById(`gear-locks-${i}`).hidden = !chk.checked;
  const hasAuto = [0,1,2,3].some(j => document.getElementById(`auto-spd-${j}`)?.checked);
  document.getElementById('gear-settings').hidden = !hasAuto;
  document.getElementById('max_subs').closest('label').style.display = hasAuto ? '' : 'none';
  if (chk.checked) {
    if (inp.value) inp.dataset.saved = inp.value;
    inp.value = '';
    inp.placeholder = 'Auto';
    document.getElementById(`goal-${i}`).placeholder = inp.dataset.saved || 'Preset';
  } else {
    if (!inp.value && inp.dataset.saved) inp.value = inp.dataset.saved;
    inp.placeholder = 'SPD';
  }
}

function syncAllSpeedUI() {
  const mode = document.getElementById('speed_mode').value;
  for (let i = 0; i < 4; i++) {
    const chk = document.getElementById(`auto-spd-${i}`);
    if (mode === 'auto_all') chk.checked = true;
    else if (mode === 'fixed') chk.checked = false;
    syncSlotSpeedUI(i);
  }
}

function syncSwDisclaimer() {
  const hasSw = [0,1,2,3].some(k => {
    const el = document.getElementById(`char-${k}`);
    return el && el.value === '1506';
  });
  document.getElementById('sw-disclaimer').style.display = hasSw ? 'block' : 'none';
}

function onCharChange(i) {
  syncSwDisclaimer();
  const cid = document.getElementById(`char-${i}`).value;
  const c = DB.characters.find(x => x.id === cid);
  if (!c) return;
  const b = document.getElementById(`badge-${i}`);
  b.textContent = c.full_kit ? 'Modeled' : 'Unavailable';
  b.className = 'badge ' + (c.full_kit ? 'full' : 'gen');
  const spdInp = document.getElementById(`spd-${i}`);
  spdInp.dataset.saved = c.default_panel.spd;
  if (!document.getElementById(`auto-spd-${i}`).checked) {
    spdInp.value = c.default_panel.spd;
  }
  document.getElementById(`cr-${i}`).value = (c.default_panel.cr * 100).toFixed(1);
  document.getElementById(`cd-${i}`).value = (c.default_panel.cd * 100).toFixed(1);
  document.getElementById(`atk-${i}`).value = c.default_panel.atk;
  document.getElementById(`hp-${i}`).value = c.default_panel.hp;
  document.getElementById(`def-${i}`).value = c.default_panel.defense;
  document.getElementById(`dmg-${i}`).value = c.default_panel.dmg_bonus;
  document.getElementById(`err-${i}`).value = c.default_panel.err;
}

function applyPreset(idx) {
  const p = DB.presets[idx];
  if (!p) return;
  document.getElementById('encounter').value = p.encounter;
  document.getElementById('as_buff').value = p.as_buff;
  for (const key of ['global_castorice', 'global_sw', 'global_aha']) {
    document.getElementById(key).checked = Boolean(p[key]);
  }
  document.getElementById('global_aha_base_spd').value = p.global_aha_base_spd ?? 94;
  updatePassives();
  p.units.forEach((u, i) => {
    document.getElementById(`char-${i}`).value = u.char_id;
    onCharChange(i);
    document.getElementById(`eid-${i}`).value = u.eidolon;
    document.getElementById(`cone-${i}`).value = u.cone_id;
    document.getElementById(`sup-${i}`).value = u.superimposition;
    document.getElementById(`cav-${i}`).value = u.cavern_id;
    document.getElementById(`pln-${i}`).value = u.planar_id;
    document.getElementById(`spd-${i}`).dataset.saved = u.spd;
    if (!document.getElementById(`auto-spd-${i}`).checked) {
      document.getElementById(`spd-${i}`).value = u.spd;
    }
    document.getElementById(`cr-${i}`).value = u.cr;
    document.getElementById(`cd-${i}`).value = u.cd;
    document.getElementById(`atk-${i}`).value = u.atk;
    document.getElementById(`hp-${i}`).value = u.hp ?? 3500;
    document.getElementById(`def-${i}`).value = u.defense;
    document.getElementById(`dmg-${i}`).value = u.dmg_bonus ?? 0;
    document.getElementById(`err-${i}`).value = u.err ?? 100;
  });
}

function updatePassives() {
  document.getElementById('global-aha-details').hidden = !document.getElementById('global_aha').checked;
}
document.getElementById('global_aha').addEventListener('change', updatePassives);

function gearText(text) {
  const el = document.createElement('span');
  el.textContent = text;
  return el.innerHTML;
}

function renderGear(id, builds, preview=false) {
  const pane = document.getElementById(id);
  pane.replaceChildren();
  if (!builds?.some(Boolean)) return;
  const fmt = (n, digits=3) => String(Number(n.toFixed(digits)));
  builds.forEach((build, slot) => {
    if (!build) return;
    const details = document.createElement('details');
    details.className = 'gear-panel';
    details.open = preview && !pane.childElementCount;
    const panel = build.panel;
    const stats = ['ATK ' + fmt(panel.atk, 1), 'HP ' + fmt(panel.hp, 1), 'DEF ' + fmt(panel.defense, 1),
      ...Object.entries({cr:'CR',cd:'CD',dmg_bonus:'DMG',err:'ERR',ehr:'EHR',res:'RES',be:'BE',healing:'Healing'})
        .map(([key, name]) => name + ' ' + fmt(100 * panel[key], 4) + '%')];
    details.innerHTML = '<summary>' + (slot + 1) + '. ' + gearText(build.name) + ' · ' + fmt(build.spd) +
      ' SPD · ' + build.speed_rolls + ' SPD rolls · ' + build.useful + '/' + build.budget + ' useful · ' +
      build.total + ' total</summary><div class="gear-info">' + gearText(build.cavern) + ' + ' + gearText(build.planar) +
      '<br>' + stats.join(' · ') + '<br>Budgeted stats include ' + build.counted.map(gearText).join(', ') +
      '. Dim lines are other rolls. All lines affect the panel.</div><div class="grid">' +
      build.pieces.map(p => '<article class="gear-piece"><strong>' + gearText(p.slot) + ' · ' +
        gearText(p.main) + ' ' + gearText(p.main_text) + '</strong><div class="gear-info">' + p.initial +
        ' initial lines · ' + p.rolls + ' rolls</div>' + p.lines.map(line => {
          const cls = line.key === 'SpeedDelta' ? 'spd' : line.counted ? '' : 'filler';
          return '<div class="gear-row ' + cls + '"><span>' + gearText(line.name) + ' ×' + line.count +
            '<small>' + line.values.map(gearText).join(' + ') + '</small></span><span>' +
            gearText(line.text) + '</span></div>';
        }).join('') + '</article>').join('') + '</div>';
    pane.appendChild(details);
  });
}

async function previewGear() {
  const button = document.getElementById('preview-gear');
  const pane = document.getElementById('preview-pieces');
  const payload = JSON.stringify(collectPayload());
  button.disabled = true;
  try {
    const response = await fetch('/api/relics', {method:'POST', headers:{'Content-Type':'application/json'}, body:payload});
    const data = await response.json();
    if (data.error) throw new Error(data.error);
    if (JSON.stringify(collectPayload()) === payload) renderGear('preview-pieces', data.relic_builds, true);
  } catch (err) {
    pane.textContent = err.message;
  } finally {
    button.disabled = false;
  }
}

function collectPayload() {
  const mode = document.getElementById('speed_mode').value;
  const units = [];
  for (let i = 0; i < 4; i++) {
    const isAuto = mode === 'auto_all' || (mode === 'custom' && (document.getElementById(`auto-spd-${i}`).checked || document.getElementById(`spd-${i}`).value.trim() === ''));
    const rawSpd = document.getElementById(`spd-${i}`).value.trim();
    units.push({
      char_id: document.getElementById(`char-${i}`).value,
      eidolon: parseInt(document.getElementById(`eid-${i}`).value, 10),
      cone_id: document.getElementById(`cone-${i}`).value,
      superimposition: parseInt(document.getElementById(`sup-${i}`).value, 10),
      cavern_id: document.getElementById(`cav-${i}`).value,
      planar_id: document.getElementById(`pln-${i}`).value,
      auto_spd: isAuto,
      spd_target: isAuto ? Number(document.getElementById(`goal-${i}`).value ||
        document.getElementById(`spd-${i}`).dataset.saved) || null : null,
      relic_mains: Object.fromEntries(['feet', 'body', 'sphere', 'rope'].map(piece =>
        [piece, document.getElementById(`main-${piece}-${i}`).value])),
      spd: isAuto ? null : parseFloat(rawSpd),
      cr: parseFloat(document.getElementById(`cr-${i}`).value),
      cd: parseFloat(document.getElementById(`cd-${i}`).value),
      atk: parseFloat(document.getElementById(`atk-${i}`).value),
      hp: parseFloat(document.getElementById(`hp-${i}`).value),
      defense: parseFloat(document.getElementById(`def-${i}`).value),
      dmg_bonus: parseFloat(document.getElementById(`dmg-${i}`).value),
      err: parseFloat(document.getElementById(`err-${i}`).value),
      use_tech: document.getElementById(`tech-${i}`).checked,
    });
  }
  const enterRadio = document.querySelector('input[name="tech_starter"]:checked');
  const techStarter = enterRadio ? parseInt(enterRadio.value, 10) : 0;
  const topKMode = document.getElementById('top_k_mode').value;
  const topK = topKMode === 'custom'
    ? Math.max(1, Math.min(200, parseInt(document.getElementById('top_k_custom').value, 10) || 5))
    : parseInt(topKMode, 10);
  return {
    encounter: document.getElementById('encounter').value,
    as_buff: document.getElementById('as_buff').value,
    global_aha: document.getElementById('global_aha').checked,
    global_aha_base_spd: Number(document.getElementById('global_aha_base_spd').value),
    global_sw: document.getElementById('global_sw').checked,
    global_castorice: document.getElementById('global_castorice').checked,
    tech_starter: techStarter,
    speed_mode: mode,
    optimize_speeds: mode !== 'fixed',
    beam_width: parseInt(document.getElementById('beam_width').value, 10),
    verify_seeds: parseInt(document.getElementById('verify_seeds').value, 10),
    top_k: topK,
    max_subs: parseFloat(document.getElementById('max_subs').value),
    initial_substats: Number(document.getElementById('initial_substats').value),
    substat_tier: Number(document.getElementById('substat_tier').value),
    speed_tier: Number(document.getElementById('speed_tier').value),
    search_mode: document.getElementById('search_mode').value,
    timing: document.getElementById('timing').value,
    seed_start: parseInt(document.getElementById('seed_start').value, 10) || 0,
    plan_seeds: parseInt(document.getElementById('plan_seeds').value, 10) || 32,
    proof_seeds: parseInt(document.getElementById('proof_seeds').value, 10) || 4,
    proof_time: parseFloat(document.getElementById('proof_time').value) || 60,
    units,
  };
}

function appendLog(line) {
  const el = document.getElementById('log');
  el.textContent += '\n' + line;
  el.scrollTop = el.scrollHeight;
}

let allRotations = [];
let currentRotations = [];
let rngFilters = [];
let activeRotIdx = 0;
let displayK = 0;            // how many clears to list (0 = all)
let resultJobId = null;      // job whose final rotations can be replayed on another seed
const replayCache = {};
let activeJobId = null;
let swTimer = null;
let swStartMs = 0;
let swPausedAt = null;   // performance.now() when paused, else null
let searchPaused = false;

function formatElapsed(ms) {
  const s = ms / 1000;
  const mins = Math.floor(s / 60);
  const rem = (s - mins * 60).toFixed(1).padStart(4, '0');
  return mins > 0 ? `${String(mins).padStart(2, '0')}:${rem}` : `${rem}s`;
}

function startStopwatch() {
  swStartMs = performance.now();
  const dot = document.getElementById('sw-dot');
  const txt = document.getElementById('sw-time');
  const btn = document.getElementById('run-btn');
  dot.classList.add('live');
  txt.textContent = 'Running 00.0s';
  btn.innerHTML = 'Running 00.0s...';
  clearInterval(swTimer);
  swPausedAt = null;
  swTimer = setInterval(() => {
    if (swPausedAt !== null) return;
    const f = formatElapsed(performance.now() - swStartMs);
    txt.textContent = `Running ${f}`;
    btn.innerHTML = `Running ${f}...`;
  }, 100);
}

// Paused time is left out of the stopwatch, as it is on the server.
function pauseStopwatch() {
  if (swPausedAt !== null) return;
  swPausedAt = performance.now();
  const f = formatElapsed(swPausedAt - swStartMs);
  document.getElementById('sw-dot').classList.remove('live');
  document.getElementById('sw-time').textContent = `Paused ${f}`;
  document.getElementById('run-btn').innerHTML = `Paused ${f}`;
}

function resumeStopwatch() {
  if (swPausedAt === null) return;
  swStartMs += performance.now() - swPausedAt;
  swPausedAt = null;
  document.getElementById('sw-dot').classList.add('live');
}

function stopStopwatch(finalLabel) {
  clearInterval(swTimer);
  swTimer = null;
  const f = formatElapsed((swPausedAt !== null ? swPausedAt : performance.now()) - swStartMs);
  swPausedAt = null;
  document.getElementById('sw-dot').classList.remove('live');
  document.getElementById('sw-time').textContent = `${finalLabel} (${f})`;
  document.getElementById('tick-line').textContent = '';
  document.getElementById('run-btn').innerHTML = 'Run search <span class="kbd">Enter</span>';
}

// The ordinary log describes resolved actions, as in the original website.
// The input view describes the timing of button presses, even if a queued
// Ultimate plays later. The unabridged event stream remains available.
function visibleReplay(steps, inputs, debug) {
  if (debug) return steps;
  const shown = [];
  for (const row of steps) {
    if (/^Loading|\[DIVERGENCE\]|\[VICTORY\]|=== PHASE/.test(row)) {
      shown.push(row);
      continue;
    }
    if (inputs) {
      const m = row.match(/^(\[AV [^\]]+\] )\[INPUT \d+\] P\d+ · (.*)$/);
      if (!m || m[2].startsWith('Hold Ultimates')) continue;
      const isUlt = /\bUlt\b/.test(m[2]);
      let move = m[2].replace(/\bUlt\b/, '').replace(/  +/g, ' ')
        .replace(/\b(Basic|Skill|Eba)\b/, x => x.toUpperCase())
        .replace(/ \(start of ([^()]*)'s turn \(before action\)\)$/, isUlt ? ' (before $1 acts)' : ' (regular turn)')
        .replace(/ \(start of [^()]*'s pearl extra turn\)$/, ' (Pearl extra turn)')
        .replace(/ \(after [^()]*'s action \(between turns\)\)$/, ' (between turns)')
        .replace('input before e1 request', 'queue before Evanescia E1')
        .replace('input before instant request', 'queue before Aha Instant')
        .replace('input before pearl request', 'queue before Pearl extra turn')
        .replace('input before pommy request', 'queue before Pommy')
        .replace('after e1)', 'after Evanescia E1)')
        .replace('after pommy)', 'after Pommy)')
        .replace('after instant)', 'after Aha Instant)');
      shown.push(m[1] + (isUlt ? '[ULT] ' : '[TURN] ') + move.trim());
      continue;
    }
    if (/\[(RNG|QUEUE|START|END|INPUT(?: \d+)?)\]/.test(row)) continue;
    if (row.includes('[AHA]') && !row.includes('Aha Instant')) continue;
    if (/\[PROC\] (Ult snapshot|Overflow refund)/.test(row)) continue;
    if (/\[ADD\] .*(field removed|Voracity|defeated by)/.test(row)) continue;
    shown.push(row);
  }
  return shown;
}

function openingData(rot, st, filtered) {
  const panel = document.getElementById('opening-data');
  const rows = filtered ? st.opening : rot.mc.opening;
  panel.hidden = !rows || Object.keys(rows).length === 0;
  if (panel.hidden) return;
  const names = rot.unit_names;
  const name = i => i >= 10 ? names[i - 10] + ' · memosprite' : names[i];
  const model = filtered ? null : rot.first_odds;
  const keys = Array.from(new Set([...Object.keys(rows), ...Object.keys(model || {})])).map(Number).sort((a,b) => a-b);
  const winners = keys.filter(i => rows[i]?.zero);
  const count = winners.reduce((n, i) => n + rows[i].zero, 0);
  const detail = count && winners.length === 1 && !filtered
    ? ` · ${name(winners[0])} took the hit in ${count}/${count} observed 0 AV wins` : '';
  document.getElementById('opening-summary').textContent = 'Opening hit and 0 AV replays' + detail;
  const head = '<th>Target</th>' + (model ? '<th>Base odds</th>' : '') +
    '<th>Hits</th><th>Clears</th><th>0 AV</th>';
  const body = keys.map(i => {
    const row = rows[i] || {trials:0, clears:0, zero:0};
    const odds = model ? '<td>' + +(100 * (model[i] || 0)).toFixed(2) + '%</td>' : '';
    return '<tr><td>' + gearText(name(i)) + '</td>' + odds +
      `<td>${row.trials}</td><td>${row.clears}</td><td>${row.zero}</td></tr>`;
  }).join('');
  const note = filtered ? 'Pinned hits change the sample.' : model ?
    'Base odds use aggro and taunt at the planning opener. Counts use fresh seeds.' :
    'Counts include the Beam verification sample.';
  const el = document.getElementById('opening-body');
  el.innerHTML = '<table><thead><tr>' + head + '</tr></thead><tbody>' + body +
    '</tbody></table><div class="sub">' + note + ' Zero observed wins can still be possible.</div>';
  if (filtered || rot.plan_seed == null || !resultJobId || !rot.mc.zero_seeds?.length) return;
  const label = document.createElement('label');
  label.append('Replay a 0 AV win');
  const select = document.createElement('select');
  select.add(new Option('Planning seed ' + rot.plan_seed, rot.plan_seed));
  for (const seed of rot.mc.zero_seeds) select.add(new Option('Fresh seed ' + seed, seed));
  select.value = String(rot.previewSeed ?? rot.plan_seed);
  select.addEventListener('change', () => {
    rot.previewSeed = Number(select.value);
    renderRotation(activeRotIdx);
  });
  label.append(select);
  el.append(label);
  if (rot.mc.zero_clears > rot.mc.zero_seeds.length) el.append(' First 100 fresh wins shown.');
}

function renderRotation(idx) {
  activeRotIdx = idx;
  const entry = currentRotations[idx];
  if (!entry) return;
  const rot = entry.rot, st = entry.st;
  const filtered = st.n !== null && st.n !== undefined;
  const planning = rot.plan_seed != null && !filtered;
  const outside = filtered ? st.example : planning || rot.mc.example_zero;
  const best = outside ? 2000 : filtered ? st.best : rot.mc.best;
  const atZero = outside || (filtered ? st.zero > 0 : rot.mc.zero_clears > 0);
  const sampleCount = filtered ? st.n : rot.mc.seed_rems.length;
  const zeroCount = filtered ? st.zero : (rot.mc.zero_clears ?? 0);
  document.getElementById('k-av10').textContent = best > 0 ? best.toFixed(1) : '—';
  document.getElementById('k-rate').textContent = filtered ? `${st.clears}/${st.n}` : `${rot.mc.clears}/${rot.mc.seed_rems.length}`;
  const median = filtered ? st.median : rot.mc.median;
  document.getElementById('k-med').textContent = median > 0 ? median : 'No clear';
  document.getElementById('k-buff').textContent = rot.as_buff.toUpperCase();
  document.getElementById('k-speeds').textContent =
    'Panel SPD: ' + rot.unit_names.map((n, i) => {
      const build = rot.relic_builds?.[i];
      const subTxt = build ? ` (${build.speed_rolls} SPD rolls · ${build.useful} useful)` : '';
      return `${n} ${rot.speeds[i]}${subTxt}`;
    }).join(' | ') + (rot.mc.wipe_rate > 0 ? `  [Wipe rate: ${rot.mc.wipe_rate}%]` : '');
  renderGear('result-pieces', rot.relic_builds);
  openingData(rot, st, filtered);
  const want = filtered ? st.seed : (rot.previewSeed ?? rot.plan_seed ?? rot.mc.sample_seed);
  const preview = planning && want !== rot.plan_seed;
  const header = planning ? `[0 AV · ${preview ? "fresh" : "planning"} seed ${want}]  ${rot.mc.clear_rate}% on fresh seeds ${rot.mc.first_seed}–${rot.mc.first_seed + rot.mc.seed_rems.length - 1} (${rot.synchronized ? "matching windows" : "exact inputs"}).`
    : `[Replay seed ${want}${filtered ? ' · hits pinned' : ''}${atZero ? ' · 0 AV used' : ''}]` +
      (atZero ? ` ${zeroCount}/${sampleCount} at 0 AV${rot.plan_seed != null ? ' on fresh seeds' : ' including planning seeds'}.` : '');
  const forced = filtered ? forcedFromFilters() : null;
  const key = `${resultJobId}:${rot.pool_idx}:${want}:${forced}`;
  let steps = rot.steps;
  if ((preview || filtered) && rot.pool_idx !== undefined && resultJobId) {
    if (replayCache[key]) steps = replayCache[key];
    else {
      steps = [`Loading the timeline for seed ${want}...`];
      fetch('/api/replay', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: resultJobId, pool_idx: rot.pool_idx, seed: want, forced }) })
        .then(r => r.json()).then(j => {
          if (!j.steps) throw new Error(j.error || 'No timeline');
          replayCache[key] = j.steps;
          if (activeRotIdx === idx && currentRotations[idx]?.rot === rot) renderRotation(idx);
        }).catch(() => {
          replayCache[key] = ['Replay unavailable. Run the search again.'];
          if (activeRotIdx === idx && currentRotations[idx]?.rot === rot) renderRotation(idx);
        });
    }
  }
  const proofHdr = rot.proof ? [`[${rot.proof.status} on seed ${rot.proof.seed}: ${rot.proof.status === 'PROVEN'
      ? `no action sequence on this seed beats ${rot.proof.best_rem} remaining AV for this build and buff`
      : `best found ${rot.proof.best_rem}` + (rot.proof.upper_limit != null ? `; nothing unexplored can beat ${rot.proof.upper_limit}` : '')}. `
      + `Win rate over all verify seeds is separate (above).]`] : [];
  const debug = document.getElementById('debug-log').checked;
  const inputs = document.getElementById('only-inputs').checked;
  const freshMiss = outside && !zeroCount;
  const label = `[Simulation · seed ${want}${filtered ? ' · hits pinned' : ''}${atZero ? ' · 0 AV' : ''}]` +
    (freshMiss ? ` Planning seed cleared · 0/${sampleCount} at 0 AV in verification.` : '');
  document.getElementById('steps').innerHTML = proofHdr.concat([debug ? header : label])
    .concat(visibleReplay(steps, inputs, debug))
    .map(s => {
      let col = 'var(--text)';
      if (s.includes('[INPUT ')) col = s.includes('Hold Ultimates') ? 'var(--muted)' : '#80ded2';
      else if (s.includes('[ULT]')) col = '#93c5fd';
      else if (s.includes('[FuA]') || s.includes('[PROC]')) col = '#c4b5fd';
      else if (s.includes('[DOWN]')) col = '#ef4444';
      else if (s.includes('[BOSS]') || s.includes('[ADD]')) col = '#fca5a5';
      else if (s.includes('[BREAK]') || s.includes('[VICTORY]') || s.includes('===')) col = '#34d399';
      else if (s.includes('[POMMY]') || s.includes('[AHA]') || s.includes('[ROBIN]') || s.includes('[DAHLIA]')) col = '#fcd34d';
      return `<div class="step-item" style="color:${col}">${gearText(s)}</div>`;
    })
    .join('');
  document.querySelectorAll('#rot-tabs .rot-tab').forEach((el, i) => {
    el.classList.toggle('active', i === idx);
  });
}

// ---- RNG Hit Filter -------------------------------------------------------------------------------
// Picking hits makes the server re-run the verify seeds with those boss/add hits pinned to the chosen
// targets (every other roll stays random), score every clear on them, and, while fewer than Top-K clear,
// keep searching with the hits pinned (each round that ends short starts the next) until K do.
const filterCache = {};      // `${jobId}|${forced}` -> {stats, extras, stopped, exhausted} or {pending: true}
let filterJobId = null;

function forcedFromFilters() {
  const names = (allRotations[0] && allRotations[0].unit_names) || [];
  return rngFilters.map(f => (f ? names.indexOf(f) : null));
}

function statsFromMc(mc, seeds) {
  const rems = mc.seed_rems.map((r, i) => [r, i + (mc.first_seed ?? 1)]).sort((a, b) => b[0] - a[0]);
  const n = rems.length, k10 = Math.max(1, Math.ceil(0.1 * n)), av10 = rems[k10 - 1][0];
  return { n, av10, best: rems[0][0], median: rems[Math.floor(n / 2)][0], clears: rems.filter(r => r[0] > 0).length,
           seed: mc.sample_seed ?? rems[0][1], reached: mc.hits_reached, zero: mc.zero_clears ?? 0,
           example: mc.example_zero === true, opening: mc.opening };
}

function startFilterJob(key, forced) {
  filterCache[key] = { pending: true };
  const need = displayK || allRotations.length;
  const tabsEl = document.getElementById('rot-tabs');
  const note = document.getElementById('rng-note');
  tabsEl.innerHTML = '';
  document.getElementById('steps').innerHTML = '';
  document.getElementById('opening-data').hidden = true;
  note.innerHTML = `<span id="filter-msg">Making seeds with this hit order...</span> <button class="stop-btn" id="filter-stop" style="display:inline-flex;padding:4px 10px;font-size:12px;">Stop</button>`;
  document.getElementById('filter-stop').addEventListener('click', () => {
    if (filterJobId) fetch('/api/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ job_id: filterJobId }) });
  });
  (async () => {
    try {
      const resp = await fetch('/api/filter', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: resultJobId, forced, need }) });
      const reader = resp.body.getReader(); const dec = new TextDecoder(); let buf = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const parts = buf.split('\n\n'); buf = parts.pop();
        for (const part of parts) {
          if (!part.startsWith('data: ')) continue;
          const ev = JSON.parse(part.slice(6));
          const cur = rngFilterKey() === key;
          if (ev.type === 'job') filterJobId = ev.job_id;
          else if (ev.type === 'tick') { const m = document.getElementById('filter-msg'); if (cur && m) m.textContent = `[${ev.elapsed}s] ${ev.msg}`; }
          else if (ev.type === 'error') { delete filterCache[key]; if (cur) note.textContent = 'Filter error: ' + ev.msg; }
          else if (ev.type === 'filter_done') {
            if (!ev.stats) { delete filterCache[key]; if (cur) { note.textContent = 'Stopped before any clear was scored on this hit order. Change the filter to try again.'; } continue; }
            const extras = ev.new_rotations.map((r, i) => Object.assign(r, { mc: ev.stats[r.pool_idx], rank: `F${i + 1}`, found_for_filter: true }));
            filterCache[key] = { stats: ev.stats, extras, stopped: ev.stopped, exhausted: ev.exhausted, elapsed: ev.elapsed };
            if (cur) applyRngFilters();
          }
        }
      }
    } catch (err) { delete filterCache[key]; note.textContent = 'Filter request error: ' + err; }
    filterJobId = null;
  })();
}

function rngFilterKey() { return `${resultJobId}|${forcedFromFilters().join(',')}`; }

function applyRngFilters() {
  const active = rngFilters.some(f => f);
  const tabsEl = document.getElementById('rot-tabs');
  const note = document.getElementById('rng-note');
  let list;
  if (!active || !resultJobId) {
    if (note) note.textContent = active ? 'The hit filter works on the final results; wait for the search to finish.' : '';
    list = allRotations.map(rot => ({ rot, st: { n: null } }));
  } else {
    const key = rngFilterKey();
    const fc = filterCache[key];
    if (!fc) { startFilterJob(key, forcedFromFilters()); return; }
    if (fc.pending) return;
    list = allRotations.concat(fc.extras).map(rot => ({ rot, st: statsFromMc(fc.stats[rot.pool_idx]) }));
    list.sort((a, b) => (b.st.zero - a.st.zero) || (Number(b.st.example) - Number(a.st.example))
      || (b.st.av10 - a.st.av10) || (b.st.clears - a.st.clears) || (b.st.median - a.st.median));
    list = list.filter(x => x.st.clears > 0 || x.st.example);
    const need = displayK || allRotations.length;
    const pinned = forcedFromFilters().map((h, k) => h === null ? null : k).filter(k => k !== null);
    const lastPin = Math.max(...pinned) + 1;
    note.textContent = `Every one of the ${fc.stats.length ? statsFromMc(fc.stats[0]).n : 0} verify seeds was re-run with ` +
      `${pinned.map(k => `hit #${k + 1} on ${rngFilters[k]}`).join(', ')}; ranked on those seeds.` +
      (fc.extras.length ? ` The pinned search found ${fc.extras.length} additional routes.` : '') +
      (list.length < need ? (fc.stopped ? ` Stopped with ${list.length}/${need}.` : fc.exhausted ? ` Only ${list.length}/${need}: ${5} search rounds in a row found no new clear, so the remaining routes are unresolved.` : '') : '');
  }
  if (displayK > 0) list = list.slice(0, displayK);
  currentRotations = list;
  if (!list.length) {
    tabsEl.innerHTML = '<span class="sub">No clear in this sample.</span>';
    for (const id of ['k-av10','k-rate','k-med','k-buff','k-speeds']) document.getElementById(id).textContent = '—';
    renderGear('result-pieces');
    document.getElementById('opening-data').hidden = true;
    document.getElementById('steps').innerHTML = '';
    return;
  }
  const keepIdx = Math.min(activeRotIdx, list.length - 1);
  tabsEl.innerHTML = list
    .map(({ rot, st }, i) => {
      const subTag = rot.max_unit_subs ? ` · up to ${rot.max_unit_subs} useful rolls` : '';
      const dimTag = rot.dim_name ? ` · Dim:${rot.dim_name.split(' ')[0]}` : '';
      let core;
      const zero = st.n === null ? rot.mc.zero_clears : st.zero;
      if (zero || (st.n === null ? rot.plan_seed != null || rot.mc.example_zero : st.example)) {
        core = `0 AV used · 2000 remaining (${zero || 0}/${st.n ?? rot.mc.seed_rems.length} at 0 AV${rot.plan_seed != null ? ' on fresh seeds' : ''}`;
      } else if (st.n === null) core = `${rot.mc.best} remaining (${rot.mc.clears}/${rot.mc.seed_rems.length} clear`;
      else core = `${st.best} remaining (clears ${st.clears}/${st.n}` +
        (st.reached < st.n ? ` · pinned hit reached in ${st.reached}/${st.n}` : '');
      const pf = rot.proof ? ` · ${rot.proof.status === 'PROVEN' ? 'PROVEN best' : rot.proof.status} on seed ${rot.proof.seed}` : '';
      return `<button class="rot-tab${i === keepIdx ? ' active' : ''}" data-ridx="${i}">#${i+1}: ${core}${subTag}${dimTag} · ${rot.as_buff.toUpperCase()}${pf})</button>`;
    })
    .join('');
  tabsEl.querySelectorAll('.rot-tab').forEach(b => {
    b.addEventListener('click', () => renderRotation(parseInt(b.dataset.ridx, 10)));
  });
  renderRotation(Math.max(0, keepIdx));
}

function renderLeaderboard(rots, isLive) {
  allRotations = rots;
  const bar = document.getElementById('rng-bar');
  const maxHits = Math.min(4, Math.max(0, ...rots.map(r => Math.max((r.hit_targets || []).length,
    ...((r.mc && r.mc.seed_hits) || [[]]).map(h => h.length)))));
  const uNames = (rots[0] && rots[0].unit_names) ? rots[0].unit_names : [];
  if (maxHits > 0 && (rots.length > 1 || !isLive)) {
    bar.style.display = 'flex';
    while (rngFilters.length < maxHits) rngFilters.push('');
    bar.innerHTML = '<span style="color:var(--text);font-weight:600;">RNG Hit Filter:</span>' +
      Array.from({ length: maxHits }, (_, k) => {
        const opts = ['<option value="">Any</option>']
          .concat(uNames.map(n => `<option value="${n}"${rngFilters[k] === n ? ' selected' : ''}>${n}</option>`))
          .join('');
        return `<label>Hit #${k + 1}: <select data-hit-idx="${k}">${opts}</select></label>`;
      }).join('');
    bar.querySelectorAll('select[data-hit-idx]').forEach(sel => {
      sel.addEventListener('change', () => {
        rngFilters[parseInt(sel.dataset.hitIdx, 10)] = sel.value;
        activeRotIdx = 0;
        applyRngFilters();
      });
    });
  } else {
    bar.style.display = 'none';
    bar.innerHTML = '';
    rngFilters = [];
  }
  applyRngFilters();
}

async function togglePause() {
  if (!running || !activeJobId) return;
  const pbtn = document.getElementById('pause-btn');
  const wantPause = !searchPaused;
  pbtn.disabled = true;
  pbtn.textContent = wantPause ? 'Pausing...' : 'Resuming...';
  try {
    await fetch(wantPause ? '/api/pause' : '/api/resume', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_id: activeJobId }),
    });
  } catch (_) {
    pbtn.disabled = false;
    pbtn.textContent = searchPaused ? 'Resume' : 'Pause';
  }
}

function setPausedUI(paused) {
  searchPaused = paused;
  const pbtn = document.getElementById('pause-btn');
  pbtn.disabled = false;
  pbtn.textContent = paused ? 'Resume' : 'Pause';
  pbtn.classList.toggle('resume', paused);
  if (paused) pauseStopwatch(); else resumeStopwatch();
}

async function stopSearch() {
  if (!running || !activeJobId) return;
  const sbtn = document.getElementById('stop-btn');
  sbtn.disabled = true;
  sbtn.textContent = 'Stopping...';
  document.getElementById('pause-btn').disabled = true;
  try {
    await fetch('/api/stop', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_id: activeJobId }),
    });
  } catch (_) {}
}

async function runSearch() {
  if (running) return;
  running = true;
  activeJobId = null;
  activeRotIdx = 0;
  const btn = document.getElementById('run-btn');
  const sbtn = document.getElementById('stop-btn');
  btn.disabled = true;
  sbtn.style.display = 'inline-flex';
  sbtn.disabled = false;
  sbtn.textContent = 'Stop';
  const pbtn = document.getElementById('pause-btn');
  pbtn.style.display = 'inline-flex';
  pbtn.disabled = false;
  pbtn.textContent = 'Pause';
  pbtn.classList.remove('resume');
  searchPaused = false;
  startStopwatch();
  document.getElementById('log').textContent = 'Starting search...';
  document.getElementById('tick-line').textContent = 'Initializing simulator...';
  for (const id of ['k-av10','k-rate','k-med','k-buff','k-speeds']) document.getElementById(id).textContent = '—';
  renderGear('result-pieces');
  document.getElementById('opening-data').hidden = true;
  document.getElementById('opening-data').open = false;
  document.getElementById('rng-note').textContent = '';
  document.getElementById('steps').innerHTML = '';
  document.getElementById('rot-tabs').innerHTML = '';
  document.getElementById('rng-bar').style.display = 'none';
  allRotations = [];
  currentRotations = [];
  rngFilters = [];
  let finalStatus = 'Done';

  try {
    const resp = await fetch('/api/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(collectPayload()),
    });
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split('\n\n');
      buf = parts.pop();
      for (const chunk of parts) {
        const line = chunk.trim();
        if (!line.startsWith('data: ')) continue;
        const ev = JSON.parse(line.slice(6));
        if (ev.type === 'job') {
          activeJobId = ev.job_id;
          displayK = 0;
          resultJobId = null;
        } else if (ev.type === 'status') {
          appendLog(ev.msg);
          document.getElementById('tick-line').textContent = ev.msg;
        } else if (ev.type === 'paused') {
          setPausedUI(true);
          appendLog(`[${ev.elapsed}s] Paused. Press Resume to continue, or Stop to finish with the clears found so far.`);
          document.getElementById('tick-line').textContent = `[${ev.elapsed}s] Paused`;
        } else if (ev.type === 'resumed') {
          setPausedUI(false);
          appendLog(`[${ev.elapsed}s] Resumed.`);
          document.getElementById('tick-line').textContent = `[${ev.elapsed}s] Resumed`;
        } else if (ev.type === 'tick') {
          document.getElementById('tick-line').textContent = `[${ev.elapsed}s] ${ev.msg}`;
        } else if (ev.type === 'leaderboard') {
          if (ev.rotations && ev.rotations.length) {
            renderLeaderboard(ev.rotations, true);
          }
        } else if (ev.type === 'candidate') {
          appendLog(`[${ev.elapsed}s] ${ev.buff.toUpperCase()} SPD=${JSON.stringify(ev.speeds)} => >=10% AV: ${ev.mc.av10} (rate ${ev.mc.rate10}%, med ${ev.mc.median})`);
        } else if (ev.type === 'done') {
          const r = ev.result;
          if (!r.cleared) {
            appendLog(`Finished in ${r.elapsed}s: ${r.message || 'No clear found.'}`);
            document.getElementById('k-av10').textContent = r.status === 'INCOMPLETE' ? 'Unresolved' : 'No clear';
          } else {
            const rots = (r.rotations && r.rotations.length) ? r.rotations : [{
              rank: 1, as_buff: r.as_buff, speeds: r.speeds, unit_names: r.unit_names, mc: r.mc, steps: r.steps
            }];
            appendLog(r.plan_seed != null
              ? `Found 0 AV in ${r.elapsed}s on seed ${r.plan_seed}. Fresh seeds cleared ${r.mc.clears}/${r.verify_seeds} (${r.mc.clear_rate}%).`
              : `Done in ${r.elapsed}s. Found ${rots.length} distinct routes. The top route cleared ${r.mc.clears}/${r.verify_seeds} seeds, including ${r.mc.zero_clears} at 0 AV. Planning seeds count in Beam.`);
            (r.proofs || []).forEach(p => appendLog(`Proof seed ${p.seed}: ${p.status}` +
              (p.best_rem != null ? ` ${p.best_rem}` : '') + (p.status === 'INCOMPLETE' && p.upper_limit != null ? ` (nothing unexplored can beat ${p.upper_limit})` : '') +
              ` [beam had ${p.beam_best}]`));
            activeRotIdx = 0;
            displayK = r.display_k || 0;
            resultJobId = activeJobId;
            renderLeaderboard(rots, false);
            if (rots.length > displayK && displayK > 0) appendLog(`Showing the top ${displayK}; ${rots.length - displayK} more are kept so the RNG Hit Filter can still list ${displayK}.`);
          }
        } else if (ev.type === 'error') {
          appendLog('ERROR: ' + ev.msg);
          finalStatus = 'Error';
        }
      }
    }
  } catch (err) {
    appendLog('Request error: ' + err);
    finalStatus = 'Disconnected';
  } finally {
    running = false;
    activeJobId = null;
    btn.disabled = false;
    document.getElementById('stop-btn').style.display = 'none';
    document.getElementById('pause-btn').style.display = 'none';
    searchPaused = false;
    stopStopwatch(finalStatus);
  }
}

async function init() {
  const resp = await fetch('/api/catalog');
  DB = await resp.json();
  document.getElementById('db-counts').textContent =
    `${DB.characters.length} Characters · ${DB.light_cones.length} Light Cones · ${DB.cavern_sets.length} Cavern Sets · ${DB.planar_sets.length} Planar Sets · ${DB.encounters.length} Boss Encounter`;

  const encSel = document.getElementById('encounter');
  encSel.innerHTML = DB.encounters.map(e => `<option value="${e.id}">${e.name}</option>`).join('');
  const buffSel = document.getElementById('as_buff');
  buffSel.innerHTML = DB.encounters[0].buffs.map(b => `<option value="${b.id}">${b.name}</option>`).join('');
  const preSel = document.getElementById('preset');
  preSel.innerHTML = DB.presets.map((p, i) => `<option value="${i}">${p.name}</option>`).join('');
  preSel.addEventListener('change', () => applyPreset(parseInt(preSel.value, 10)));

  buildCards();
  preSel.value = '1';
  applyPreset(1);
  syncAllSpeedUI();
  document.getElementById('speed_mode').addEventListener('change', syncAllSpeedUI);
  document.getElementById('top_k_mode').addEventListener('change', () => {
    const isCustom = document.getElementById('top_k_mode').value === 'custom';
    document.getElementById('top_k_custom').style.display = isCustom ? 'inline-block' : 'none';
  });
  for (const id of ['only-inputs','debug-log']) {
    document.getElementById(id).addEventListener('change', () => {
      if (document.getElementById(id).checked) {
        document.getElementById(id === 'debug-log' ? 'only-inputs' : 'debug-log').checked = false;
      }
      if (currentRotations[activeRotIdx]) renderRotation(activeRotIdx);
      document.getElementById('steps').scrollTop = 0;
    });
  }
  document.getElementById('run-btn').addEventListener('click', runSearch);
  document.getElementById('preview-gear').addEventListener('click', previewGear);
  document.addEventListener('input', () => document.getElementById('preview-pieces').replaceChildren());
  document.getElementById('stop-btn').addEventListener('click', stopSearch);
  document.getElementById('pause-btn').addEventListener('click', togglePause);
  const syncMode = () => {
    const mode = document.getElementById('search_mode').value;
    const ex = mode === 'exhaustive';
    const zero = mode === 'zero';
    const speed = document.getElementById('speed_mode');
    if (zero) speed.value = 'fixed';
    speed.disabled = zero;
    const verify = document.getElementById('verify_seeds');
    verify.max = zero ? 10000 : 300;
    if (Number(verify.value) > Number(verify.max)) verify.value = verify.max;
    document.getElementById('top_k_mode').closest('label').style.display = zero ? 'none' : '';
    document.querySelectorAll('.zero-ctl').forEach(el => { el.style.display = zero ? '' : 'none'; });
    document.getElementById('zero-note').hidden = !zero;
    syncAllSpeedUI();
    document.querySelectorAll('.proof-ctl').forEach(el => { el.style.display = ex ? '' : 'none'; });
  };
  document.getElementById('search_mode').addEventListener('change', syncMode);
  const demo = document.getElementById('eva-demo');
  demo.disabled = false;
  demo.addEventListener('click', () => {
    if (running) return;
    document.getElementById('search_mode').value = 'zero';
    syncMode();
    preSel.value = '1';
    applyPreset(1);
    document.getElementById('beam_width').value = 48;
    document.getElementById('seed_start').value = 1;
    document.getElementById('plan_seeds').value = 32;
    document.getElementById('verify_seeds').value = 500;
    document.getElementById('timing').value = 'fixed';
    document.querySelector('input[name="tech_starter"][value="0"]').checked = true;
    for (let i=0; i<4; i++) document.getElementById(`tech-${i}`).checked = true;
    document.getElementById('run-btn').focus();
  });
  syncMode();
  // The root page and the earlier #zero bookmark start with the same fixed build.
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !['A','BUTTON'].includes(e.target.tagName) && !e.shiftKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      runSearch();
    }
  });
}
init();
</script>
</body>
</html>
"""


ACTIVE_JOBS: dict[str, tuple[threading.Event, threading.Event]] = {}   # job_id -> (cancel, pause)
REPLAY: dict[str, dict] = {}        # job_id -> replay data for its final rotations (last few jobs only)
def _save_cache_soon() -> None:
    # Saving can take a moment for a big cache; do it off the request thread.
    threading.Thread(target=universal_sim.save_cache, daemon=True).start()


FILTER_LOCK = threading.Lock()      # one RNG-filter scoring at a time (it uses every worker process)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # keep terminal clean

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.partition("?")[0] == "/moc":
            from moc_web import render
            try:
                body = render(self.path.partition("?")[2]).encode("utf-8")
            except ValueError:
                self.send_error(400, "Invalid replay settings")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/original":
            body = (Path(__file__).resolve().parents[1] / "docs" / "ORIGINAL_ROTATION.txt").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/reference":
            body = (Path(__file__).resolve().parents[1] / "docs" / "BV1ThsT6aE5P.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/catalog":
            body = json.dumps(roster.catalog_payload()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/relics":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size < 262144:
                    raise ValueError("Invalid build request size")
                request = json.loads(self.rfile.read(size))
                result = universal_sim.build_summary(universal_sim.units_from_payload(request))
                status = 200
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                result = {"error": str(exc)}
                status = 400
            data = json.dumps(result).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path in ("/api/stop", "/api/pause", "/api/resume"):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            job = ACTIVE_JOBS.get(body.get("job_id"))
            if job is not None:
                cancel_ev, pause_ev = job
                if self.path == "/api/stop":
                    cancel_ev.set()                  # a paused search wakes up and stops
                elif self.path == "/api/pause":
                    pause_ev.set()
                else:
                    pause_ev.clear()
            resp = json.dumps({"ok": job is not None}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)
            return
        if self.path == "/api/replay":
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            store = REPLAY.get(body.get("job_id"))
            try:
                out = {"steps": universal_sim.replay_rotation(store, int(body["pool_idx"]), int(body["seed"]),
                                                              body.get("forced"))}
            except Exception as exc:                  # unknown job, index or seed
                out = {"error": str(exc)}
            resp = json.dumps(out).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)
            return
        if self.path not in ("/api/run", "/api/filter"):
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        is_filter = self.path == "/api/filter"

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        q: queue.Queue = queue.Queue()
        job_id = uuid.uuid4().hex[:12]
        cancel_ev = threading.Event()
        pause_ev = threading.Event()                 # set = paused
        ACTIVE_JOBS[job_id] = (cancel_ev, pause_ev)
        q.put({"type": "job", "job_id": job_id})

        def filter_worker():
            # RNG Hit Filter: re-score every clear on seeds with the chosen hits pinned; search again if short.
            try:
                store = REPLAY.get(payload.get("job_id"))
                if store is None or "pool" not in store:
                    q.put({"type": "error", "msg": "That search's results are gone (server restarted?). Run it again."})
                    return
                forced = payload.get("forced") or []
                with FILTER_LOCK:
                    res = universal_sim.verify_forced_hits(
                        store, forced, int(store.get("verify_seeds", 100)), need=int(payload.get("need", 0)),
                        progress=lambda m: q.put({"type": "tick", "msg": m, "elapsed": round(time.time() - t_start, 1)}),
                        should_stop=cancel_ev.is_set)
                    new_rots = [universal_sim.rotation_info(store, i, 1, forced) for i in res["new"]]
                q.put({"type": "filter_done", "stats": res["stats"], "new_rotations": new_rots,
                       "stopped": res["stopped"], "exhausted": res.get("exhausted", False), "elapsed": round(time.time() - t_start, 1)})
            except Exception as exc:
                q.put({"type": "error", "msg": str(exc)})
            finally:
                ACTIVE_JOBS.pop(job_id, None)
                q.put(None)
                _save_cache_soon()

        def worker():
            try:
                store: dict = {}
                REPLAY[job_id] = store
                while len(REPLAY) > 8:
                    REPLAY.pop(next(iter(REPLAY)))
                res = universal_sim.run_bilevel_job(payload, progress_cb=q.put, cancel_event=cancel_ev,
                                                    pause_event=pause_ev, replay_store=store)
                if not res.get("cleared"):
                    q.put({"type": "done", "result": res})
            except Exception as exc:
                q.put({"type": "error", "msg": str(exc)})
            finally:
                ACTIVE_JOBS.pop(job_id, None)
                q.put(None)
                _save_cache_soon()

        t_start = time.time()
        threading.Thread(target=filter_worker if is_filter else worker, daemon=True).start()
        while True:
            try:
                ev = q.get(timeout=10.0)
            except queue.Empty:
                # Periodic SSE keepalive so browsers never time out a quiet search stream
                try:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    break
                continue
            if ev is None:
                break
            chunk = f"data: {json.dumps(ev)}\n\n".encode("utf-8")
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                break


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    print(universal_sim.load_cache(), flush=True)
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}"
    print(f"HSR 4.7 Bilevel Optimizer UI running at {url} (Ctrl+C to stop)", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
