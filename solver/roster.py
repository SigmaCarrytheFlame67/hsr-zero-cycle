"""Universal 4.7 StarRailRes roster, light cone, and relic/planar loader.

Loads all 99 characters, 172 light cones, 34 cavern sets, and 30 planar sets from
solver/data/starrailres/, computing exact Lv 80 base stats, trace bonuses, skill
multipliers, and flat gear bonuses for both full-kit and data-driven simulation.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

import skill_data
from kits import SOURCES, ENABLED

DATA = Path(__file__).with_name("data") / "starrailres"

PATH_DISPLAY = {
    "Elation": "Elation",
    "Warrior": "Destruction",
    "Rogue": "Hunt",
    "Mage": "Erudition",
    "Shaman": "Harmony",
    "Warlock": "Nihility",
    "Knight": "Preservation",
    "Priest": "Abundance",
    "Memory": "Remembrance",
}

ELEM_NORMALIZE = {
    "Thunder": "Lightning",
    "Physical": "Physical",
    "Fire": "Fire",
    "Ice": "Ice",
    "Wind": "Wind",
    "Quantum": "Quantum",
    "Imaginary": "Imaginary",
}

# Characters with dedicated full-kit implementations in universal_sim.py
FULL_KIT_CHARS = {
    "1506",  # Silver Wolf LV.999
    "1502",  # Yao Guang
    "1501",  # Sparxie
    "1503",  # Pearl
    "1505",  # Evanescia
    "1511",  # Aeon ★ Aha
    "1513",  # Aventurine • Waveflair
    "1512",  # Robin • Summeretto
    "1510",  # Himeko • Nova
    "1224",  # March 7th • Hunt
    "1403",  # Tribbie
    "1202",  # Tingyun
    "1321",  # The Dahlia
}

# Light cones with dedicated triggered-effect implementations
FULL_KIT_CONES = {
    "Welcome to the Cosmic City",
    "When She Decided to See",
    "Mushy Shroomy's Adventures",
    "Until the Flowers Bloom Again",
    "Dazzled by a Flowery World",
    'Upon the First Echo of "Aha"',
    "Summer Rides the Surf",
    "Rise and Sing",
    "Today's Good Luck",
    "Colors for Tomorrow",
    "Dance! Dance! Dance!",
    "Swordplay",
}

# Relic/planar sets with dedicated triggered-effect implementations
FULL_KIT_SETS = {
    "Ever-Glorious Magical Girl",
    "Eagle of Twilight Line",
    "Diviner of Distant Reach",
    "Dreamlit Actor",
    "Punklorde Stage Zero",
    "Sprightly Vonwacq",
    "City of Converging Stars",
    "Broken Keel",
    "Lushaka, the Sunken Seas",
}


@cache
def _table(name: str) -> dict:
    return skill_data.table(name)


def _lv80_stats(promo: dict) -> dict:
    last = promo["values"][-1]
    return {k: round(v["base"] + v["step"] * 79, 4) for k, v in last.items()}


def _clean_name(name: str, cid: str, elem: str, path: str) -> str:
    if name == "{NICKNAME}":
        return f"Trailblazer ({PATH_DISPLAY.get(path, path)} / {ELEM_NORMALIZE.get(elem, elem)})"
    return name


@cache
def skill_profile(cid: str, eidolon: int) -> dict:
    return _extract_skill_profile(_table("characters")[cid], eidolon)


def _extract_skill_profile(c: dict, eidolon: int = 0) -> dict:
    """Extract basic/skill/ult/elation-skill coefficients and attack scopes from game data."""
    skills_tbl = _table("character_skills")
    prof = {
        "basic_coef": 1.0,
        "basic_scope": "SingleAttack",
        "skill_coef": 1.5,
        "skill_scope": "SingleAttack",
        "ult_coef": 2.4,
        "ult_scope": "AoEAttack",
        "elation_coef": 0.0,
        "elation_scope": "AoEAttack",
    }
    for sid in c.get("skills", []):
        if not sid.startswith(skill_data.version(c["id"])):
            continue
        s = skills_tbl.get(sid)
        if not s:
            continue
        stype = s.get("type", "")
        params_list = s.get("params") or []
        if not params_list:
            continue
        lvl = skill_data.skill_level(c["id"], eidolon, sid)
        params = params_list[lvl - 1]
        p0 = float(params[0]) if params else 1.0
        eff = s.get("effect", "SingleAttack")
        if stype == "Normal" and prof["basic_coef"] == 1.0:
            prof["basic_coef"] = p0 if 0.2 <= p0 <= 5.0 else 1.0
            prof["basic_scope"] = eff
        elif stype == "BPSkill":
            prof["skill_coef"] = p0 if 0.2 <= p0 <= 6.0 else 1.5
            prof["skill_scope"] = eff
        elif stype == "Ultra":
            prof["ult_coef"] = p0 if 0.2 <= p0 <= 8.0 else 2.4
            prof["ult_scope"] = eff
        elif stype == "ElationDamage":
            prof["elation_coef"] = p0 if 0.1 <= p0 <= 5.0 else 0.6
            prof["elation_scope"] = eff
    return prof


@cache
def all_characters() -> list[dict]:
    chars = _table("characters")
    promos = _table("character_promotions")
    out = []
    for cid, c in chars.items():
        base = _lv80_stats(promos[cid])
        trace_stats: dict[str, float] = {}
        for t in skill_data.trees(cid):
            levels = t.get("levels") or []
            if not levels:
                continue
            for prop in levels[-1].get("properties", []):
                pt = prop["type"]
                trace_stats[pt] = round(trace_stats.get(pt, 0.0) + prop["value"], 6)

        elem = ELEM_NORMALIZE.get(c.get("element", ""), c.get("element", "Physical"))
        path_raw = c.get("path", "")
        path = PATH_DISPLAY.get(path_raw, path_raw)
        name = _clean_name(c["name"], cid, c.get("element", ""), path_raw)
        skill_prof = _extract_skill_profile(c)

        # Sensible default panel estimates (Lv 80 + avg cone + SPD boots + modest substats)
        def_spd = round(base["spd"] + trace_stats.get("SpeedDelta", 0.0) + 25.0 + 15.0, 1)
        def_cr = round(min(0.85, base["crit_rate"] + trace_stats.get("CriticalChanceBase", 0.0) + 0.45), 3)
        def_cd = round(base["crit_dmg"] + trace_stats.get("CriticalDamageBase", 0.0) + 0.90, 3)
        def_atk = round((base["atk"] + 500.0) * (1.0 + trace_stats.get("AttackAddedRatio", 0.0) + 0.45) + 352.0, 0)
        def_def = round((base["def"] + 450.0) * (1.0 + trace_stats.get("DefenceAddedRatio", 0.0) + 0.30) + 100.0, 0)
        def_hp = round((base["hp"] + 1050.0) * (1.0 + trace_stats.get("HPAddedRatio", 0.0) + 0.20) + 705.0, 0)
        elem_trace_dmg = sum(v for k, v in trace_stats.items() if k.endswith("AddedRatio") and any(
            e in k for e in ("Physical", "Fire", "Ice", "Thunder", "Wind", "Quantum", "Imaginary")
        ))
        def_dmg_bonus = round((elem_trace_dmg + (0.0 if path in ("Harmony", "Preservation", "Abundance") else 0.3888)) * 100.0, 1)
        def_err = 119.4 if (cid in ("1502", "1503") or path in ("Harmony", "Preservation", "Abundance")) else 100.0
        # HP traces alone say little about damage scaling. Saber, Topaz,
        # Imbibitor Lunae, Xueyi and Anaxa all use ATK in their attack kits.
        hp_scaling = (
            cid not in ("1014", "1112", "1213", "1214", "1405")
            and trace_stats.get("HPAddedRatio", 0.0) > 0.0
            and trace_stats.get("AttackAddedRatio", 0.0) == 0.0
            and path not in ("Preservation",)
        ) or name.lower() in ("blade", "mydei", "castorice", "tribbie", "hyacine", "jingliu", "evernight", "mortenax blade", "cyrene")

        out.append(
            {
                "id": cid,
                "name": name,
                "rarity": c.get("rarity", 5),
                "path": path,
                "element": elem,
                "max_energy": c.get("max_sp") or 0,
                "base_stats": base,
                "trace_stats": trace_stats,
                "skill_profile": skill_prof,
                "hp_scaling": hp_scaling,
                "full_kit": cid in FULL_KIT_CHARS or cid in ENABLED,
                "kit_source": SOURCES.get(cid, "legacy" if cid in FULL_KIT_CHARS else "unavailable"),
                "version_id": skill_data.version(cid),
                "base_aggro": skill_data.aggro(cid),
                "default_panel": {
                    "spd": def_spd,
                    "cr": def_cr,
                    "cd": def_cd,
                    "atk": def_atk,
                    "defense": def_def,
                    "hp": def_hp,
                    "dmg_bonus": def_dmg_bonus,
                    "err": def_err,
                },
            }
        )
    # Sort: full-kit Elation first, then 5-star alphabetical, then 4-star alphabetical
    out.sort(key=lambda x: (not x["full_kit"], -x["rarity"], x["name"].lower()))
    return out


@cache
def character_by_id(cid: str) -> dict:
    for c in all_characters():
        if c["id"] == str(cid):
            return c
    raise KeyError(f"Unknown character id: {cid}")


@cache
def all_light_cones() -> list[dict]:
    lcs = _table("light_cones")
    promos = _table("light_cone_promotions")
    ranks = _table("light_cone_ranks")
    out = []
    for lcid, lc in lcs.items():
        base = _lv80_stats(promos[lcid])
        rk = ranks.get(lcid, {})
        props_by_s = rk.get("properties") or []
        flat_s1 = {p["type"]: p["value"] for p in (props_by_s[0] if props_by_s else [])}
        flat_s5 = {p["type"]: p["value"] for p in (props_by_s[-1] if props_by_s else [])}
        params_by_s = rk.get("params") or []
        out.append(
            {
                "id": lcid,
                "name": lc["name"],
                "rarity": lc.get("rarity", 4),
                "path": PATH_DISPLAY.get(lc.get("path", ""), lc.get("path", "")),
                "base_stats": base,
                "flat_s1": flat_s1,
                "flat_s5": flat_s5,
                "params_by_s": params_by_s,
                "full_kit": lc["name"] in FULL_KIT_CONES,
            }
        )
    out.sort(key=lambda x: (not x["full_kit"], -x["rarity"], x["name"].lower()))
    return out


@cache
def light_cone_by_id(lcid: str) -> dict:
    for lc in all_light_cones():
        if lc["id"] == str(lcid):
            return lc
    raise KeyError(f"Unknown light cone id: {lcid}")


@cache
def all_relic_sets() -> tuple[list[dict], list[dict]]:
    sets = _table("relic_sets")
    cavern, planar = [], []
    for sid, r in sets.items():
        props = {}
        for tier in r.get("properties", []):
            for p in tier:
                props[p["type"]] = round(props.get(p["type"], 0.0) + p["value"], 6)
        entry = {
            "id": sid,
            "name": r["name"],
            "kind": "planar" if int(sid) >= 300 else "cavern",
            "flat_stats": props,
            "desc": r.get("desc", []),
            "full_kit": r["name"] in FULL_KIT_SETS,
        }
        if entry["kind"] == "planar":
            planar.append(entry)
        else:
            cavern.append(entry)
    cavern.sort(key=lambda x: (not x["full_kit"], x["name"].lower()))
    planar.sort(key=lambda x: (not x["full_kit"], x["name"].lower()))
    return cavern, planar


def find_id_by_name(items: list[dict], fragment: str) -> str:
    q = fragment.lower()
    for it in items:
        if it["name"].lower() == q:
            return it["id"]
    for it in items:
        if q in it["name"].lower():
            return it["id"]
    return items[0]["id"]


def presets() -> list[dict]:
    chars = all_characters()
    lcs = all_light_cones()
    cav, pln = all_relic_sets()
    return [
        {
            "name": "User SW999 / Yao Guang / Sparxie / Pearl (King Pom-Pom)",
            "encounter": "as_pompom_iv",
            "as_buff": "auto",
            "units": [
                {
                    "char_id": find_id_by_name(chars, "Silver Wolf LV.999"),
                    "eidolon": 2,
                    "cone_id": find_id_by_name(lcs, "Welcome to the Cosmic City"),
                    "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Ever-Glorious Magical Girl"),
                    "planar_id": find_id_by_name(pln, "Punklorde Stage Zero"),
                    "spd": 181.0, "cr": 66.1, "cd": 219.5, "atk": 1500.0, "defense": 1400.0,
                    "hp": 3400.0, "dmg_bonus": 38.9, "err": 100.0,
                },
                {
                    "char_id": find_id_by_name(chars, "Yao Guang"),
                    "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "When She Decided to See"),
                    "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Diviner of Distant Reach"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 201.0, "cr": 71.0, "cd": 79.8, "atk": 1800.0, "defense": 1400.0,
                    "hp": 4200.0, "dmg_bonus": 0.0, "err": 124.4,
                },
                {
                    "char_id": find_id_by_name(chars, "Sparxie"),
                    "eidolon": 0,
                    "cone_id": find_id_by_name(lcs, "Mushy Shroomy's Adventures"),
                    "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Ever-Glorious Magical Girl"),
                    "planar_id": find_id_by_name(pln, "City of Converging Stars"),
                    "spd": 140.0, "cr": 80.5, "cd": 164.1, "atk": 2055.0, "defense": 1000.0,
                    "hp": 3300.0, "dmg_bonus": 38.9, "err": 100.0,
                },
                {
                    "char_id": find_id_by_name(chars, "Pearl"),
                    "eidolon": 0,
                    "cone_id": find_id_by_name(lcs, "Mushy Shroomy's Adventures"),
                    "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 178.0, "cr": 10.8, "cd": 55.8, "atk": 1500.0, "defense": 1531.0,
                    "hp": 3600.0, "dmg_bonus": 0.0, "err": 124.4,
                },
            ],
        },
        {
            # This single preset uses 5-star CR/CD steps compatible with
            # the truncated video panel, ATK boots/orb and the exact ERR rope.
            # See docs/ACTION_PRIORITY.md. Do not round other users' builds.
            "name": "Evanescia / Yao Guang / Aeon Aha / Pearl (0-AV Record Team)",
            "encounter": "as_pompom_iv",
            "as_buff": "banana",
            "units": [
                {
                    "char_id": find_id_by_name(chars, "Evanescia"),
                    "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "Until the Flowers Bloom Again"),
                    "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Punklorde Stage Zero"),
                    "spd": 111.0, "cr": 70.356, "cd": 277.184, "atk": 3206.0, "defense": 1020.0,
                    "hp": 2821.0, "dmg_bonus": 0.0, "err": 140.23940078,
                },
                {
                    "char_id": find_id_by_name(chars, "Yao Guang"),
                    "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "Mushy Shroomy's Adventures"),
                    "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Diviner of Distant Reach"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 177.0, "cr": 84.288, "cd": 92.768, "atk": 1868.0, "defense": 1111.0,
                    "hp": 3217.0, "dmg_bonus": 0.0, "err": 124.4394015,
                },
                {
                    "char_id": find_id_by_name(chars, "Aeon ★ Aha"),
                    "eidolon": 2,
                    "cone_id": find_id_by_name(lcs, "Mushy Shroomy's Adventures"),
                    "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 138.0, "cr": 78.884, "cd": 181.26, "atk": 1708.0, "defense": 946.0,
                    "hp": 2897.0, "dmg_bonus": 0.0, "err": 105.0,
                },
                {
                    "char_id": find_id_by_name(chars, "Pearl"),
                    "eidolon": 0,
                    "cone_id": find_id_by_name(lcs, "Mushy Shroomy's Adventures"),
                    "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Dreamlit Actor"),
                    "planar_id": find_id_by_name(pln, "Broken Keel"),
                    "spd": 166.0, "cr": 5.0, "cd": 77.216, "atk": 1452.0, "defense": 3071.0,
                    "hp": 2923.0, "dmg_bonus": 0.0, "err": 119.4394015,
                },
            ],
        },
        {
            "name": "Himeko Nova / March 7th Hunt / Tribbie / Tingyun (0-AV BV1yssc6GEPD)",
            "encounter": "as_pompom_iv",
            "as_buff": "banana",
            "units": [
                {
                    "char_id": "1510", "eidolon": 6,
                    "cone_id": "23060", "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 111.0, "cr": 100.2, "cd": 110.2, "atk": 3266.0, "defense": 1069.0,
                    "hp": 2715.0, "dmg_bonus": 38.9, "err": 105.0,
                },
                {
                    "char_id": "1224", "eidolon": 6,
                    "cone_id": find_id_by_name(lcs, "Swordplay"), "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 138.0, "cr": 74.9, "cd": 140.0, "atk": 1982.0, "defense": 968.0,
                    "hp": 2968.0, "dmg_bonus": 38.9, "err": 105.0,
                },
                {
                    "char_id": "1403", "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "Dance! Dance! Dance!"), "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 121.0, "cr": 96.7, "cd": 146.2, "atk": 1446.0, "defense": 1274.0,
                    "hp": 4326.0, "dmg_bonus": 38.9, "err": 124.4,
                },
                {
                    "char_id": "1202", "eidolon": 6,
                    "cone_id": find_id_by_name(lcs, "Dance! Dance! Dance!"), "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 143.0, "cr": 20.0, "cd": 70.0, "atk": 3266.0, "defense": 1000.0,
                    "hp": 3200.0, "dmg_bonus": 0.0, "err": 124.4,
                },
            ],
        },
        {
            "name": "Aventurine Waveflair / Robin Summeretto / The Dahlia / Aeon Aha (8ZTrs15UlEI)",
            "encounter": "as_pompom_iv",
            "as_buff": "banana",
            "units": [
                {
                    "char_id": "1513", "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "Summer Rides the Surf"), "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Ever-Glorious Magical Girl"),
                    "planar_id": find_id_by_name(pln, "Punklorde Stage Zero"),
                    "spd": 145.0, "cr": 101.9, "cd": 185.2, "atk": 1522.0, "defense": 1470.0,
                    "hp": 2971.0, "dmg_bonus": 38.8, "err": 119.4,
                },
                {
                    "char_id": "1512", "eidolon": 1,
                    "cone_id": find_id_by_name(lcs, "Rise and Sing"), "superimposition": 5,
                    "cavern_id": find_id_by_name(cav, "World-Remaking Deliverer"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 162.0, "cr": 51.4, "cd": 154.9, "atk": 1638.0, "defense": 982.0,
                    "hp": 6491.0, "dmg_bonus": 0.0, "err": 124.4,
                },
                {
                    "char_id": "1321", "eidolon": 6,
                    "cone_id": "23050", "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Eagle of Twilight Line"),
                    "planar_id": find_id_by_name(pln, "Sprightly Vonwacq"),
                    "spd": 148.0, "cr": 20.0, "cd": 70.0, "atk": 1800.0, "defense": 1200.0,
                    "hp": 5066.0, "dmg_bonus": 0.0, "err": 124.4,
                },
                {
                    "char_id": "1511", "eidolon": 0,
                    "cone_id": find_id_by_name(lcs, "Upon the First Echo"), "superimposition": 1,
                    "cavern_id": find_id_by_name(cav, "Dreamlit Actor"),
                    "planar_id": find_id_by_name(pln, "God's Moment of Joy"),
                    "spd": 162.0, "cr": 73.0, "cd": 206.5, "atk": 1778.0, "defense": 1152.0,
                    "hp": 4787.0, "dmg_bonus": 38.9, "err": 100.0,
                },
            ],
        },
    ]


def catalog_payload() -> dict:
    cav, pln = all_relic_sets()
    return {
        "characters": all_characters(),
        "light_cones": all_light_cones(),
        "cavern_sets": cav,
        "planar_sets": pln,
        "encounters": [
            {
                "id": "as_pompom_iv",
                "name": "Apocalyptic Shadow 4.7 Node 1 — King Pom-Pom (Difficulty IV)",
                "level": 90,
                "hp_p1": 19_357_998,
                "hp_p2": 23_229_598,
                "buffs": [
                    {"id": "auto", "name": "Auto (Search All 3 AS Buffs)"},
                    {"id": "magic", "name": "Magic Time (+60% Elation for 4 Elation)"},
                    {"id": "banana", "name": "Go Banana (+50% Skill/Ult DMG, +10 PL per Ult)"},
                    {"id": "empire", "name": "Empire of Wealth (Slot 1 Elation Skill: +20% Merrymake, +10 PL)"},
                ],
            }
        ],
        "presets": presets(),
    }


if __name__ == "__main__":
    p = catalog_payload()
    print(
        f"Loaded {len(p['characters'])} chars, {len(p['light_cones'])} cones, "
        f"{len(p['cavern_sets'])} cavern, {len(p['planar_sets'])} planar, "
        f"{len(p['encounters'])} encounter(s), {len(p['presets'])} presets."
    )
