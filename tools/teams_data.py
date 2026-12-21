"""Export the King Pom-Pom teams' 4.7 skill coefficients and fixed panels.

Run from the repository root. No simulated results, inputs, seeds or action
ordering are exported. The desktop and web builds use the same bytes.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))

import roster
import skill_data as data
from universal_sim import units_from_payload

OUT = ROOT / "solver/engine/teams/data.json"
PARTIES = {"silver-wolf": 0, "nova": 2, "waveflair": 3}


def unit(raw, spec):
    cid = spec.char_id
    character = roster.character_by_id(cid)
    prefix = data.version(cid)
    ranks = data.numeric()["ranks"]
    table = {}
    for eid in (0, 3, 5):
        params = {}
        for key in data.levels(cid, eid):
            values = data.params(cid, eid, key)
            if not values:
                continue
            if key.startswith(prefix):
                code = int(key[len(prefix):])
            else:
                # Robin's memosprite has its own 11512xx table. Store it in
                # slots 41–46 so the simulator can still use an indexed array.
                assert cid == "1512" and key.startswith("11512")
                code = 40 + int(key[-2:])
            assert 0 <= code <= 46 and code not in params
            params[code] = values
        if cid in ("1511", "1513"):
            # Faces of Elation 1/2 are selected by Aha's Eidolon.
            for level in (1, 2):
                params[28 + level] = data.params(cid, eid, 29, level=level)
        table[eid] = params
    for eid, tier in ((1, 0), (2, 0), (4, 3), (6, 5)):
        for key in data.levels(cid, eid):
            assert data.params(cid, eid, key) == data.params(cid, tier, key)
    return {
        "preset": raw,
        "element": spec.element,
        "name": spec.name,
        "max_energy": spec.max_energy,
        "base_spd": float(character["base_stats"]["spd"]),
        "base_atk": spec.base_atk,
        "base_def": spec.base_def,
        "base_hp": spec.base_hp,
        "aggro": data.aggro(cid),
        "trace_elation": spec.trace_elation,
        "trace_be": character["trace_stats"].get("BreakDamageAddedRatioBase", 0.),
        "skills": table,
        "ranks": [ranks.get(prefix + f"{i:02}", []) for i in range(1, 7)],
        "traces": {
            int(p["id"][-3:]): p["params"][-1] for p in data.trees(cid)
            if p["params"] and p["id"][-3:] in ("101", "102", "103")
        },
        "cone": data.table("light_cone_ranks")[spec.cone_id]["params"],
    }


def export():
    output = {}
    presets = roster.presets()
    for team, index in PARTIES.items():
        preset = presets[index]
        units = units_from_payload(dict(preset, speed_mode="fixed"))
        output[team] = [unit(r, u) for r, u in zip(preset["units"], units)]
    return json.dumps(output, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    blob = export()
    if options.check:
        if OUT.read_text(encoding="utf-8") != blob:
            raise SystemExit("Roster or coefficients changed. Regenerate and run the differential tests.")
    else:
        OUT.write_text(blob, encoding="utf8", newline="\n")
    print("Checked" if options.check else "Wrote", len(blob.encode()), "bytes of 4.7 team data.")
