"""Counterfactuals on a *found* path. This module is never imported by the search."""

import argparse
import json
from itertools import product
from pathlib import Path

import blind
from encounter import NAMES, YG, Battle, P, put


class Probe(Battle):
    muted = None

    def hit(self, targets, energy, damage, label):
        n = self.hit_count
        before = self.energy
        start = len(self.hit_log)
        super().hit(targets, energy, damage, label)
        for row in self.hit_log[start:]:
            row["event"] = n
        if self.muted and self.muted[0] == n:
            i = self.muted[1]
            self.energy = put(self.energy, i, before[i])

    def step(self, a):
        self.commands.append(a)
        super().step(a)


def run(report):
    cfg = report["config"]

    def fresh(gaze, muted=None):
        x = Probe(
            report["build"],
            report["seed"],
            target=report["first"],
            record=True,
            speed=cfg["speed"],
            mode=cfg["mode"],
            technique=cfg["technique"],
            gaze=gaze,
        )
        x.commands = []
        x.muted = muted
        return x

    base = fresh(cfg["gaze"])
    menu = base.settle()
    for raw in report["decisions"]:
        a = tuple(raw)
        if a not in menu:
            raise ValueError("Could not reproduce baseline decisions")
        base.step(a)
        menu = base.settle()
    if not blind.victory(base) or json.loads(json.dumps(base.history)) != report["history"]:
        raise ValueError("Run a fresh, successful search with this code version first")

    def retry(gaze, muted=None):
        s = fresh(gaze, muted)

        def result(status, cmd=None):
            actor = cmd[0] if cmd and cmd[0] >= 0 else None
            return dict(
                status=status,
                av=round(s.t, 6),
                phase=s.phase,
                blocked=cmd,
                energy=s.energy[actor] if actor in (YG, P) else None,
            )

        for cmd in base.commands:
            if blind.victory(s):
                break
            if cmd not in s.menu():
                return result("blocked", cmd)
            s.step(cmd)
        return result("clear" if blind.victory(s) else "unfinished")

    n = len(base.singles)
    if n > 5:
        raise ValueError("More than 1,024 target combinations. Narrow the diagnostic.")
    rows = [
        dict(targets=[NAMES[i] for i in targets], **retry(targets))
        for targets in product(range(4), repeat=n)
    ]
    energy = []
    for h in base.hit_log:
        if h["after"] > h["before"]:
            i = NAMES.index(h["target"])
            alt = retry(base.singles, (h["event"], i))
            energy.append(dict(hit=h, result=alt))
    return dict(
        scope="Same commands including forced steps. All other seeds fixed. A blocked command does not exclude recovery with a different rotation.",
        seed=report["seed"],
        baseline=[NAMES[i] for i in base.singles],
        target_successes=sum(r["status"] == "clear" for r in rows),
        target_combinations=len(rows),
        gaze=rows,
        remove_one_hit_energy=energy,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    data = run(json.loads(args.report.read_text(encoding="utf-8")))
    print(
        f"Gaze combinations preserving clear: {data['target_successes']}/{data['target_combinations']}"
    )
    for r in data["remove_one_hit_energy"]:
        if r["result"]["status"] != "clear":
            h = r["hit"]
            print(
                f"Lost clear after removing {h['target']} energy from {h['move']} at {h['av']} AV: {r['result']}"
            )
    if args.out:
        if args.out.suffix.lower() != ".json" or args.out.resolve() == args.report.resolve():
            p.error("Specify a separate output JSON file")
        args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
