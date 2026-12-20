"""Max-trace, selected-version coefficients. All identifiers are strings on disk."""
from __future__ import annotations

from collections import Counter
from functools import cache
import json
from pathlib import Path

DATA = Path(__file__).with_name("data")


@cache
def table(name):
    return json.loads((DATA / "starrailres" / f"{name}.json").read_text(encoding="utf-8"))


@cache
def numeric():
    return json.loads((DATA / "kit_params.json").read_text(encoding="utf-8"))


@cache
def version(cid):
    # A 1 prefix alone is insufficient. Memosprites also have IDs like 1140701.
    cid = str(cid)
    return "1" + cid if ("1" + cid + "01") in table("character_ranks") else cid


@cache
def skill_key(cid, sid):
    cid, sid = str(cid), str(sid)
    if len(sid) <= 2:
        return version(cid) + sid.zfill(2)
    if len(sid) == len(cid) + 2 and sid.startswith(cid):
        return version(cid) + sid[-2:]
    return sid


@cache
def trees(cid):
    who = table("characters")[str(cid)]
    raw = table("character_skill_trees")
    return tuple(raw[x] for x in who["skill_trees"] if x.startswith(version(cid)) and x in raw)


@cache
def levels(cid, eidolon):
    learned = {}
    for point in trees(cid):
        for item in point.get("level_up_skills", []):
            key = item["id"]
            learned[key] = max(learned.get(key, 1), point["max_level"])
    plus = Counter()
    for n in range(1, eidolon + 1):
        rank = table("character_ranks")[version(cid) + f"{n:02}"]
        for entry in rank.get("level_up_skills", []):
            plus[entry["id"]] += entry["num"]
    return {key: level + plus[key] for key, level in learned.items()}


@cache
def skill_level(cid, eidolon, sid):
    return levels(cid, eidolon).get(skill_key(cid, sid), 1)


@cache
def params(cid, eidolon, sid, level=None):
    key = skill_key(cid, sid)
    rows = table("character_skills")[key]["params"]
    if not rows:
        return ()
    lvl = level or skill_level(cid, eidolon, key)
    if not 1 <= lvl <= len(rows):
        raise ValueError(f"{cid} E{eidolon} {key} level {lvl} outside 1..{len(rows)}")
    return tuple(rows[lvl - 1])


@cache
def rank(cid, n, index=0):
    key = version(cid) + f"{n:02}"
    values = numeric()["ranks"].get(key, ())
    return values[index] if 0 <= index < len(values) else 0.


@cache
def trace(cid, suffix, index=0):
    key = str(suffix)
    if len(key) <= 3:
        key = version(cid) + key.zfill(3)
    elif len(key) == len(str(cid)) + 3 and key.startswith(str(cid)):
        key = version(cid) + key[-3:]
    return table("character_skill_trees")[key]["params"][-1][index]


@cache
def attack_info(cid, eidolon, sid):
    key = skill_key(cid, sid)
    rows = numeric()["skills"]
    return tuple(rows.get(f"{key}.{skill_level(cid, eidolon, key)}", rows.get(key, [0, 0, 0, 0])))


@cache
def aggro(cid):
    return numeric()["aggro"].get(str(cid), 100)
