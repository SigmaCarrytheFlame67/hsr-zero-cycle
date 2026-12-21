"""Build the slot-independent party tables from the 4.7 Python model.

Read the reference sources only. The only generated files are data.json
and catalog.json under this crate. No combat states or paths are exported.
"""
from dataclasses import asdict
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SOLVER = HERE.parent.parent
sys.path.insert(0, str(SOLVER))

import roster
import skill_data as skills
from light_cones import get_lc_effect
from universal_sim import UnitSpec
from relic_builds import report

# The presets are legal pieces from the existing 40-roll planner. The
# engine accepts independently supplied fixed panels and tuned panels.
PARTY = [
    ("1015", "23020", 1, 1, "110", "308", 148),
    ("1508", "23061", 1, 1, "108", "309", 148),
    ("1403", "21018", 1, 5, "110", "308", 120),
    ("1306", "21018", 1, 5, "110", "308", 175),
    ("1213", "23015", 2, 1, "102", "309", 135),
    ("1106", "21015", 6, 5, "110", "308", 165),
    ("1217", "23017", 1, 1, "110", "317", 165),
    ("1202", "21018", 6, 5, "110", "308", 160),
    ("1303", "23019", 1, 1, "110", "308", 151),
    ("1004", "21015", 2, 5, "110", "308", 155),
    ("1014", "23045", 1, 1, "122", "328", 145),
    ("1509", "23062", 1, 1, "122", "328", 140),
    ("1412", "23048", 1, 1, "121", "317", 160),
    ("1102", "23001", 1, 1, "108", "309", 145),
    ("1308", "23024", 2, 1, "122", "314", 140),
    ("1504", "23056", 1, 1, "110", "306", 145),
    ("1414", "23051", 1, 1, "128", "317", 160),
]
CONES = ("23015", "24000", "21012", "21019", "21018", "23021", "23019",
         "23003", "20012", "21015", "22000", "23017", "21021", "20015",
         "24001", "21010", "23046", "23020", "23061", "24004", "23028", "21013", "21027", "23038", "23004", "23007", "23024", "23059", "23056",
         "23045", "23062", "23048", "23001", "23051", "21043")


def unit_data(cid, cone, e, s, cavern, planar, speed):
    character = roster.character_by_id(cid)
    options = dict(char_id=cid, cone_id=cone, eidolon=e, superimposition=s,
                   cavern_id=cavern, planar_id=planar)
    # Give Rin a CR goal high enough to activate Rutilant. Keep only the
    # resulting equippable panel, never the planner's requested value.
    goal = {"cr": 95} if cid == "1508" else {}
    if cid == "1014":
        goal = {"cr": 75, "relic_mains": {"rope": "atk", "orb": "element", "body": "cr"}}
    elif cid == "1308":
        goal = {"cr": 70, "relic_mains": {"rope": "atk", "orb": "element"}}
    elif cid in ("1102", "1509", "1504"):
        goal = {"cr": 85}
    elif cid == "1414":
        goal = {"relic_mains": {"rope": "err", "orb": "atk", "body": "atk"}}
    elif cid == "1303":
        goal = {"be": 160}
    elif cid == "1004":
        goal = {"ehr": 100, "relic_mains": {"rope": "err"}}
    unit = UnitSpec.from_ui(0, dict(options, auto_spd=True, spd=speed, **goal), 40)
    assert unit.gear.useful <= 40
    if cid in ("1508", "1102"):
        assert unit.cr >= .70
    panel = {}
    for key, value in report(unit)["panel"].items():
        if key == "panel_spd":
            panel["spd"] = value
        elif key in ("atk", "defense", "hp"):
            panel[key] = value
        else:
            panel[key] = value * 100.
    public = dict(options, **panel, name=unit.name, path=unit.path, element=unit.element,
                  generated=True, auto_spd=False, spd_target=speed)
    if cid == "1308":
        public["resource"] = "Slashed Dream"
    prefix = skills.version(cid)
    levels = {}
    for eid in (0, 3, 5):
        rows = {}
        for key in skills.levels(cid, eid):
            params = skills.params(cid, eid, key)
            if not params:
                continue
            assert key.startswith(prefix)
            suffix = int(key[len(prefix):])
            assert suffix < 64
            rows[suffix] = params
        levels[eid] = rows
    for eid, tier in ((1, 0), (2, 0), (4, 3), (6, 5)):
        for key in skills.levels(cid, eid):
            assert skills.params(cid, eid, key) == skills.params(cid, tier, key)
    data = dict(max_energy=unit.max_energy, base=character["base_stats"],
                autocast_attack=character["skill_profile"]["skill_scope"] in ("AoEAttack", "Blast", "Bounce"),
                aggro=skills.aggro(cid), skills=levels,
                traces=[p["params"][-1] for p in sorted(skills.trees(cid), key=lambda p:p["id"])
                        if p["params"] and p["id"][-3:] in ("101", "102", "103")],
                ranks=[skills.numeric()["ranks"].get(prefix + f"{i:02}", []) for i in range(1, 7)])
    assert len(data["traces"]) == 3
    return public, data


def cone_data(cid):
    c = roster.light_cone_by_id(cid)
    levels = []
    for s in range(1, 6):
        raw = asdict(get_lc_effect(cid, s))
        if cid == "23024":
            # Conditional bonuses are attached to the wearer's own mark.
            raw["ult_dmg"] = 0.
            _, raw["mirage"], raw["mirage_ult"] = c["params_by_s"][s - 1]
        if cid == "23056":
            # Ability23056 has timed Umbra Devourer, not a flat vulnerability.
            raw["team_vuln"] = 0.
            (_, raw["umbra_count"], raw["umbra_turns"], raw["umbra_atk"],
             raw["umbra_vuln"]) = c["params_by_s"][s - 1]
        if cid == "23051":
            (_, raw["redoubt_dmg"], raw["redoubt_summon"], raw["redoubt_turns"],
             raw["redoubt_heal"], raw["redoubt_extra"]) = c["params_by_s"][s - 1]
        if cid == "21043":
            raw["concert"] = c["params_by_s"][s - 1][1]
        levels.append({k: v for k, v in raw.items() if v and k not in
                       ("cone_id", "name", "superimposition", "has_effect")})
    keys = sorted(set().union(*levels))
    public = dict(cone_id=cid, name=c["name"], path=c["path"], effects=keys)
    return public, dict(base=c["base_stats"], effects=levels)


def build():
    units, rows, cones, effects = [], {}, [], {}
    for args in PARTY:
        panel, row = unit_data(*args)
        units.append(panel)
        rows[args[0]] = row
    for cid in CONES:
        panel, row = cone_data(cid)
        cones.append(panel)
        effects[cid] = row
    caverns, planars = roster.all_relic_sets()
    public = dict(dimension_ids=["1004", "1509"], units=units, cones=cones, default_ids=[x[0] for x in PARTY[:4]],
                  cavern_ids=[x["id"] for x in caverns] + ["mixed"],
                  planar_ids=[x["id"] for x in planars] + ["mixed"])
    return {"catalog.json": public, "data.json": dict(actors=rows, cones=effects)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for file, content in build().items():
        raw = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
        if args.check:
            if (HERE / file).read_text(encoding="utf8") != raw:
                raise SystemExit(f"Regenerate {file} before release")
        else:
            (HERE / file).write_text(raw, encoding="utf8", newline="\n")
        print(file, len(raw.encode()), "bytes")
