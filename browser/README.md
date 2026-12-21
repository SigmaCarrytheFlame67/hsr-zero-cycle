# HSR 0-Cycle Optimizer in the browser

[Open the site](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) · [Player guide](GUIDE.md) · [Contribute](../contributors.md)

The default page runs [the Rust workspace](../solver/engine/) as WebAssembly in a local Web Worker. Each visitor gets a separate search. The host serves static files, so multiple users can search without sharing a compute queue. Closing a tab ends its work.

## Build and test

From the repository root, use stable Rust with rustup, Python 3.12 and Node.js 24.

```sh
rustup target add wasm32-unknown-unknown
cargo test --workspace --release --locked --manifest-path solver/engine/Cargo.toml
python -B browser/build.py
node browser/check-beta.cjs
node browser/check.cjs
python -m http.server 8912 --bind 127.0.0.1 --directory browser/dist
```

Open [the preview](http://127.0.0.1:8912/). The first build downloads Rust dependencies, character icons from StarRailRes and a pinned copy of Pyodide for the Advanced page and historical Hoolay replay. Only those two pages use Python. Serve WebAssembly as `application/wasm` and allow same-origin workers. Rebuild after editing sources. Keep account exports, caches and test fixtures outside the runtime directories.

## Where to make changes

- Combat, gear, individual searches and RNG replays live in [the engine](../solver/engine/CONTRACT.md). The [Python solver](../solver/) is the reference for comparisons and supports a wider experimental roster.
- [planner.js](planner.js) schedules independent searches and splits planning, ranking and fresh trial seeds. [planner-worker.js](planner-worker.js) and [engine.js](engine.js) load the engine. The Stop button terminates the worker.
- [index.html](index.html), [beta.css](beta.css), [profiles.js](profiles.js), [beta.js](beta.js), [floor.js](floor.js), [gear.js](gear.js), [results.js](results.js), [diagnostics.js](diagnostics.js) and [session.js](session.js) provide the controls and action log. The build combines the scripts and versions static resources.
- [check-beta.cjs](check-beta.cjs) tests the shipped Rust binary and search planner. [check.cjs](check.cjs) tests the Advanced page's packaged Python, first-hit filter and historical replay. That page uses [solver-worker.js](solver-worker.js) and [browser_runner.py](browser_runner.py).

## Release

The [workflow](../.github/workflows/test.yml) tests the Python solver, the Rust workspace and the packaged site. Only a passing push to `main` publishes `browser/dist/` to GitHub Pages. Pull requests run the checks without deploying. A failed check leaves the previous site online.

Compare [version.json](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/version.json) with the commit on `main`. The manifest includes the SHA-256 of the distributed Wasm. A local build reports a null commit. See [Sources and licenses](credits.html) for upstream resources.
