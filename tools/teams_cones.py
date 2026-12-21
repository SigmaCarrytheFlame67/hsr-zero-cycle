"""Export only Light Cones with modeled effects in the featured Rust teams.

Requires the pinned release tables already used by tools/teams_data.py.
Generated panels include static properties. Do not apply them a second time
during combat. Conditional effects are implemented in engine/teams/src.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))

import roster
import skill_data

OUTPUT = ROOT / "solver/engine/teams/cones.json"
ELATION = ("21064", "21065", "21066", "22007", "22009", "20023", "20024")
HARMONY = ("21018", "20012", "21004", "20005", "21046", "21011")
SUPPORTED = {
    "1506": ("23057", *ELATION),
    "1502": ("23054", *ELATION),
    "1501": ("21064", "23053", *ELATION[1:]),
    # Pearl's Elation Skill is friendly, so 21066 has no offensive packet.
    "1503": ("21064", "23055", "24006", "21065", "22007", "22009", "20024"),
    "1510": ("23060", "21013", "21034", "20006"),
    "1224": ("21010", "21003", "20000"),
    "1403": HARMONY,
    "1202": HARMONY,
    "1513": ("23064", *ELATION),
    "1512": ("23063", "20021", "21052", "21057"),
    "1321": ("23050", "21015", "21061", "21044"),
    "1511": ("23065", "24006", *ELATION),
}


def export():
    ranks = skill_data.table("light_cone_ranks")
    characters, cones = {}, {}
    for char_id, choices in SUPPORTED.items():
        character = roster.character_by_id(char_id)
        characters[char_id] = {k: character["base_stats"][k] for k in ("atk", "hp", "def")}
        assert len(choices) == len(set(choices))
        for key in choices:
            row = roster.light_cone_by_id(key)
            assert row["path"] == character["path"], (char_id, key)
            props = [{p["type"]: p["value"] for p in rank} for rank in ranks[key]["properties"]]
            assert len(props) == len(row["params_by_s"]) == 5
            cones[key] = {**{k: row[k] for k in ("name", "path", "rarity", "base_stats")},
                          "params": row["params_by_s"], "properties": props}
    for index in (0, 2, 3):
        for unit in roster.presets()[index]["units"]:
            assert unit["cone_id"] == SUPPORTED[unit["char_id"]][0]
    catalog = dict(supported=SUPPORTED, characters=characters, cones=cones)
    return json.dumps(catalog, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = export()
    if args.check:
        if OUTPUT.read_text(encoding="utf8") != text:
            raise SystemExit("Light Cone catalog is stale. Run python tools/teams_cones.py")
    else:
        OUTPUT.write_text(text, encoding="utf8", newline="\n")
    print(f"{len(SUPPORTED)} slots, {len(json.loads(text)['cones'])} Light Cones")
