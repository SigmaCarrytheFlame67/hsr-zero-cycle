# HSR 0-Cycle Optimizer in the browser

[Open the public site](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) · [Contribute a test, character or encounter](../contributors.md)

The website packages [the 4.7 solver](../solver/) from the current checkout. Character selection and the catalog load first. Each visitor runs Python 3.12 through Pyodide in a dedicated Web Worker when they request a search, a relic preview or a Hoolay replay. Only static assets are served. Player input and solver results stay in memory.

## Build

Use Python 3.12. From the repository root, run

```bash
python -B browser/build.py
python -m http.server 8912 --bind 127.0.0.1 --directory browser/dist
```

Open [the preview](http://127.0.0.1:8912/). A first build downloads a pinned Pyodide package from the npm registry, its license notices and character icons from StarRailRes. A subsequent build uses the local cache. Serve WebAssembly as `application/wasm` and allow same-origin workers.

Rebuild after editing the Python solver, data or browser code. A local preview includes your edits. It works with a shallow clone. Keep account exports, caches, and test fixtures outside the runtime directories.

## Release

Submit changes to `main`. The [GitHub Actions workflow](../.github/workflows/test.yml) tests the Python solver and the packaged browser engine. Only a passing push to `main` can publish `browser/dist/` to GitHub Pages. Pull requests run the checks without deploying. A failed check leaves the previous site online.

Compare [version.json](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/version.json) or the commit link in [Sources and licenses](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/credits.html) with the commit on `main`. The build uses GitHub’s commit ID to label the release and refresh cached files. A local build reports a null commit.

Use `browser/solver-worker.js` and `browser/browser_runner.py` for the browser bridge. Make changes to the combat model in [the Python solver](../solver/) so both versions use them. The project’s [contributor guide](../contributors.md) has examples.

## Checks

With Node.js 24, run `node browser/check.cjs` after building. This checks the packaged Python engine, hit filter and saved Hoolay replay without requiring a separate npm install.

- **Run search** defaults to the Evanescia fixed-speed preset and starts on seed 1. **Try seed 21** resets the same preset and begins at seed 21. Both searches end their planning range at 32 and verify on seeds 33–532. The known 0 AV route is a regression check. The search receives no video inputs.
- The shown route should have 13 wins in 500 fresh seeds, then 33 in 500 with the first hit pinned to Yao Guang. These are counts in this model, subject to the documented uncertainties.
- Choose Beam for automatic SPD equipment. Preview the six pieces for each auto slot. Switch back with **Reset preset**.
- The Hoolay page takes the same query parameters as the published Python UI, e.g. `moc.html?mode=plan186&seed=1326`. It is experimental.
- The native solver may run multiple processes. Browsers take the solver's existing single-worker branch. Long beam or exhaustive searches can take considerably longer. Browsers supporting WebAssembly JS Promise Integration or shared memory can use Pause. Stop remains available.
- A closed tab cancels its work. No run or replay is stored on a shared server. See `credits.html` for upstream resources.
