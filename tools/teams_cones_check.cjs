// Exercise every featured Light Cone in the same Wasm used by the browser.
// Usage: node tools/teams_cones_check.cjs [path/to/hsr_engine.wasm]
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const client = require("../browser/engine.js");
const parties = require("../solver/engine/teams/data.json");
const planner = require("../solver/engine/relics/data.json");
const target = process.env.CARGO_TARGET_DIR || path.resolve(__dirname, "../solver/engine/target");
const file = process.argv[2] || path.join(target, "wasm32-unknown-unknown/release/hsr_engine.wasm");
const run = client(new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(file))));
const catalog = run({op:"cones", team:"silver-wolf", stage:"pompom"});
assert.deepEqual(catalog, require("../solver/engine/teams/cones.json"));
const stages = ["pompom", "hoolay", "yabuli", "swarm-nightmare", "lance-of-fury"];

// With no optional substats and a speed target below base, the chosen
// pieces stay constant. The panel delta should be exactly S5 minus S1.
const sheetStats = {
  HPAddedRatio: ["hp", 0],
  AttackAddedRatio: ["atk", 1],
  DefenceAddedRatio: ["defense", 2],
  SpeedAddedRatio: ["spd", 3],
  CriticalChanceBase: ["cr"],
  CriticalDamageBase: ["cd"],
  AllDamageTypeAddedRatio: ["dmg_bonus"],
  BreakDamageAddedRatioBase: ["be"]
};

function checkSheet(unit) {
  const {char_id, cone_id} = unit;
  const char = planner.characters[char_id];
  const cone = planner.cones[cone_id];
  const catalogCone = catalog.cones[cone_id];
  assert.equal(cone.path, char.path);
  assert.deepEqual(cone.props.map(row => Object.fromEntries(row)), catalogCone.properties);
  const pair = [1, 5].map(superimposition => {
    const relic_mains = {body:"cd", feet:"SPD", sphere:"element", rope:"err"};
    const panel = run({op:"build", units:[{...unit, superimposition, relic_mains, spd:80}],
      max_subs:0, compact:true});
    assert.ok(!panel.error, panel.error);
    return panel.units[0];
  });
  for (const [property, value] of Object.entries(catalogCone.properties[4])) {
    if (property === "ElationDamageAddedRatioBase") continue; // Combat stat
    const delta = value - catalogCone.properties[0][property];
    if (property === "BaseSpeed") {
      // Aha's in-combat SPD modifiers scale from this adjusted base.
      assert.ok(pair[1].spd - pair[0].spd >= delta - 1e-6);
      continue;
    }
    const [key, index] = sheetStats[property];
    const base = index == null ? 100 : char.base[index] + (cone.base[index] || 0);
    const actual = pair[1][key] - pair[0][key];
    assert.ok(Math.abs(actual - delta * base) < 1e-5,
      `${char_id}/${cone_id} ${key} S5−S1 was ${actual}, expected ${delta * base}`);
  }
}

let checks = 0;
let builds = 0;
for (const [team, slots] of Object.entries(parties)) {
  for (const [slot, {preset}] of slots.entries()) {
    const choices = catalog.supported[preset.char_id];
    assert.equal(preset.cone_id, choices[0]);
    for (const cone_id of choices) {
      checkSheet({...preset, cone_id});
      for (let superimposition = 1; superimposition <= 5; ++superimposition) {
        const units = slots.map(({preset}, i) =>
          i === slot ? {...preset, cone_id, superimposition} : preset);
        const built = run({op:"build", units, compact:true});
        assert.ok(!built.error, built.error);
        const u = built.units[slot];
        assert.equal(u.cone_id, cone_id);
        assert.equal(u.superimposition, superimposition);
        assert.equal(u.generated, true);
        assert.ok(built.notes.every(n => !n.includes("inactive on this Path")));
        ++builds;
        for (const stage of stages) {
          const req = {stage, team, units:built.units, seed:1, width:1};
          const result = run({...req, op:"search"});
          assert.ok(result.path?.length, result.error || result.reason);
          const replay = run({...req, op:"replay", path:result.path});
          assert.ok(!replay.error, replay.error);
          // A bounded search can return a legal prefix. Replay then
          // explicitly asks for the next command instead of guessing.
          assert.equal(replay.status === "clear", result.status === "clear");
          for (const key of ["executed", "targets", "events", "waves", "hp"]) {
            assert.deepEqual(replay[key], result[key],
              `${team} ${slot} ${cone_id} S${superimposition}, ${stage}, ${key}`);
          }
          ++checks;
        }
      }
    }
  }
}
console.log(`${builds} legal builds and ${checks} search/replay checks passed`);
