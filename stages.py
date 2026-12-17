"""Validate encounter data, compile phase-relative clocks and check video labels.

All times are action values (AV). A phase entry in a simulation, not its
reference film timestamp, anchors every compiled clock. See STAGES.md.
"""

import argparse
import json
import math
from pathlib import Path

_STAGE = {
    "name",
    "phases",
    "deadline",
    "unsupported",
    "notes",
    "source",
    "metadata",
    "buffs",
    "selected_buff",
}
_PHASE = {
    "new_wave",
    "name",
    "hp",
    "enemy_level",
    "resistance",
    "broken",
    "reduction",
    "vulnerability",
    "kill_energy",
    "events",
    "speed_scale",
    "film_start",
    "adds",
    "objective",
    "notes",
    "source",
    "metadata",
}
_TIMING = {"at", "after", "repeat", "speed", "scale", "gauge", "repeat_gauge"}
_MOVE = {
    "cc",
    "name",
    "id",
    "lock",
    "target",
    "damage",
    "hit_energy",
    "delay",
    "film",
    "notes",
    "source",
    "metadata",
} | _TIMING


def _fields(obj, allowed, path):
    if not isinstance(obj, dict):
        raise ValueError(f"{path} must be an object")
    unknown = obj.keys() - allowed
    if unknown:
        raise ValueError(f"{path} has unknown fields {sorted(unknown)}")


def _word(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must be nonempty text")
    return value


def _number(value, path, minimum=0, positive=False, maximum=None):
    if type(value) not in (int, float) or not -1e308 <= value <= 1e308:
        raise ValueError(f"{path} must be a finite number")
    if value < minimum or (positive and value <= 0):
        raise ValueError(f"{path} must be {'positive' if positive else f'>= {minimum}'}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{path} must be <= {maximum}")
    return float(value)


def _array(value, path):
    if not isinstance(value, list):
        raise ValueError(f"{path} must be a list")
    return value


def _clock(move, scale, path):
    if ("at" in move) == ("speed" in move):
        raise ValueError(f"{path} requires exactly one of at and speed")
    if "repeat" in move and "repeat_gauge" in move:
        raise ValueError(f"{path} specifies two repeat periods")
    period = _number(move.get("repeat", 0), path + ".repeat")
    if "at" in move:
        if {"scale", "gauge", "repeat_gauge"} & move.keys():
            raise ValueError(f"{path} needs speed to use gauge or scale")
        return _number(move["at"], path + ".at"), period
    spd = _number(move["speed"], path + ".speed", positive=True)
    spd *= scale * _number(move.get("scale", 1), path + ".scale", positive=True)
    full_turn = 10000 / _number(spd, path + " effective speed", positive=True)
    offset = full_turn * _number(move.get("gauge", 1), path + ".gauge")
    if "repeat_gauge" in move:
        period = full_turn * _number(move["repeat_gauge"], path + ".repeat_gauge", positive=True)
        _number(period, path + " repeat period", positive=True)
    return offset, period


def _move(raw, path):
    _fields(raw, _MOVE, path)
    name = _word(raw.get("name"), path + ".name")
    target = raw.get("target")
    if target not in ("none", "single", "blast", "aoe"):
        raise ValueError(f"{path}.target must be none, single, blast or aoe")
    if "lock" in raw and (
        type(raw["lock"]) is not int
        or raw["lock"] not in range(4)
        or target not in ("single", "blast")
    ):
        raise ValueError(f"{path}.lock needs a single/blast move and a slot from 0 to 3")
    if "id" in raw and type(raw["id"]) not in (int, str):
        raise ValueError(f"{path}.id must be a string or integer")
    energy = _number(raw.get("hit_energy"), path + ".hit_energy")
    damage = _number(raw.get("damage"), path + ".damage")
    delay = [_number(d, path + ".delay[]") for d in _array(raw.get("delay"), path + ".delay")]
    if "cc" in raw and (type(raw["cc"]) is not bool or target == "none"):
        raise ValueError("cc must be a boolean on an attack")
    if target == "none" and (energy or damage or any(delay)):
        raise ValueError(f"{path} is a clock marker and cannot apply hit effects")
    if "film" in raw:
        film = raw["film"]
        _fields(film, {"time", "remaining", "note"}, path + ".film")
        _word(film.get("time"), path + ".film.time")
        if "remaining" in film:
            _number(film["remaining"], path + ".film.remaining")
    return {
        **{k: v for k, v in raw.items() if k not in _TIMING},
        "name": name,
        "damage": damage,
        "hit_energy": energy,
        "delay": delay or [0.0],
    }


def events(phase):
    """Return (first AV, period or 0, move) tuples in stable chronological order.

    'after' references the first occurrence of an earlier declared event by
    unique name. An interval repeats the dependent move itself, not a chain.
    """
    _fields(phase, _PHASE, "phase")
    scale = _number(phase.get("speed_scale", 1), "phase.speed_scale", positive=True)
    result, starts = [], {}
    for i, raw in enumerate(_array(phase.get("events", []), "phase.events")):
        path = f"events[{i}]"
        move = _move(raw, path)
        name = move["name"]
        if name in starts:
            raise ValueError(f"{path}.name duplicates {name!r}")
        offset, period = _clock(raw, scale, path)
        if "after" in raw:
            anchor = _word(raw["after"], path + ".after")
            if anchor not in starts:
                raise ValueError(f"{path}.after must name an earlier event")
            offset += starts[anchor]
        starts[name] = _number(offset, path + " computed offset")
        if period and offset + period == offset:
            raise ValueError(f"{path} repeat period too small to advance time")
        result.append((offset, period, move))
    return tuple(sorted(result, key=lambda triple: triple[0]))


def validate(stage):
    """Return the input unchanged after validation. Unsupported data stays marked."""
    _fields(stage, _STAGE, "stage")
    _word(stage.get("name"), "name")
    deadline = _number(stage.get("deadline"), "deadline", positive=True)
    for reason in _array(stage.get("unsupported", []), "unsupported"):
        _word(reason, "unsupported[]")
    phases = _array(stage.get("phases"), "phases")
    if not phases:
        raise ValueError("phases cannot be empty")
    previous = 0
    for i, phase in enumerate(phases):
        p = f"phases[{i}]"
        _fields(phase, _PHASE, p)
        if "new_wave" in phase and type(phase["new_wave"]) is not bool:
            raise ValueError("new_wave must be a boolean")
        _number(phase.get("hp"), p + ".hp", positive=True)
        if "name" in phase:
            _word(phase["name"], p + ".name")
        if "enemy_level" in phase:
            _number(phase["enemy_level"], p + ".enemy_level", positive=True)
        if "broken" in phase and type(phase["broken"]) is not bool:
            raise ValueError(f"{p}.broken must be boolean")
        _number(phase.get("resistance", 0), p + ".resistance", minimum=-1, maximum=1)
        _number(phase.get("reduction", 0), p + ".reduction", maximum=1)
        _number(phase.get("vulnerability", 0), p + ".vulnerability", minimum=-1)
        _number(phase.get("kill_energy", 0), p + ".kill_energy")
        if phase.get("objective", "boss") not in ("boss", "all"):
            raise ValueError(f"{p}.objective must be boss or all")
        for hp in _array(phase.get("adds", []), p + ".adds"):
            _number(hp, p + ".adds[]", positive=True)
        if "film_start" in phase:
            previous = _number(phase["film_start"], p + ".film_start", previous, maximum=deadline)
        try:
            compiled = events(phase)
        except ValueError as exc:
            raise ValueError(f"{p}.{exc}") from exc
        for _, _, move in compiled:
            if "film" in move and "film_start" not in phase:
                raise ValueError(f"{p}.film_start required for film annotations")
            if move.get("film", {}).get("remaining", 0) > deadline:
                raise ValueError(f"{p} film remaining exceeds deadline")
    return stage


def _unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"duplicate JSON key {k!r}")
        obj[k] = v
    return obj


