"""Condense the release's five-star affixes. Combat stats use unrounded values."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from .release_map import Files, REV
else:
    from release_map import Files, REV

OUTPUT = Path(__file__).resolve().parents[1] / "solver" / "data" / "relic_params.json"


def build(files):
    def table(name):
        return files.data("ExcelOutput/Relic" + name + ".json")

    mains = [{} for _ in range(6)]
    for a in table("MainAffixConfig"):
        slot = a["GroupID"] - 51
        if 0 <= slot < len(mains):
            mains[slot][a["Property"]] = [a[k]["Value"] for k in ("BaseValue", "LevelAdd")]
    subs = {a["Property"]: [a["BaseValue"]["Value"], a["StepValue"]["Value"], a["StepNum"]]
            for a in table("SubAffixConfig") if a["GroupID"] == 5}
    # Default priorities are a starting point, not restrictions on equippable pieces.
    weights = {str(a["AvatarID"]): {k: v for k, v in a.items() if k != "AvatarID"}
               for a in table("SubAffixAvatarValue")}
    if len(subs) != 12 or [len(row) for row in mains] != [1, 1, 7, 4, 10, 5]:
        raise ValueError("Unexpected five-star affix schema")
    return dict(revision=REV, mains=mains, subs=subs, weights=weights)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    payload = build(Files(args.offline))
    text = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != text:
            raise SystemExit("relic_params.json differs from the pinned tables")
    else:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(REV, len(payload["weights"]), "avatar priorities")


if __name__ == "__main__":
    main()
