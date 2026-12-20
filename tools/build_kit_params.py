"""Extract numeric kit constants absent from StarRailRes at the pinned release."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from .release_map import Files, REV
else:
    from release_map import Files, REV

OUTPUT = Path(__file__).resolve().parents[1] / "solver" / "data" / "kit_params.json"


def build(files):
    def read(key):
        return (files.data("ExcelOutput/" + key + ".json") +
                files.data("ExcelOutput/" + key + "LD.json"))

    def nums(row, key):
        return [x.get("Value", 0) for x in row.get(key, [])]

    skills = {}
    for row in read("AvatarSkillConfig"):
        sid = str(row["SkillID"])
        record = [row.get("SPBase", {}).get("Value", 0), *nums(row, "ShowStanceList")]
        if sid not in skills:
            skills[sid] = record
        elif skills[sid] != record:
            # Enhanced skill variants may override displayed values at a different level.
            skills[f"{sid}.{row['Level']}"] = record
    return dict(revision=REV,
                ranks={str(r["RankID"]): nums(r, "Param") for r in read("AvatarRankConfig") if r["Param"]},
                aggro={str(r["AvatarID"]): r["BaseAggro"]["Value"] for r in read("AvatarPromotionConfig")
                       if r.get("Promotion") == 6},
                skills=skills)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build(Files(args.offline))
    text = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != text:
            raise SystemExit("kit_params.json differs from pinned data")
    else:
        OUTPUT.write_text(text, encoding="utf-8")
    print(REV, *(f"{len(payload[key])} {key}" for key in ("aggro", "ranks", "skills")))


if __name__ == "__main__":
    main()
