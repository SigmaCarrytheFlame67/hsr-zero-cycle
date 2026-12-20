"""Inspect card legality and test the single-piece hypothesis in docs/moc."""
from math import ceil, floor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
from moc_gear import CLOCKS, ENTRY_HP, HITS, T, candidates, countdowns, incoming, pieces, team
from relic_builds import SLOTS, NAMES


def main():
    original, example = team(), team(alternate=True)
    print("Shown build cards")
    for slot, unit in enumerate(original):
        rolls = "/".join(str(p.rolls) for p in pieces(slot).pieces)
        print(f"{unit.name:34} {rolls:12} {unit.panel_spd:7.3f} SPD  "
              f"{unit.hp:8.3f} HP  {unit.defense:8.3f} DEF")
    print(f"\nTingyun at entry  {ENTRY_HP} HP observed, {floor(original[T].hp)} on card")
    early = list(candidates())
    print(f"{len(early)} possible HP/SPD/DEF allocations after wave one")
    for c in early:
        hud = [floor(v) for v in incoming(c.hp, c.defense)]
        print(f"{SLOTS[c.slot]}  {c.spd:.3f} SPD  {c.defense:.6f} DEF  {hud}")
    keep = list(candidates(len(CLOCKS), len(HITS)))
    print(f"{len(keep)} still possible after both waves")
    for c in keep:
        print(SLOTS[c.slot], [(NAMES[l.stat], round(l.value, 8)) for l in c.lines])
    print("\n                             HUD  card  example")
    for (time, actual, description), card, alt in zip(
            CLOCKS, countdowns(original), countdowns(example), strict=True):
        print(f"{time} {description:23} {actual:3}  {ceil(card):4}  {ceil(alt):7}")
    for (time, *_, actual), card, alt in zip(
            HITS, incoming(original[T].hp, original[T].defense),
            incoming(example[T].hp, example[T].defense), strict=True):
        print(f"{time} {'HP after hit':22} {actual:4}  {floor(card):4}  {floor(alt):7}")
    print("The two unconstrained substats and upgrade order are unknown.")


if __name__ == "__main__":
    main()
