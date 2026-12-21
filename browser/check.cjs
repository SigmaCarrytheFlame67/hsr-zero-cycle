// Run after build.py. No npm dependencies, network, player export or video inputs.
const assert = require('node:assert/strict');
const {readFileSync, readdirSync} = require('node:fs');
const {join} = require('node:path');
const root = join(__dirname, 'dist');
const runtime = join(root, 'runtime');
const {loadPyodide} = require(join(runtime, 'pyodide.js'));
const reports = [];
globalThis.sendEvent = raw => {
  const event = JSON.parse(raw);
  if (['done', 'filter_done'].includes(event.type)) reports.push(event);
};
globalThis.canSuspend = globalThis.hasSharedFlags = false;
globalThis.getSignal = () => 0;

async function check() {
  const revision = JSON.parse(readFileSync(join(root, 'version.json'), 'utf8')).commit;
  assert.equal(revision, process.env.GITHUB_SHA || null, 'Unexpected source revision');
  const page = readFileSync(join(root, 'advanced.html'), 'utf8');
  assert(page.includes('/blob/main/solver/README.md'));
  if (revision) {
    assert(page.includes('client.js?v=' + revision));
    assert(readFileSync(join(root, 'credits.html'), 'utf8').includes('/commit/' + revision));
  }
  const py = await loadPyodide({indexURL: runtime + '/', fullStdLib: false});
  py.unpackArchive(new Uint8Array(readFileSync(join(root, 'solver.zip'))), 'zip', {extractDir:'/app'});
  // The deployed Python modules must match the source we just tested.
  for (const dir of ['solver', 'solver/kits']) {
    const source = join(__dirname, '..', dir);
    for (const file of readdirSync(source)) {
      if (!file.endsWith('.py') || file.startsWith('test') || file === 'web_ui.py') continue;
      const expected = readFileSync(join(source, file), 'utf8').replace(/\r\n/g, '\n');
      assert.equal(py.FS.readFile(`/app/${dir}/${file}`, {encoding:'utf8'}), expected, file);
    }
  }
  py.runPython('import sys\nsys.path.insert(0, "/app/solver")\nimport browser_runner, exhaustive');
  const invoke = async (op, data) => {
    py.globals.set('op', op);
    py.globals.set('body', JSON.stringify(data));
    const raw = await py.runPythonAsync('browser_runner.dispatch(op, "sample", body)');
    return raw ? JSON.parse(raw) : reports.pop();
  };
  const catalog = JSON.parse(readFileSync(join(root, 'catalog.json'), 'utf8'));
  const test = await invoke('run', {...catalog.presets[1], search_mode:'zero',
    beam_width:48, seed_start:21, plan_seeds:12, verify_seeds:500});
  assert.equal(test.result.plan_seed, 21);
  assert.equal(test.result.av_used, 0);
  assert.equal(test.result.verify_seeds, 500);
  assert.equal(test.result.mc.zero_clears, 13);
  const pinned = await invoke('filter', {job_id:'sample', forced:[1], need:1});
  assert.equal(pinned.stats[0].zero_clears, 33);
  const replay = await invoke('replay', {job_id:'sample', seed:21, pool_idx:0});
  assert(replay.steps.some(line => line.includes('[VICTORY]')));
  const hoolay = await invoke('moc', {query:'mode=plan186'});
  assert.match(hoolay.page, /Simulated clear/);
  assert.match(hoolay.page, /Route 186 · 50 of 50 commands/);
  assert(hoolay.page.includes('Himeko Ult unavailable (148.000/150) after 22 inputs'));
  const alternative = await invoke('moc', {query:'mode=plan186&seed=1326&elite=10'});
  assert.match(alternative.page, /Route 186 · 50 of 50 commands · roll seed 1326/);
  assert.match(alternative.page, /Simulated clear/);
  assert.match(alternative.page, /Same inputs with 15 Energy per elite · clears/);
  console.log('Browser engine OK. 0 AV, 13/500 unforced, 33/500 with Yao Guang hit, Hoolay 50/50 inputs.');
}
check().catch(error => {
  console.error(error.stack || error);
  process.exitCode = 1;
});
