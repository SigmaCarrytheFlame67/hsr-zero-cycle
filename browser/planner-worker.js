"use strict";
const revision = new URL(self.location.href).search;
importScripts("engine.js"+revision, "planner.js"+revision);

async function load() {
  const response = await fetch("engine.wasm"+revision);
  if (!response.ok) throw new Error("Combat engine unavailable. Try reloading the page.");
  const module = WebAssembly.instantiateStreaming && response.headers.get("content-type")?.includes("application/wasm")
    ? await WebAssembly.instantiateStreaming(response)
    : await WebAssembly.instantiate(await response.arrayBuffer());
  return createPlanner(engineClient(module.instance), progress => self.postMessage(progress));
}
let ready;
self.onmessage = async ({data}) => {
  try {
    ready ||= load();
    const run = await ready;
    self.postMessage({type:"complete", data:run(data)});
  } catch (error) {
    ready = null;
    self.postMessage({type:"error", error:error.message || "Search interrupted."});
  }
};
