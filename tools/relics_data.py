"""Rebuild the offline Auto SPD data for Rust from the local Python tables."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "solver/engine/relics/data.json"
sys.path.insert(0, str(ROOT / "solver"))

import relic_builds as r
import roster


def props(rows):
    return [[row["type"], row["value"]] for row in rows]


def dataset():
    characters = {}
    for char in roster.all_characters():
        cid = char["id"]
        base = char["base_stats"]
        stats = Counter(char["trace_stats"])
        stats[r.CR] += base["crit_rate"]
        stats[r.CD] += base["crit_dmg"]
        characters[cid] = dict(
            name=char["name"], path=char["path"], element=char["element"],
            max_energy=char["max_energy"] or 0, hp_scaling=bool(char.get("hp_scaling")),
            base=[base[k] for k in ("hp", "atk", "def", "spd")],
            trace=list(stats.items()), panel=char["default_panel"],
            weights=r.DATA["weights"].get(cid, {}),
        )

    ranks = roster._table("light_cone_ranks")
    cones = {}
    for cone in roster.all_light_cones():
        cid = cone["id"]
        base = cone["base_stats"]
        rank = ranks.get(cid, {})
        cones[cid] = dict(name=cone["name"], path=cone["path"],
                          base=[base[k] for k in ("hp", "atk", "def")],
                          props=[props(tier) for tier in (rank.get("properties") or [])])
        if cid in ("23058", "23065"):
            cones[cid]["params"] = rank["params"]

    sets = {}
    for group in roster.all_relic_sets():
        for item in group:
            sid = item["id"]
            tiers = roster._table("relic_sets")[sid]["properties"]
            sets[sid] = dict(name=item["name"], kind=item["kind"],
                             props=props(row for tier in tiers for row in tier))
    sets["mixed"] = dict(name="Mixed planars", kind="planar", props=[])

    return dict(characters=characters, cones=cones, sets=sets, mains=r.MAINS,
                subs=r.SUBS, labels=r.NAMES, aliases=r.LOOKUP)


def encode():
    # One record per line keeps future mechanical patches easy to review.
    data = dataset()

    def pack(obj):
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

    fields = []
    for k, obj in data.items():
        if k in ("characters", "sets", "cones"):
            body = ",\n".join(f"    {pack(id_)}:{pack(entry)}" for id_, entry in sorted(obj.items()))
            fields.append(f"  {pack(k)}:{{\n{body}\n  }}")
        else:
            fields.append(f"  {pack(k)}:{pack(obj)}")
    return "{\n" + ",\n".join(fields) + "\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = encode()
    if args.check:
        if OUT.read_text(encoding="utf-8") != content:
            raise SystemExit("Offline relic data is stale. Run python tools/relics_data.py")
    else:
        OUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"{OUT.name} matches the Python roster and relic parameters")


if __name__ == "__main__":
    main()
