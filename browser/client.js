'use strict';
// Pass the build's cache key to the worker and data loaded after the page opens.
const buildQuery = new URL(document.currentScript.src).search;
const $id = id => document.getElementById(id);
const pending = new Map();
let backend, pageReady = false, nextJob = 0, canPause = false, runtimeReady = false;
const encoder = new TextEncoder();
const jsonResult = (data, status = 200) => new Response(JSON.stringify(data),
  {status, headers:{'Content-Type':'application/json'}});
const shared = self.crossOriginIsolated && typeof SharedArrayBuffer === 'function';
function statusText(text) {
  const state = $id('engine-state');
  if (state) state.textContent = text;
}
function busy(value) {
  document.body.classList.toggle('solving', value);
  for (const id of ['quick','eva-demo','preview-gear']) {
    const el = $id(id);
    if (el) el.disabled = value;
  }
  for (const el of document.querySelectorAll('.controls, .team-grid, #global-passives, #gear-settings')) {
    el.inert = value;
  }
}
function showFailure(err) {
  const msg = String(err?.message || err);
  statusText('Solver unavailable');
  const note = $id('notice');
  if (note) {
    note.hidden = false;
    note.textContent = 'The browser solver could not start. ' + msg + ' Try reloading or use the Python version linked on GitHub.';
  }
  if ($id('retry')) {
    $id('retry').hidden = false;
    $id('retry').onclick = () => location.reload();
  }
  if ($id('run-btn')) $id('run-btn').disabled = true;
  if ($id('quick')) $id('quick').disabled = true;
}
function endJob(job, msg, error) {
  if (!pending.has(job.id)) return;
  pending.delete(job.id);
  if (job.timeout) clearTimeout(job.timeout);
  if (job.stream) {
    if (error) job.send({type:'error', msg:error});
    job.stream.close();
  } else if (error) {
    job.respond(jsonResult({error}, 400));
  } else {
    job.respond(new Response(msg || '{}', {headers:{'Content-Type':'application/json'}}));
  }
  if (job.op === 'run') {
    busy(false);
    if ($id('results') && document.visibilityState === 'visible') {
      const target = $id('steps').children.length ? $id('steps').closest('.panel') : $id('results');
      target.scrollIntoView({block:'start',behavior:'instant'});
    }
  }
}
function resetWorker(message, failed) {
  backend?.terminate();
  backend = null;
  runtimeReady = false;
  for (const job of [...pending.values()]) endJob(job, null, message);
  if (failed) showFailure(message);
  else statusText('Loads on demand');
}
function bootWorker() {
  if (backend) return;
  statusText('Loading solver…');
  const worker = new Worker(new URL('solver-worker.js' + buildQuery, document.baseURI));
  backend = worker;
  const limit = setTimeout(() => {
    if (!runtimeReady && worker === backend) resetWorker('The runtime download timed out. Check your connection and retry.', true);
  }, 90000);
  worker.onerror = e => {
    if (backend === worker) resetWorker(e.message || 'WebAssembly is unavailable in this browser.', true);
  };
  worker.onmessage = ({data}) => {
    if (worker !== backend) return;
    if (data.type === 'ready') {
      clearTimeout(limit);
      runtimeReady = true;
      canPause = shared || data.pause;
      document.body.classList.toggle('no-pause', !canPause);
      statusText('Runs in this browser');
      if ($id('retry')) $id('retry').hidden = true;
      if ($id('notice')) $id('notice').hidden = true;
      if (pageReady && !running) {
        $id('run-btn').disabled = false;
        $id('quick').disabled = false;
      }
      return;
    }
    if (data.type === 'fatal') return resetWorker(data.msg, true);
    const job = pending.get(data.id);
    if (!job) return;
    if (data.type === 'event') {
      const evt = JSON.parse(data.json);
      if (evt.type === 'paused' || evt.type === 'resumed') clearTimeout(job.timeout);
      job.send(evt);
      return;
    }
    endJob(job, data.json, data.type === 'error' ? data.msg : '');
  };
  worker.postMessage({op:'init'});
}
function stopFallback(job) {
  if (!pending.has(job.id)) return;
  if (job.op === 'run') {
    job.send({type:'done', result:{cleared:false, status:'INCOMPLETE',
      elapsed: Math.round((performance.now() - job.start)/100)/10, message:'Search stopped. The result is unresolved.'}});
  } else {
    job.send({type:'filter_done', stats:null, stopped:true});
  }
  endJob(job);
  resetWorker('The previous search was stopped. Run it again to refresh its replay.', false);
  bootWorker();
}
function controlJob(job, signal) {
  if (job.flags) {
    Atomics.store(job.flags, 0, signal);
    Atomics.notify(job.flags, 0);
  } else {
    backend.postMessage({op:'signal', id:job.id, signal});
  }
  if (signal === 1) {
    if (!runtimeReady || !canPause) return stopFallback(job);
    // A long operation may stay inside a single call, without checkpoints.
    job.timeout = setTimeout(() => stopFallback(job), 4000);
  }
}
async function solverRequest(url, options = {}) {
  const op = url.replace('/api/', '');
  if (op === 'catalog') {
    const res = await fetch('catalog.json' + buildQuery);
    if (!res.ok) throw new Error('Could not load the 4.7 catalog.');
    return res;
  }
  if (['stop','pause','resume'].includes(op)) {
    const job = pending.get(JSON.parse(options.body).job_id);
    if (job) controlJob(job, {stop:1,pause:2,resume:0}[op]);
    return jsonResult({ok:!!job});
  }
  bootWorker();
  const id = 'task-' + (++nextJob);
  const flags = shared ? new Int32Array(new SharedArrayBuffer(4)) : null;
  const job = {id, op, flags, start:performance.now()};
  pending.set(id, job);
  let result;
  if (op === 'run' || op === 'filter') {
    const stream = new ReadableStream({start(controller) {job.stream = controller;}});
    job.send = event => job.stream.enqueue(encoder.encode('data: ' + JSON.stringify(event) + '\n\n'));
    job.send({type:'job', job_id:id});
    if (op === 'run') {
      busy(true);
      job.send({type:'status', msg: runtimeReady ? 'Starting a new search on this device.' : 'Loading Python and the 4.7 solver…'});
      requestAnimationFrame(() => $id('results').scrollIntoView({block:'start', behavior:'instant'}));
    }
    result = new Response(stream, {headers:{'Content-Type':'text/event-stream'}});
  } else {
    result = new Promise(resolve => { job.respond = resolve; });
  }
  backend.postMessage({op, id, flags, body:options.body || '{}'});
  return result;
}

