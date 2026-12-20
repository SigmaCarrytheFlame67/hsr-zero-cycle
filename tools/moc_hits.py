"""Vary one enemy decision at a time on the published Hoolay plans."""
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))
from moc import MocSim
from moc_builds import H, W, R, T, team
from moc_data import WOLF_1, WOLF_2
from moc_search import follow, load
from moc_stage import ALLY_NAMES, NAMES

TARGETS = (H, W, R, R + 10, T)


def shadow(units, seed, path):
    for slot in TARGETS:
        sim = MocSim(units, seed=seed, pins=(slot,), record=False)
        _, completed, _ = follow(sim, path)
        if sim.victory:
            outcome = "Clear"
        elif sim.stop:
            outcome = f"{sim.stop}, Mem {100 * sim.kits[R].charge:.0f}%"
        elif completed == 9:
            outcome = f"Trailblazer {sim.energy[R]:.3f}/160"
        else:
            outcome = "Next input unavailable"
        print(f"  {ALLY_NAMES[slot]:3}  {completed:2} inputs  {outcome}")


def wolf(units, route, path, seeds):
    print(f"Route {route} · first wolf species and target · conditional on previously winning seeds")
    for wolf_id in (WOLF_1, WOLF_2):
        for slot in TARGETS:
            outcomes = Counter()
            for seed in seeds:
                sim = MocSim(units, seed=seed, pins=(None, slot), wolves=(wolf_id,), record=False)
                _, n, _ = follow(sim, path)
                outcomes["Clear" if sim.victory else f"Stopped after {n}"] += 1
            text = " · ".join(f"{v} {k}" for k, v in outcomes.most_common())
            print(f"  {NAMES[wolf_id]:9} → {ALLY_NAMES[slot]:3}  {text}")


def main():
    units = team()
    for seed in (186, 1, 16, 181, 28):
        data, path = load(ROOT / "docs" / "moc" / f"card-{seed}.json")
        print(f"Route {seed} · Decaying Shadow target on the original seed")
        shadow(units, seed, path)
        if seed in (1, 186):
            wolf(units, seed, path, [seed, *data["verification"]["wins"]])
    print("These are target overrides on selected seeds. Outcome counts do not estimate clear odds.")


if __name__ == "__main__":
    main()
