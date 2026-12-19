"""Derive a build file for a different eidolon / light cone setup from showcase.json.

Relics are held fixed. Each displayed stat is split as
    shown = (character base + cone base) * multiplier,
with the multiplier inferred from the showcase card. Swapping a cone replaces its
base stat and removes or adds its own percent bonus. Flat substats are folded into
the multiplier, which is the main approximation (logged in "assumptions").

    python make_account.py --out account.json
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path

import catalog
from encounter import FILE

MUSHY = "Mushy Shroomy's Adventures"
CITY = "Welcome to the Cosmic City"
DEFAULT = {  # unit index: (eidolon, cone, superimposition)
    0: (2, CITY, 1),
    1: (0, MUSHY, 5),
    2: (0, MUSHY, 5),
    3: (0, MUSHY, 5),
}
NAMES = ("Silver Wolf LV.999", "Yao Guang", "Pearl", "Aeon ★ Aha")


def rebase(build, setup=DEFAULT):
    b = deepcopy(build)
    notes = []
    for i, (eidolon, cone, s) in setup.items():
        u = b["units"][i]
        char = catalog.character(NAMES[i])["base_stats"]
        old = catalog.light_cone(u["cone"], u["superimposition"])
        new = catalog.light_cone(cone, s)
        for key, stat in (("hp", "hp"), ("atk", "atk"), ("defense", "def")):
            shown = u[key]
            mult = shown / (char[stat] + old["base_stats"][stat])
            if stat == "def":
                mult -= old["flat_stats"].get("DefenceAddedRatio", 0)
                mult += new["flat_stats"].get("DefenceAddedRatio", 0)
            u[key] = round((char[stat] + new["base_stats"][stat]) * mult, 1)
        spd = u["speed"]
        spd -= char["spd"] * old["flat_stats"].get("SpeedAddedRatio", 0)
        spd += char["spd"] * new["flat_stats"].get("SpeedAddedRatio", 0)
        if "BaseSpeed" in old["flat_stats"]:
            # Base SPD from the cone is multiplied by the unit's SPD percent (Aha 12%).
            spd -= old["flat_stats"]["BaseSpeed"] * 1.12
            notes.append("Aha: removed 12 base SPD at an assumed 12% SPD multiplier")
        # Cards show floored SPD; the search's --speed choice supplies the fraction.
        u["speed"] = int(spd)
        notes.append(f"{u['name']}: combat SPD estimated {spd:.2f}, card shows {int(spd)}")
        u["crit_rate"] = round(u["crit_rate"] - old["flat_stats"].get("CriticalChanceBase", 0)
                               + new["flat_stats"].get("CriticalChanceBase", 0), 4)
        if old["name"] == "When She Decided to See":
            u["err"] = round(u["err"] - 0.12, 9)
        u.update(eidolon=eidolon, cone=new["name"], superimposition=s)
    b["name"] = "Account: SW999 E2 + Cosmic City S1, others E0 + Mushy S5"
    notes.append("Relics and substats copied from HoS's cards; flat substats folded into the stat multiplier")
    b["assumptions"] = notes
    return b


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.resolve() == FILE:
        p.error("Write a separate file; showcase.json is the HoS benchmark")
    build = rebase(json.loads(FILE.read_text(encoding="utf-8")))
    args.out.write_text(json.dumps(build, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for u in build["units"]:
        print(f"{u['name']:20s} E{u['eidolon']} {u['cone']} S{u['superimposition']}: "
              f"HP {u['hp']} ATK {u['atk']} DEF {u['defense']} SPD {u['speed']} "
              f"CR {u['crit_rate']} ERR {u['err']}")


if __name__ == "__main__":
    main()
