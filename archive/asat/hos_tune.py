"""Sweep one speed substat at a time for the HoS opening benchmark."""

import argparse
import csv
import sys
from dataclasses import replace

from hos import NAMES, A, Build, Plan, search

FILMED = Plan("skill YG", "basic", A, "skill Pearl")
BEST_BASE = Plan("skill YG", "basic", A, "skill SW")


def edits(base, rolls=(2, 2.3, 2.6)):
    yield "Base", 0, base
    for slot, name in enumerate(NAMES):
        for roll in rolls:
            for delta in (-roll, roll):
                speed = list(base.speed)
                speed[slot] = round(speed[slot] + delta, 5)
                yield name, delta, replace(base, speed=tuple(speed))


def sweep(base=Build(), rolls=(2, 2.3, 2.6), full=False):
    # The two nominated opening policies have the same adaptive suffix.
    # Use --full to optimize over all 56 opening policies on every edit.
    candidates = None if full else [FILMED, BEST_BASE]
    for name, delta, b in edits(base, rolls):
        rows = search(b, candidates=candidates)
        best = rows[0]
        filmed = next(r for r in rows if r.plan == FILMED)
        yield (
            name,
            delta,
            *b.speed,
            round(b.instant, 4),
            filmed.hits,
            best.hits,
            best.total,
            round(100 * best.hits / best.total, 5),
            round(best.mean, 4) if best.hits else "",
            str(best.plan),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        (
            "slot",
            "delta",
            "SW",
            "YG",
            "Pearl",
            "Aha",
            "Instant",
            "film_prefix",
            "best",
            "total",
            "uniform_target_percent",
            "mean_success_AV",
            "best_prefix",
        )
    )
    writer.writerows(sweep(full=args.full))


if __name__ == "__main__":
    main()
