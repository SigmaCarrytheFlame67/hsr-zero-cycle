"""Compare the four fixed-investment profiles for the Asat opening only."""

import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import catalog
import settings
from hos import Build, search
from profiles import need
from relics import assignments, inventory
from zero import read

HERE = Path(__file__).resolve().parent
KEYS = ("sw999", "yao_guang", "pearl", "aha")
FIXED = ((21065, 5), (23054, 1), (23055, 1), (23065, 1))


def cases(team, stage, pool):
    db = catalog.load()
    need(
        team["level"] == team["cone_level"] == 80 and team["traces"] == "max",
        "Use level 80 and max traces",
    )
    units = team["units"]
    need(tuple(u["profile"] for u in units) == KEYS, "Use SW999, Yao Guang, Pearl, Aha in order")
    need(
        tuple((u["cone_id"], u["superimposition"]) for u in units) == FIXED,
        "Unmodeled cone or superimposition",
    )
    need(units[0]["eidolon"] == 0, "This opening model requires E0 SW999")
    pick = stage.get("selected_buff")
    need(
        pick in {x["id"] for x in stage["buffs"]},
        "Choose --buff " + ", ".join(f"{x['name']} ({x['id']})" for x in stage["buffs"]),
    )
    bases = {k: dict(hp=0, atk=0, defense=0, speed=u["base_speed"]) for k, u in zip(KEYS, units)}
    pieces, orders = inventory(bases, pool)
    groups = catalog.families(orders, pieces, {k: k for k in KEYS}, db)
    lookup = {v["name"]: k for table in ("caverns", "planars") for k, v in db[table].items()}
    for plan in assignments(orders, groups=groups):
        sets = {}
        speeds = []
        err = []
        for key, u in zip(KEYS, units):
            keys = plan[key]
            c, p = (lookup[pieces[keys[j]][0]["set"]] for j in (0, 4))
            sets[key] = (c, p)
            cavern, planar = db["caverns"][c], db["planars"][p]
            bonus = Counter()
            for item in keys:
                bonus.update(pieces[item][1])
            base = u["base_speed"] + u.get("cone_base_speed", 0)
            speed = base * (
                1
                + u.get("cone_speed_pct", 0)
                + cavern.get("speed_pct", 0)
                + planar.get("speed_pct", 0)
            )
            speed += u["trace_speed"] + team["entry_speed"] + bonus["speed"]
            speeds.append(round(speed, 6))
            err.append(bonus["err"] + (0 if p == "vonwacq" else planar.get("err", 0)))
        need(
            sets["sw999"] == ("magical_girl", "punklorde")
            and sets["yao_guang"] == ("diviner", "lushaka")
            and sets["aha"] == ("dreamlit", "joy"),
            "A new set requires a timing rule in party.py",
        )
        c, p = sets["pearl"]
        need(
            c in ("eagle", "dreamlit")
            and p in ("vonwacq", "keel", "lushaka", "penacony", "converging"),
            "Unknown Pearl kit",
        )
        need(speeds[3] - team["entry_speed"] >= 125, "Aha planar's entry condition requires review")
        b = Build(
            speed=tuple(speeds),
            pearl_e=units[2]["eidolon"],
            yao_e=units[1]["eidolon"],
            aha_e=units[3]["eidolon"],
            stage_buff=pick,
            yao_err=err[1],
            pearl_err=err[2],
            pearl_vonwacq=p == "vonwacq",
            pearl_eagle=c == "eagle",
            instant_base=base if settings.effective(team)["aha"] else 80,
        )
        yield plan, sets, b


def compare(team, stage, pool, limit=100):
    start = perf_counter()
    rows = []
    cache = {}
    cut = False
    for plan, sets, b in cases(team, stage, pool):
        if len(rows) >= limit:
            cut = True
            break
        row = dict(pieces=plan, sets=sets, speed=b.speed, instant_av=10000 / b.instant, err=b.rates)
        rows.append(row)
        try:
            b.check()
        except ValueError as e:
            row.update(status="UNSUPPORTED", reason=str(e))
            continue
        if b not in cache:
            cache[b] = search(b)[0]
        score = cache[b]
        row.update(
            status="SCORED",
            covered=score.hits,
            total=score.total,
            opening=str(score.plan) if score.hits else None,
            example=list(score.example[1].state.log) if score.example else [],
        )
    need(rows, "No disjoint legal party allocation")
    rows.sort(key=lambda x: -x.get("covered", -1))
    return dict(
        scope="First SW enhanced basic only, restricted openings, not a full clear",
        settings=settings.summary(team, stage),
        investment=team["units"],
        checked=len(rows),
        distinct=len(cache),
        limit_reached=cut,
        seconds=round(perf_counter() - start, 4),
        rows=rows,
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    settings.add_arguments(ap)
    ap.add_argument("--relics", type=Path, default=HERE / "hos_pool.json")
    ap.add_argument("--team", type=Path, default=HERE / "hos_team.json")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    try:
        stage_path = HERE / "asat.json"
        if args.out and args.out.resolve() in {
            stage_path,
            args.relics.resolve(),
            args.team.resolve(),
        }:
            ap.error("Use a separate output file")
        team, stage = settings.configure(read(args.team), read(stage_path), args)
        r = compare(team, stage, read(args.relics), args.limit)
    except (OSError, TypeError, KeyError, ValueError) as e:
        ap.error(str(e))
    print(r["scope"])
    print(json.dumps(r["settings"]))
    print(
        f"{r['checked']} builds | {r['distinct']} distinct timing and energy profiles | {r['seconds']} s"
    )
    if r["limit_reached"]:
        print("Incomplete inventory search")
    for row in r["rows"]:
        score = f"{row['covered']}/{row['total']}" if "covered" in row else row["reason"]
        print("Pearl", *row["sets"]["pearl"], " | SPD", row["speed"], "|", score)
    if r["rows"][0].get("covered"):
        print("One leading prefix", r["rows"][0]["opening"])
    if args.out:
        args.out.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
