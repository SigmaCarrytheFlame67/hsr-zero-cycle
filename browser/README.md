# HSR 0-Cycle Optimizer in the browser

[Open the public site](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) · [Contribute a test, character or encounter](../contributors.md)

A static build of [the 4.7 solver](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/tree/a6609f7f8459682ac51c03db7e37b01f610e555e). Character selection and the catalog load first. Each visitor runs Python 3.12 through Pyodide in a dedicated Web Worker when they request a search, a relic preview or a Hoolay replay. Only static assets are served. Player input and solver results stay in memory.

## Build

Use Python 3.12 and Git. From the repository root on `pompom-0av`, run

```bash
python -B browser/build.py
python -m http.server 8912 --bind 127.0.0.1 --directory browser/dist
```

Open [the preview](http://127.0.0.1:8912/). A first build downloads a pinned Pyodide package from the npm registry, its license notices and character icons from StarRailRes. A subsequent build uses the local cache. Serve WebAssembly as `application/wasm` and allow same-origin workers.

The default build reproduces the published combat model from a pinned Git commit. A shallow clone may need `git fetch --unshallow` first. Run `python -B browser/build.py --working-tree` to preview local kit or encounter changes. To release a new version, pin the reviewed commit in `build.py` and update the source links. Review the contents of `browser/dist/` before publishing. Keep account exports, caches, private changes, and test fixtures outside the build.

GitHub Pages serves the root of `gh-pages`. Only the built files under `browser/dist/` belong there, including `.nojekyll`. Target `pompom-0av` for changes to the source. Maintainers publish the tested output separately.

Use `browser/solver-worker.js` and `browser/browser_runner.py` for the browser bridge. Make changes to the combat model in [the Python solver](../solver/) so both versions use them. The project’s [contributor guide](../contributors.md) has examples.

## Checks

With Node.js 24, run `node browser/check.cjs` after building. This checks the packaged Python engine, hit filter and saved Hoolay replay without requiring a separate npm install.

- **Run search** defaults to the Evanescia fixed-speed preset and starts on seed 1. **Try seed 21** resets the same preset and begins at seed 21. Both searches end their planning range at 32 and verify on seeds 33–532. The known 0 AV route is a regression check. The search receives no video inputs.
- The shown route should have 13 wins in 500 fresh seeds, then 33 in 500 with the first hit pinned to Yao Guang. These are counts in this model, subject to the documented uncertainties.
- Choose Beam for automatic SPD equipment. Preview the six pieces for each auto slot. Switch back with **Reset preset**.
- The Hoolay page takes the same query parameters as the published Python UI, e.g. `moc.html?mode=plan186&seed=1326`. It is experimental.
- The native solver may run multiple processes. Browsers take the solver's existing single-worker branch. Long beam or exhaustive searches can take considerably longer. Browsers supporting WebAssembly JS Promise Integration or shared memory can use Pause. Stop remains available.
- A closed tab cancels its work. No run or replay is stored on a shared server. See `credits.html` for upstream resources.
