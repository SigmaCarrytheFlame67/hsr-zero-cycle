// One deterministic job per call. Recreate views after every possible memory.grow.
"use strict";

function engineClient({exports: wasm}) {
  const encoder = new TextEncoder();
  const decoder = new TextDecoder("utf-8", {fatal: true});
  return (request) => {
    const bytes = encoder.encode(JSON.stringify(request));
    const addr = wasm.reserve(bytes.length);
    if (!addr) throw new RangeError("The request exceeds the 1 MiB input limit.");
    new Uint8Array(wasm.memory.buffer, addr, bytes.length).set(bytes);
    const len = wasm.execute();
    const ptr = wasm.output();
    return JSON.parse(decoder.decode(new Uint8Array(wasm.memory.buffer, ptr, len)));
  };
}

if (typeof module === "object") module.exports = engineClient;
