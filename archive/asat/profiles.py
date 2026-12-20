"""Load explicit combat profiles. Never assume an unmodeled rank is a stat bump."""

import copy
import math

from planner import Unsupported


def need(ok, msg):
    if not ok:
        raise Unsupported(msg)


def allowed(d, keys, context):
    need(isinstance(d, dict), f"Expected object in {context}")
    extra = set(d) - set(keys.split())
    need(not extra, f"Unknown fields in {context}: {sorted(extra)}")


def merge(d, patch):
    """Cumulative nested replacements. null deletes an inherited ability/field."""
    out = copy.deepcopy(d)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = (
                merge(out[k], v)
                if isinstance(v, dict) and isinstance(out.get(k), dict)
                else copy.deepcopy(v)
            )
    return out


def checknum(d, keys, low=0, high=math.inf):
    for k in keys.split():
        if k in d:
            x = d[k]
            need(
                type(x) in (int, float) and math.isfinite(x) and low <= x <= high,
                f"Invalid {k}: {x}",
            )


def prepare(team):
    allowed(
        team, "name notes source sp max_sp units unsupported opening_only passives instant", "team"
    )
    flags = team.get("passives", {})
    allowed(flags, "castorice sw aha", "passives")
    need(all(type(flag) == bool for flag in flags.values()), "Passive switches must be booleans")
    need(type(team.get("opening_only", False)) == bool, "opening_only must be boolean")
    if team.get("unsupported"):
        raise Unsupported(str(team["unsupported"]))
    need(
        isinstance(team.get("units"), list) and 1 <= len(team["units"]) <= 4, "Need 1 to 4 profiles"
    )
    max_sp, sp = team.get("max_sp", 5), team.get("sp", 3)
    need(type(max_sp) == type(sp) == int and 0 <= sp <= max_sp, "Check initial SP")
    profiles = []
    for raw in team["units"]:
        u = copy.deepcopy(raw)
        rank = u.pop("eidolon", 0)
        patches = u.pop("eidolons", {})
        need(type(rank) == int and 0 <= rank <= 6, "Check eidolon rank")
        for r in range(1, rank + 1):
            need(str(r) in patches, f"{u['name']} E{r} has no definition")
            u = merge(u, patches[str(r)])
        if u.get("unsupported"):
            raise Unsupported(str(u["unsupported"]))
        allowed(
            u,
            "name speed hp taunt max_energy energy err advance actions atk defense crit_rate crit_dmg level notes source unsupported gear_profile character_id",
            "unit",
        )
        need(
            all(k in u for k in ("name", "hp", "speed", "taunt", "actions")),
            "Unit requires name, hp, speed, taunt, actions",
        )
        checknum(u, "speed hp taunt err level", 1e-10)
        checknum(u, "max_energy atk defense crit_dmg")
        checknum(u, "energy", 0, u.get("max_energy", 0))
        checknum(u, "crit_rate advance", 0, 1)
        need(
            isinstance(u["name"], str) and u["name"] and isinstance(u["actions"], dict),
            "Check unit name/actions",
        )
        for name, a in u["actions"].items():
            allowed(
                a,
                "kind target hits damage crit_rate crit_dmg sp energy fixed cost advance extra buff gift other_advance heal shield remove_delay notes",
                name,
            )
            kind, target = a.get("kind"), a.get("target", "self")
            need(kind in ("basic", "skill", "ult"), f"Check action kind in {name}")
            need(
                target in ("self", "ally", "other", "all", "boss", "enemy", "aoe", "bounce"),
                f"Check target in {name}",
            )
            checknum(a, "energy fixed cost crit_dmg gift heal shield")
            checknum(a, "crit_rate advance other_advance", 0, 1)
            need(
                type(a.get("hits", 1)) == int and 1 <= a.get("hits", 1) <= 500,
                "Hits must be 1 to 500",
            )
            need(type(a.get("sp", 0)) == int, "SP delta must be an integer")
            need(
                all(type(a.get(k, False)) == bool for k in ("extra", "remove_delay")),
                "Check extra/remove_delay",
            )
            if kind == "ult":
                need(
                    0 < a.get("cost", u.get("max_energy", 0)) <= u.get("max_energy", 0),
                    "Invalid ult threshold",
                )
            else:
                need("cost" not in a, "Only ultimates have a cost")
            if "buff" in a:
                b = a["buff"]
                allowed(b, "turns speed multiplier", "buff")
                need(type(b.get("turns")) == int and b["turns"] > 0, "Set buff turns")
                checknum(b, "speed multiplier")
            if "damage" in a:
                dmg = a["damage"]
                need(
                    target in ("boss", "enemy", "aoe", "bounce"),
                    "Select an enemy target for damage",
                )
                if isinstance(dmg, dict):
                    allowed(
                        dmg,
                        "kind base stat factor dmg_bonus def_shred def_ignore res_pen elation punchline merrymake original weaken",
                        "hit",
                    )
                    need(
                        dmg.get("kind", "ordinary") in ("ordinary", "elation", "true"),
                        "Check damage kind",
                    )
                    need(("base" in dmg) != ("stat" in dmg), "Choose either base or stat")
                    if "stat" in dmg:
                        need(
                            dmg["stat"] in ("hp", "atk", "defense") and dmg["stat"] in u,
                            "Missing stat",
                        )
                    checknum(dmg, "base factor original punchline elation")
                    checknum(dmg, "weaken", 0, 1)
                    checknum(dmg, "dmg_bonus def_shred def_ignore res_pen merrymake", -1)
                else:
                    checknum(a, "damage")
            else:
                need(target in ("self", "ally", "other", "all"), "Attack requires damage")
        need(
            team.get("opening_only", False)
            or any(a["kind"] != "ult" for a in u["actions"].values()),
            f"{u['name']} needs a regular action",
        )
        u["eidolon"] = rank
        profiles.append(u)
    need(len({u["name"] for u in profiles}) == len(profiles), "Assign unique names")
    return profiles