function paintSlot(i) {
  const info = DB.characters.find(c => c.id === $id('char-'+i).value);
  if (!info) return;
  const slot = $id('slot-'+i);
  slot.querySelector('img').src = 'icons/' + info.id + '.png';
  slot.querySelector('strong').textContent = info.name;
  slot.querySelector('small').textContent = 'Slot ' + (i+1) + ' · ' + info.element + ' / ' + info.path;
  slot.title = info.name;
}
function arrangeTeam() {
  const labels = {char:'Character',cone:'Light Cone',eid:'Eidolon',sup:'Superimposition',cav:'Relic set',pln:'Planar set',
    spd:'Speed',cr:'CRIT Rate',cd:'CRIT DMG',atk:'ATK',hp:'HP',def:'DEF',dmg:'DMG bonus',err:'Energy Regeneration Rate'};
  for (let i = 0; i < 4; i++) {
    const card = document.querySelectorAll('.card')[i];
    const title = card.querySelector('.slot-title');
    title.id = 'slot-' + i;
    title.innerHTML = '<img alt="" width="48" height="48"><span><strong></strong><small></small></span>';
    for (const [prefix, label] of Object.entries(labels)) {
      $id(prefix+'-'+i).setAttribute('aria-label', 'Slot '+(i+1)+' '+label);
    }
    card.querySelectorAll('.filter-inp').forEach(el => el.setAttribute('aria-label','Slot '+(i+1)+' '+el.placeholder));
    card.querySelectorAll('.field select').forEach(el => {
      el.title = el.selectedOptions[0]?.textContent || '';
      el.addEventListener('change', () => { el.title = el.selectedOptions[0]?.textContent || ''; });
    });
    paintSlot(i);
  }
}
function refreshCards() {
  for (let i=0; i<4; i++) paintSlot(i);
  document.querySelectorAll('.card select,.controls select').forEach(el => {
    el.title = el.selectedOptions[0]?.textContent || '';
  });
}
function setupPage() {
  const controls = document.querySelector('.controls');
  const box = $id('search-buttons');
  for (const name of ['run-btn','pause-btn','stop-btn']) box.append($id(name));
  const label = id => $id(id).closest('label.ctl');
  label('encounter').hidden = DB.encounters.length === 1;
  for (const id of ['preset','as_buff','search_mode','speed_mode']) {
    controls.append(label(id));
    label(id).classList.add('primary');
  }
  const more = document.createElement('details');
  more.className = 'advanced';
  more.innerHTML = '<summary>Search settings <span id="settings-info"></span></summary><div class="advanced-fields"></div>';
  for (const el of [...controls.children]) {
    if (!el.classList.contains('primary') && !el.hidden) more.lastChild.append(el);
  }
  controls.append(more);
  const refreshSummary = () => {
    const zero = $id('search_mode').value === 'zero';
    $id('settings-info').textContent = (zero ? 'First seed '+$id('seed_start').value+' · ' : '') +
      'Width '+$id('beam_width').value+' · '+$id('verify_seeds').value+' verification seeds';
  };
  controls.addEventListener('input', refreshSummary);
  controls.addEventListener('change', () => {refreshSummary();refreshCards();});
  $id('db-counts').textContent = DB.characters.filter(c=>c.full_kit).length + ' modeled kits · ' +
    DB.light_cones.length + ' Light Cones · ' + (DB.cavern_sets.length + DB.planar_sets.length) + ' sets';
  arrangeTeam();
  $id('team-grid').addEventListener('change', refreshCards);
  $id('team-grid').addEventListener('input', e => { if (e.target.matches('.filter-inp')) refreshCards(); });
  $id('eva-demo').addEventListener('click', () => {
    if (running) return;
    refreshCards();
    refreshSummary();
    if (document.activeElement === $id('run-btn')) window.scrollTo({top:0,behavior:'instant'});
  });
  $id('quick').addEventListener('click', () => {
    if (running) return;
    $id('eva-demo').click();
    $id('seed_start').value = '21';
    $id('plan_seeds').value = '12';
    refreshSummary();
    runSearch();
  });
  $id('retry').onclick = () => location.reload();
  refreshSummary();
  refreshCards();
  pageReady = true;
  $id('run-btn').disabled = false;
  $id('quick').disabled = false;
  statusText('Runs in your browser');
}
