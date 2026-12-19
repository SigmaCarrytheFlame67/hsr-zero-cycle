"""Game catalog: every character kit, trace, eidolon, light cone and relic set in
the pinned 4.7 data (data/starrailres, Mar-7th/StarRailRes @ 03907e7).

The catalog states what the game says. The simulator only runs effects that are
coded. `coverage()` compares a requested team with the MODELED registry and lists
every effect that would be ignored, so an unsupported setup is refused, not
silently simulated.

Flat stats (light cone and relic `properties`, minor traces) are machine-readable
and need no per-item code. Triggered effects are text and need a rule.

    python catalog.py char "silver wolf" --eidolon 2
    python catalog.py cone "cosmic city" --s 1
    python catalog.py set dreamlit
    python catalog.py check team.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from functools import cache
from pathlib import Path

DATA = Path(__file__).with_name("data") / "starrailres"
LEVEL = 80

# What the simulator actually implements. Names resolve to ids at check time.
# Each entry says which eidolons / superimpositions / pieces are coded.
MODELED = {
    "characters": {
        "Silver Wolf LV.999": {"eidolons": 2},  # E1/E2 partly assumed; see ASSUMED
        "Yao Guang": {"eidolons": 0},
        "Pearl": {"eidolons": 0},
        "Aeon ★ Aha": {"eidolons": 0},
    },
    "light_cones": {
        "Today's Good Luck": {5},
        "Welcome to the Cosmic City": {1},
        "Mushy Shroomy's Adventures": {5},
        "When She Decided to See": {1},
        "Colors for Tomorrow": {1},
        'Upon the First Echo of "Aha"': {1},
    },
    "relic_sets": {
        "Ever-Glorious Magical Girl": 4,
        "Punklorde Stage Zero": 2,
        "Diviner of Distant Reach": 4,
        "Lushaka, the Sunken Seas": 2,
        "Dreamlit Actor": 4,
        "Eagle of Twilight Line": 4,
        "City of Converging Stars": 2,
        "God's Moment of Joy": 2,
    },
}

# Modeled effects whose exact rule is not confirmed by the release script.
ASSUMED = [
    "SW999 E2: 120 MMR per extra turn and several turns per gain (threshold is a hashed value)",
    "SW999 E2: extra turn queued like Pearl's, after the current action",
    "SW999 E2: buff extension covers Dreamlit, Pearl's buff, Certified and RES PEN timers only",
    "SW999 E1: 20% of MMR at Godmode exit is kept; Zone +20% DMG taken while Godmode is on",
    "Cosmic City: Enhanced Basic ATKs count toward the 3-Basic reset",
    "Mushy: Elation DMG taken +10% lasts 2 enemy turns, refreshes, and stacks across wearers (verified in-game)",
]

SKILL_LEVEL = {"Normal": 6, "MazeNormal": 1, "Maze": 1}


@cache
def table(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def verify():
    """Check every data file against MANIFEST.json. Returns the mismatches."""
    manifest = json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))
    bad = []
    for name, info in manifest["files"].items():
        digest = hashlib.sha256((DATA / name).read_bytes()).hexdigest()
        if digest != info["sha256"]:
            bad.append(name)
    return bad


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower().replace("★", " ")).strip()


def find(kind, query):
    """Resolve an id or a case-insensitive name fragment to exactly one entry."""
    rows = table(kind)
    if str(query) in rows:
        return rows[str(query)]
    q = _norm(str(query))
    exact = [v for v in rows.values() if _norm(v["name"]) == q]
    if len(exact) == 1:
        return exact[0]
    hits = [v for v in rows.values() if q and q in _norm(v["name"])]
    names = sorted({v["name"] for v in hits})
    if len(hits) == 1 or len(names) == 1 and len(hits) >= 1:
        return hits[0]
    if not hits:
        raise KeyError(f"No {kind} matches {query!r}")
    raise KeyError(f"{query!r} is ambiguous in {kind}: {', '.join(names[:12])}")


def fill(desc, params):
    """Substitute #n[i] / #n[f1] placeholders. A trailing % means a fraction."""

    def sub(m):
        value = params[int(m.group(1)) - 1]
        fmt, pct = m.group(2), m.group(3)
        if pct:
            value *= 100
        digits = int(fmt[1:]) if fmt.startswith("f") and fmt[1:].isdigit() else 0
        text = f"{value:.{digits}f}" if digits else f"{value:.4g}"
        return text + pct

    return re.sub(r"#(\d+)\[(\w+)\](%?)", sub, desc).replace("\\n", "\n")


def _stats(promo, level=LEVEL):
    last = promo["values"][-1]
    return {k: round(v["base"] + v["step"] * (level - 1), 4) for k, v in last.items()}


