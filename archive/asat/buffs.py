"""Choose one explicit stage modifier and apply its static effects once."""

from copy import deepcopy

from planner import Unsupported
from profiles import allowed, checknum, need, prepare

_UNIT = ("speed", "atk", "hp", "defense", "crit_rate", "crit_dmg", "err")
_HIT = ("dmg_bonus", "elation", "def_ignore", "res_pen")
_FIELDS = " ".join(_UNIT + _HIT + ("sp",))


def select(stage):
    """Return the chosen option or None for stages with no choice mechanism."""
    need(isinstance(stage, dict), "Expected a stage object")
    if "buffs" not in stage:
        need("selected_buff" not in stage, "Stage has no buff options")
        return None
    options = stage["buffs"]
    need(isinstance(options, list) and options, "Expected a nonempty buffs list")
    by_id = {}
    for buff in options:
        allowed(buff, "id name notes source unsupported " + _FIELDS, "stage buff")
        for key in ("id", "name"):
            need(isinstance(buff.get(key), str) and buff[key].strip(), f"Check buff {key}")
        for key in ("notes", "source", "unsupported"):
            if key in buff:
                need(isinstance(buff[key], str) and buff[key].strip(), f"Check buff {key}")
        need(buff["id"] not in by_id, f"Duplicate buff ID {buff['id']}")
        checknum(buff, _FIELDS)
        need(type(buff.get("sp", 0)) is int, "Buff SP must be an integer")
        by_id[buff["id"]] = buff
    chosen = stage.get("selected_buff")
    need(
        isinstance(chosen, str) and chosen in by_id,
        "Choose a valid selected_buff or --buff from "
        + ", ".join(f"{i} ({b['name']})" for i, b in by_id.items()),
    )
    buff = by_id[chosen]
    if "unsupported" in buff:
        raise Unsupported(f"{buff['name']}: {buff['unsupported']}")
    return buff


def _add(obj, key, bonus):
    value = obj.get(key, 1 if key == "err" else 0) + bonus
    obj[key] = min(1, value) if key == "crit_rate" else value


def apply(team, stage):
    """Copy a team and add the chosen buff after resolving its eidolons."""
    buff = select(stage)
    result = deepcopy(team)
    if buff is None or not any(buff.get(k) for k in _FIELDS.split()):
        return result
    if buff.get("sp"):
        result["sp"] = min(team.get("max_sp", 5), team.get("sp", 3) + buff["sp"])
    # Prepare patches first so an eidolon replacing a stat cannot erase the buff.
    result["units"] = prepare(team)
    for unit in result["units"]:
        unit.pop("eidolon")
        for key in _UNIT:
            if buff.get(key):
                _add(unit, key, buff[key])
        for action in unit["actions"].values():
            if "damage" not in action:
                continue
            hit = action["damage"]
            if isinstance(hit, dict) and hit.get("kind") == "true":
                continue
            for key in ("crit_rate", "crit_dmg"):
                if key in action and buff.get(key):
                    _add(action, key, buff[key])
            if not isinstance(hit, dict):
                need(
                    not any(buff.get(k) for k in _HIT),
                    "A stage damage modifier requires damage formulas for all attacks",
                )
                continue
            for key in _HIT:
                if buff.get(key):
                    if key == "dmg_bonus" and hit.get("kind") == "elation":
                        continue
                    if key == "elation" and hit.get("kind") != "elation":
                        continue
                    _add(hit, key, buff[key])
    return result
