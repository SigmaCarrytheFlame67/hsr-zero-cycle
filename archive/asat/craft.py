"""Build a small, deterministic hypothetical inventory for relic searches."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from . import rolls
else:
    import rolls


STYLES = ("atk", "hp", "defense", "support")
DEFAULT = dict(style="atk", lines=3, tier=1, speed_rolls=1)


def generate(template=None):
    """Create candidate pieces using fixed roll tiers and a substat priority."""
    if template is None:
        template = {}
    if not isinstance(template, dict) or set(template) - set(DEFAULT) - {"mains", "priority"}:
        raise ValueError("Expected a template with known fields, see CRAFT.md")
    config = DEFAULT | template
    style, lines = config["style"], config["lines"]
    tier, speed = config["tier"], config["speed_rolls"]
    if style not in STYLES:
        raise ValueError(f"Choose a style from {STYLES}")
    for name, value, choices in (
        ("lines", lines, (3, 4)),
        ("tier", tier, (0, 1, 2)),
        ("speed_rolls", speed, range(0, 3 + lines)),
    ):
        if type(value) is not int or value not in choices:
            raise ValueError(f"Invalid {name} for this roll budget")

    support = style == "support"
    stat = "hp" if support else style
    scaling = stat + "_pct"
    mains = {
        "head": ["hp"],
        "hands": ["atk"],
        "body": ["hp_pct", "defense_pct"] if support else ["crit_rate", "crit_dmg"],
        "feet": [scaling, "speed"],
        "sphere": ["defense_pct" if support else "dmg_bonus"],
        "rope": [scaling, "err"],
    }
    custom = config.get("mains", {})
    if not isinstance(custom, dict) or set(custom) - set(rolls.SLOTS):
        raise ValueError("mains must map valid slots to lists of main stats")
    mains.update(custom)
    default_priority = (
        ["hp_pct", "defense_pct", "effect_res", "hp", "defense"]
        if support
        else ["crit_rate", "crit_dmg", scaling, stat, "effect_res"]
    )
    priority = config.get("priority", default_priority)
    if (
        not isinstance(priority, list)
        or any(k not in rolls.SUB_STATS or k == "speed" for k in priority)
        or len(priority) != len(set(priority))
    ):
        raise ValueError("priority must list distinct non-speed substat keys")

    demo = Path(__file__).with_name("demo_relics.json")
    sets = {r["slot"]: r["set"] for r in json.loads(demo.read_text(encoding="utf-8"))["pieces"]}
    pieces = []
    for slot in rolls.SLOTS:
        options = mains[slot]
        if (
            not isinstance(options, list)
            or not options
            or any(k not in rolls.MAIN_STATS[slot] for k in options)
            or len(set(options)) != len(options)
        ):
            raise ValueError(f"Supply distinct legal main stats for {slot}")
        for main in options:
            subs = {"speed": [tier] * speed} if speed and main != "speed" else {}
            picks = [k for k in priority if k != main][: 4 - len(subs)]
            if len(picks) + len(subs) < 4:
                raise ValueError(f"Too few eligible substats for {slot} with {main}")
            subs.update({k: [tier] for k in picks})
            # After speed and initial rolls, alternate between two priorities.
            left = lines + 5 - sum(map(len, subs.values()))
            for i in range(left):
                subs[picks[i % 2]].append(tier)
            piece = dict(
                id=f"{style}-{slot}-{main}", slot=slot, set=sets[slot], main=main, subs=subs
            )
            rolls.stats(piece)
            pieces.append(piece)
    return {"pieces": pieces}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, help="JSON template, see CRAFT.md")
    parser.add_argument("--style", choices=STYLES)
    parser.add_argument("--lines", type=int, choices=(3, 4))
    parser.add_argument("--tier", type=int, choices=(0, 1, 2))
    parser.add_argument(
        "--speed-rolls", type=int, help="Rolls per eligible piece, including initial"
    )
    parser.add_argument("-o", "--output", type=Path, help="Write JSON here, default stdout")
    args = parser.parse_args()
    try:
        template = (
            json.loads(args.template.read_text(encoding="utf-8-sig")) if args.template else {}
        )
        if not isinstance(template, dict):
            raise ValueError("The template must be a JSON object")
        template.update({k: v for k, v in vars(args).items() if k in DEFAULT and v is not None})
        result = json.dumps(generate(template), indent=2) + "\n"
        if args.output:
            args.output.write_text(result, encoding="utf-8")
        else:
            print(result, end="")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