def load(path):
    return validate(
        json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
    )


def compile_stage(stage):
    """Convert speed and chain expressions to plain relative AV offsets."""
    result = []
    for phase in validate(stage)["phases"]:
        out = {k: v for k, v in phase.items() if k != "speed_scale"}
        out["events"] = [dict(move, at=t, repeat=r) for t, r, move in events(phase)]
        result.append(out)
    return {**stage, "phases": result}


def checks(stage):
    """Check first occurrences only. Missing labels produce an unscored row."""
    validate(stage)
    rows = []
    for i, phase in enumerate(stage["phases"], 1):
        for offset, _, move in events(phase):
            if "film" not in move:
                continue
            film = move["film"]
            elapsed = phase["film_start"] + offset
            predicted = math.ceil(stage["deadline"] - elapsed - 1e-9)
            seen = film.get("remaining")
            rows.append(
                dict(
                    phase=i,
                    name=move["name"],
                    time=film["time"],
                    elapsed=elapsed,
                    predicted=predicted,
                    seen=seen,
                    match=None if seen is None else predicted == seen,
                )
            )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=Path(__file__).with_name("asat.json"))
    parser.add_argument("--compile", action="store_true", help="Print a normalized JSON stage")
    args = parser.parse_args()
    try:
        stage = load(args.path)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.compile:
        print(json.dumps(compile_stage(stage), indent=2, allow_nan=False))
        return 0
    print(stage["name"])
    if stage.get("unsupported"):
        print("Clock check only. This encounter cannot certify a clear.")
    rows = checks(stage)
    print("Phase   Film   Elapsed AV  Predicted left  Seen   Result     Move")
    for r in rows:
        status = {True: "match", False: "MISMATCH", None: "unscored"}[r["match"]]
        seen = "-" if r["seen"] is None else r["seen"]
        print(
            f"{r['phase']:5} {r['time']:>6} {r['elapsed']:12.3f} {r['predicted']:15} "
            f"{seen:5}   {status:10} {r['name']}"
        )
    matched = sum(r["match"] is True for r in rows)
    scored = sum(r["match"] is not None for r in rows)
    print(f"{matched}/{scored} countdown labels matched. {len(rows) - scored} unscored.")
    return int(matched != scored)


if __name__ == "__main__":
    raise SystemExit(main())
