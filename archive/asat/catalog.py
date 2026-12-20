"""Curated 4+2 choices. Filter whole set families before expanding slot combinations."""

import json
from itertools import product
from pathlib import Path

from profiles import need
from rolls import SLOTS


def load(path=Path(__file__).with_name("catalog.json")):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    for key in data["characters"]:
        pairs(data, key)
    return data


def pairs(db, profile):
    need(profile in db["characters"], f"No set profile for {profile}")
    c = db["characters"][profile]
    planars = []
    for key in c["planars"]:
        if key.startswith("@"):
            name = key[1:]
            need(name in db["groups"], f"Unknown planar group {name}")
            planars.extend(db["groups"][name])
        else:
            planars.append(key)
    need(c["caverns"] and set(c["caverns"]) <= set(db["caverns"]), f"Bad cavern list for {profile}")
    need(planars and set(planars) <= set(db["planars"]), f"Bad planar list for {profile}")
    return tuple(product(dict.fromkeys(c["caverns"]), dict.fromkeys(planars)))


def matching(db, profile, slots, pieces):
    """Yield only complete slot groups with all four cavern and both planar pieces."""
    need(len(slots) == len(SLOTS), "Expected six inventory slots")
    index = []
    for ids in slots:
        by_set = {}
        for key in ids:
            by_set.setdefault(pieces[key][0]["set"], []).append(key)
        index.append(by_set)
    for r, p in pairs(db, profile):
        names = [db["caverns"][r]["name"]] * 4 + [db["planars"][p]["name"]] * 2
        groups = tuple(block.get(name, []) for block, name in zip(index, names))
        if all(groups):
            yield groups


def families(orders, pieces, profiles, db=None):
    db = db if db is not None else load()
    result = {}
    for who, slots in orders.items():
        if who not in profiles:
            result[who] = [slots]
            continue
        groups = list(matching(db, profiles[who], slots, pieces))
        need(groups, f"No complete approved 4+2 for {who}")
        result[who] = groups
    return result


if __name__ == "__main__":
    db = load()
    for key, c in db["characters"].items():
        print(c["name"])
        for r, p in pairs(db, key):
            print("  ", db["caverns"][r]["name"], "+", db["planars"][p]["name"])
