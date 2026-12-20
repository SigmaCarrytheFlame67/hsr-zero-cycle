'use strict';
// No code or file paths are supplied by page inputs. Only JSON reaches dispatch().
let py, active, signal = 0, ready;
self.hasSharedFlags = false;
self.canSuspend = false;
self.snooze = ms => new Promise(resolve => setTimeout(resolve, ms));
self.getSignal = () => active?.flags ? Atomics.load(active.flags, 0) : signal;
self.rest = ms => Atomics.wait(active.flags, 0, 2, ms);
self.sendEvent = json => postMessage({id: active.id, type: 'event', json});

async function boot() {
  const base = new URL('./runtime/', self.location.href).href;
  const files = fetch(new URL('solver.zip' + self.location.search, self.location.href)).then(r => {
    if (!r.ok) throw new Error('Cannot load the solver files. Refresh to try again.');
    return r.arrayBuffer();
  });
  importScripts(base + 'pyodide.js');
  py = await loadPyodide({indexURL: base, fullStdLib: false});
  py.unpackArchive(new Uint8Array(await files), 'zip', {extractDir: '/app'});
  py.runPython('import sys\nsys.path.insert(0, "/app/solver")\nimport browser_runner');
  try {
    self.canSuspend = !!(await py.runPythonAsync('browser_runner.probe()'));
  } catch (_) {
    self.canSuspend = false;
  }
  postMessage({type: 'ready', pause: self.canSuspend || self.crossOriginIsolated});
}

async function processJob(job) {
  try {
    await ready;
    active = job;
    self.hasSharedFlags = !!job.flags;
    signal = 0;
    py.globals.set('op', job.op);
    py.globals.set('job_id', job.id);
    py.globals.set('body', job.body);
    const json = await py.runPythonAsync('browser_runner.dispatch(op, job_id, body)');
    postMessage({type: 'end', id: job.id, json});
  } catch (e) {
    const msg = String(e?.message || e).trim().split('\n').pop();
    console.error(e);
    postMessage({type: 'error', id: job.id, msg});
  } finally {
    active = null;
    signal = 0;
  }
}

let tail = Promise.resolve();
self.onmessage = ({data}) => {
  if (data.op === 'init') {
    ready = boot();
    ready.catch(e => {
      console.error(e);
      postMessage({type: 'fatal', msg: String(e?.message || e).trim().split('\n').pop()});
    });
    return;
  }
  if (data.op === 'signal') {
    if (active?.id === data.id) signal = data.signal;
    return;
  }
  tail = tail.then(() => processJob(data));
};
