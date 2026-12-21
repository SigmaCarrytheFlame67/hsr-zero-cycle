// Send newline-delimited JSON to the exact bytecode used in the browser.
// node tools/engine_run.cjs [path/to/hsr_engine.wasm] < requests.ndjson
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const readline = require("node:readline");
const engineClient = require("../browser/engine.js");

const target = process.env.CARGO_TARGET_DIR || path.join(__dirname, "../solver/engine/target");
const wasm = process.argv[2] || path.join(target, "wasm32-unknown-unknown/release/hsr_engine.wasm");
const run = engineClient(new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(wasm))));
const lines = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
lines.on("line", line => {
  if (line.trim()) console.log(JSON.stringify(run(JSON.parse(line))));
});