def character(query, eidolon=0):
    """Kit at max traces and the given eidolon: stats, skills, traces, eidolons."""
    c = find("characters", query)
    ranks = [table("character_ranks")[r] for r in c["ranks"]]
    bonus = {}
    for r in ranks[:eidolon]:
        for up in r["level_up_skills"]:
            bonus[up["id"]] = bonus.get(up["id"], 0) + up["num"]
    skills = []
    for sid in c["skills"]:
        s = table("character_skills")[sid]
        base = SKILL_LEVEL.get(s["type"], 10)
        if s["max_level"] <= 2:
            base = 1
        level = min(s["max_level"], base + bonus.get(sid, 0))
        params = s["params"][level - 1] if s["params"] else []
        skills.append(dict(id=sid, name=s["name"], type=s["type_text"] or s["type"],
                           level=level, text=fill(s["desc"], params), params=params))
    traces, stat_bonus = [], {}
    for tid in c["skill_trees"]:
        t = table("character_skill_trees")[tid]
        top = t["levels"][-1] if t["levels"] else {"properties": []}
        for p in top.get("properties", []):
            stat_bonus[p["type"]] = round(stat_bonus.get(p["type"], 0) + p["value"], 6)
        if t["name"] and t["desc"]:
            params = t["params"][-1] if t["params"] else []
            traces.append(dict(id=tid, name=t["name"], text=fill(t["desc"], params)))
    return dict(
        id=c["id"], name=c["name"], path=c["path"], element=c["element"],
        max_energy=c["max_sp"], eidolon=eidolon,
        base_stats=_stats(table("character_promotions")[c["id"]]),
        trace_stats=stat_bonus, skills=skills, traces=traces,
        eidolons=[dict(rank=r["rank"], name=r["name"], text=r["desc"], active=r["rank"] <= eidolon)
                  for r in ranks],
    )


def light_cone(query, superimposition=1):
    lc = find("light_cones", query)
    if not 1 <= superimposition <= 5:
        raise ValueError("Superimposition is 1 to 5")
    rank = table("light_cone_ranks")[lc["id"]]
    params = rank["params"][superimposition - 1]
    props = rank["properties"][superimposition - 1] if rank["properties"] else []
    return dict(
        id=lc["id"], name=lc["name"], rarity=lc["rarity"], path=lc["path"],
        superimposition=superimposition,
        base_stats=_stats(table("light_cone_promotions")[lc["id"]]),
        passive=rank["skill"], text=fill(rank["desc"], params), params=params,
        flat_stats={p["type"]: p["value"] for p in props},
    )


def relic_set(query):
    r = find("relic_sets", query)
    pieces = (2, 4) if len(r["desc"]) > 1 else (2,)
    return dict(
        id=r["id"], name=r["name"], kind="planar" if int(r["id"]) >= 300 else "cavern",
        bonuses=[dict(pieces=n, text=t, flat_stats={p["type"]: p["value"] for p in props})
                 for n, t, props in zip(pieces, r["desc"], r["properties"])],
    )


def coverage(team):
    """List every effect of a team that the simulator would not run.

    team: {"units": [{"character", "eidolon", "cone", "superimposition",
                      "cavern", "planar"}]}. Empty list means fully modeled.
    """
    gaps = []
    for u in team["units"]:
        c = character(u["character"], u.get("eidolon", 0))
        known = MODELED["characters"].get(c["name"])
        if known is None:
            gaps.append(f"{c['name']}: kit not modeled")
        elif c["eidolon"] > known["eidolons"]:
            for e in c["eidolons"]:
                if known["eidolons"] < e["rank"] <= c["eidolon"]:
                    gaps.append(f"{c['name']} E{e['rank']} {e['name']}: {e['text']}")
        if u.get("cone"):
            lc = light_cone(u["cone"], u.get("superimposition", 1))
            ok = MODELED["light_cones"].get(lc["name"], set())
            if lc["superimposition"] not in ok:
                gaps.append(f"{lc['name']} S{lc['superimposition']}: {lc['text']}")
        for slot, pieces in (("cavern", 4), ("planar", 2)):
            if u.get(slot):
                rs = relic_set(u[slot])
                if MODELED["relic_sets"].get(rs["name"], 0) < pieces:
                    text = " / ".join(b["text"] for b in rs["bonuses"])
                    gaps.append(f"{rs['name']} ({c['name']}): {text}")
    return gaps


def _show(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("char")
    a.add_argument("name")
    a.add_argument("--eidolon", type=int, default=0)
    b = sub.add_parser("cone")
    b.add_argument("name")
    b.add_argument("--s", type=int, default=1)
    s = sub.add_parser("set")
    s.add_argument("name")
    k = sub.add_parser("check")
    k.add_argument("team", type=Path)
    sub.add_parser("verify")
    args = p.parse_args()
    if args.cmd == "char":
        _show(character(args.name, args.eidolon))
    elif args.cmd == "cone":
        _show(light_cone(args.name, args.s))
    elif args.cmd == "set":
        _show(relic_set(args.name))
    elif args.cmd == "verify":
        bad = verify()
        print("All data files match MANIFEST.json" if not bad else f"Changed: {bad}")
    else:
        gaps = coverage(json.loads(args.team.read_text(encoding="utf-8")))
        if not gaps:
            print("Every effect in this team is modeled.")
        for g in gaps:
            print("NOT MODELED:", g)
        raise SystemExit(1 if gaps else 0)


if __name__ == "__main__":
    main()
