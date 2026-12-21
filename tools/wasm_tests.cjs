// Compile Rust's unit and integration test programs for the same import-free
// Wasm target as the site. No browser, native test executable or WASI required.
// Usage: node tools/wasm_tests.cjs [--offline] [--check-harness] [path/to/Cargo.toml]
// Without a path, run the entire deployment workspace with its pinned lockfile.
"use strict";

const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const args = process.argv.slice(2);
const offline = args.includes("--offline");
const checkHarness = args.includes("--check-harness");
const files = args.filter(arg => !["--offline", "--check-harness"].includes(arg));
if (files.length > 1) throw new Error("Supply a single crate manifest");
const manifest = files.length
  ? path.resolve(files[0])
  : path.resolve(__dirname, "../solver/engine/Cargo.toml");
const result = spawnSync("cargo", [
  "test", "--manifest-path", manifest, "--target", "wasm32-unknown-unknown",
  ...(!files.length ? ["--workspace", "--locked"] : []),
  "--release", "--no-run", "--message-format=json", ...(offline ? ["--offline"] : []),
], { encoding: "utf8", maxBuffer: 16 * 1024 * 1024, windowsHide: true });
if (result.error) throw result.error;
if (result.stderr) process.stderr.write(result.stderr);
const programs = [];
for (const line of result.stdout.split(/\r?\n/)) {
  if (!line) continue;
  const message = JSON.parse(line);
  if (message.reason === "compiler-message" && message.message.rendered) {
    process.stderr.write(message.message.rendered);
  }
  if (message.reason === "compiler-artifact" && message.profile.test
      && message.executable?.endsWith(".wasm")) {
    programs.push([message.target.name, message.executable]);
  }
}
if (result.status !== 0) process.exit(result.status || 1);
if (!programs.length) throw new Error("Cargo produced no Wasm test programs");

function execute(name, file) {
  const module = new WebAssembly.Module(fs.readFileSync(file));
  if (WebAssembly.Module.imports(module).length !== 0) {
    throw new Error(name + " requires host imports");
  }
  // The standard test harness returns zero on success. Unwinding is disabled
  // on this target, so a failed assertion traps with the failing test name.
  const { main } = new WebAssembly.Instance(module).exports;
  return main(0, 0);
}

if (checkHarness) {
  // Keep controls in Cargo's ignored target directory. An unsupported
  // harness might return success even for an assertion that should fail.
  const dir = path.dirname(programs[0][1]);
  for (const expectation of ["pass", "fail"]) {
    const name = "wasm_control_" + expectation;
    const out = path.join(dir, name + ".wasm");
    const control = spawnSync("rustc", [
      "--test", "--edition", "2021", "--target", "wasm32-unknown-unknown",
      "--crate-name", name, "-O", "-o", out, "-",
    ], { encoding:"utf8", windowsHide:true,
      input: "#[test] fn control_assertion() { assert!(" + (expectation === "pass") + "); }" });
    if (control.error) throw control.error;
    if (control.status !== 0) throw new Error(control.stderr);
    let failed;
    try {
      failed = execute(name, out) !== 0;
    } catch (error) {
      if (!(error instanceof WebAssembly.RuntimeError)) throw error;
      failed = true;
    }
    if (failed !== (expectation === "fail")) throw new Error("Unexpected result for " + name);
  }
  console.log("Wasm harness detected both the passing and the failing assertion");
}

for (const [name, file] of programs) {
  console.log("Running " + name);
  const code = execute(name, file);
  if (code !== 0) throw new Error(name + " returned " + code);
}
console.log(programs.length + " Wasm test programs passed");
