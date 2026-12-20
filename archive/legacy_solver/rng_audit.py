"""Which random outcomes does a found route actually need?

Replays the route's exact decisions while changing ONE random outcome at a time:
  - each single-target pick (Mocked Gaze etc.) forced to every other target,
  - each hit's action delay flipped (5% <-> 10%),
  - each enemy event fully rerolled (targets + delays together), several ways,
  - the player stream (crits, Enhanced Basic sub-rolls) rerolled, several ways.
An outcome "matters" if changing it makes the fixed route fail. One-at-a-time
changes miss combinations; the open-loop clear rate covers those.

    python rng_audit.py ../account/w48.local.json --out rng_audit.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import blind
from encounter import NAMES, Battle


def replay(report, overrides=None, flips=(), gaze=(), log=None):
    cfg = report["config"]
    x = Battle(report["build"], report["seed"], target=report["first"], speed=cfg["speed"],
               mode=cfg["mode"], technique=cfg["technique"], gaze=tuple(gaze), record=True)
    x.overrides = dict(overrides or {})
    x.flips = frozenset(flips)
    if log is not None:
        plain = x.stream

        def stream(*key):
            log.append(key)
            return plain(*key)

        x.stream = stream
    menu = x.settle()
    for raw in report["decisions"]:
        a = tuple(raw)
        if a not in menu:
            return False, x, "blocked"
        x.step(a)
        menu = x.settle()
    return blind.victory(x), x, "clear" if blind.victory(x) else "short"


def audit(report, rerolls=20, player=50):
    keys = []
    ok, base, _ = replay(report, log=keys)
    if not ok:
        raise SystemExit("Route does not clear in its own world")
    hits = base.hit_log
    out = dict(picks=[], delays=[], events=[], player=None)

    # Single-target picks.
    for n, chosen in enumerate(base.singles):
        live = [i for i in range(4)]
        row = dict(n=n, chosen=NAMES[chosen], av=None, alternatives={})
        for t in live:
            if t == chosen:
                continue
            forced = [None] * n + [t]
            try:
                good, _, why = replay(report, gaze=forced)
            except ValueError:
                continue
            row["alternatives"][NAMES[t]] = why
        out["picks"].append(row)

    # Individual hit delays.
    for n, h in enumerate(hits):
        good, _, why = replay(report, flips=(n,))
        out["delays"].append(dict(n=n, av=h["av"], move=h["move"], target=h["target"],
                                  delay=h["delay"], flipped=why))

    # Whole enemy events and env choices.
    seen = []
    for key in keys:
        if key[0] in ("clock", "enter", "choice", "gaze", "hit") and key not in seen:
            seen.append(key)
    for key in seen:
        results = [replay(report, overrides={key: 10_000 + j})[2] for j in range(rerolls)]
        out["events"].append(dict(key=list(key), clears=results.count("clear"), tries=rerolls,
                                  blocked=results.count("blocked")))

    results = [replay(report, overrides={("player",): 20_000 + j})[2] for j in range(player)]
    out["player"] = dict(clears=results.count("clear"), tries=player)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("report", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    data = audit(json.loads(args.report.read_text(encoding="utf-8")))
    args.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    bad = [d for d in data["delays"] if d["flipped"] != "clear"]
    print(f"delays that matter: {len(bad)}/{len(data['delays'])}")
    for d in bad:
        print("  ", d)
    for r in data["picks"]:
        print("pick", r)
    for e in data["events"]:
        print("event", e)
    print("player", data["player"])


if __name__ == "__main__":
    main()
