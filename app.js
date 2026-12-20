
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
  const list = filtered.some(item => !disableFn || !disableFn(item)) ? filtered : items;
  selectEl.innerHTML = optHtml(list, labelFn, disableFn);
  if (list.some(it => it.id === cur && !(disableFn && disableFn(it)))) {
    selectEl.value = cur;
  } else {
    const firstEnabled = list.find(it => !(disableFn && disableFn(it)));
    if (firstEnabled) selectEl.value = firstEnabled.id;
    if (selectEl.value !== cur) selectEl.dispatchEvent(new Event('change', {bubbles:true}));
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
          Character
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
          Light Cone <span class="sub" title="A star after the Path marks dedicated passive logic. Conditional effects still need testing.">★ passive logic</span>
          <input class="filter-inp" placeholder="Filter light cone..." data-filter="cone-${i}" />
          <select id="cone-${i}">${optHtml(DB.light_cones, coneLabel)}</select>
        </div>
        <div class="field">
          Rank
          <select id="sup-${i}">${[1,2,3,4,5].map(s => `<option value="${s}">S${s}</option>`).join('')}</select>
        </div>
      </div>
      <div class="field">
        Cavern relic set
        <select id="cav-${i}">${optHtml(DB.cavern_sets, setLabel)}</select>
      </div>
      <div class="field">
        Planar ornament set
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
  for (const el of document.querySelectorAll('.filter-inp')) {
    if (el.value) { el.value = ''; el.dispatchEvent(new Event('input')); }
  }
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
    const response = await solverRequest('/api/relics', {method:'POST', headers:{'Content-Type':'application/json'}, body:payload});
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
      solverRequest('/api/replay', { method: 'POST', headers: { 'Content-Type': 'application/json' },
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
    if (filterJobId) solverRequest('/api/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ job_id: filterJobId }) });
  });
  (async () => {
    try {
      const resp = await solverRequest('/api/filter', { method: 'POST', headers: { 'Content-Type': 'application/json' },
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
    await solverRequest(wantPause ? '/api/pause' : '/api/resume', {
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
    await solverRequest('/api/stop', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_id: activeJobId }),
    });
  } catch (_) {}
}

async function runSearch() {
  if (running || !DB || !pageReady) return;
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
    const resp = await solverRequest('/api/run', {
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
  const resp = await solverRequest('/api/catalog');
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
init().then(setupPage).catch(showFailure);
