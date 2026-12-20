"""Compare the simulator's insertion rules with the pinned public game data.

Run without arguments for GitHub, or pass --offline DIR for a local checkout
or the short filenames in FILES. No game client or saved account is needed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
from action_priority import ABILITY_KEYS, ABILITY_PRIORITY

REPO = "DimbreathBot/TurnBasedGameData"
REV = "957e082a26122ad5a9f41d7b7746a363c7fcef25"
FILES = {
    "priority": "Config/GlobalConfig/PriorityConfig.json",
    "Nihilux_10": "Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json",
    "Evanescia_00": "Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json",
    "Pearl_00": "Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json",
    "pamAlly": "Config/ConfigAbility/Activity/Avatar/Avatar_AvatarChange_W5_PamPart_00_Ability.json",
    "stageElation": "Config/ConfigAbility/BattleEvent/StageAbility_Elation.json",
}
# Original priorities in destination order (71 through 81 during an Instant).
REMAP = {
    "MonsterReviveSelf": 165, "MonsterHealSelf": 168, "MonsterReviveOthers": 175,
    "MonsterHealOthers": 178, "MonsterBuffSelf_Elation": 186, "MonsterBuffOthers_Elation": 226,
    "MonsterDeathRattleByLevel": 243, "MonsterDeathRattleTogether": 244,
    "MonsterDeathRattle": 245, "MonsterSummon": 246, "UseElationSkill": 44,
}


def read_source(name, offline):
    path = FILES[name]
    if offline is not None:
        short = offline / (name + ".json")
        return json.loads((short if short.is_file() else offline / path).read_bytes())
    with urlopen(f"https://raw.githubusercontent.com/{REPO}/{REV}/{path}", timeout=30) as response:
        return json.load(response)


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def tasks(value, kind):
    return (n for n in nodes(value) if n.get("$type") == "RPG.GameCore." + kind)


def audit(data):
    """Yield (description, observed, expected). Empty matches are failures."""
    config = data["priority"].get("ConfigList", {})
    abilities = config.get("InsertAbilityPriority", {}).get("PriorityKeys", {})
    actions = config.get("InsertActionPriority", {}).get("PriorityKeys", {})
    for key, value in {"Highest": 0, "AvatarBuffSelf": 85, "AvatarInsertAttackSelf": 95}.items():
        yield "InsertAbilityPriority." + key, abilities.get(key), value
    for key, value in {"PROG_Default": 0, "StartElationTime": 50, "RestartElationTime": 51}.items():
        yield "InsertActionPriority." + key, actions.get(key), value

    aha = data["Nihilux_10"]
    for name, source, target in (
        ("aha_crit", aha, "Avatar_Nihilux_10_Passive_Insert_Phase01"),
        ("emanator", aha, "Avatar_Nihilux_10_Skill21_Phase01"),
        ("fox", data["Evanescia_00"], "Avatar_EvanesciaCombat_00_Insert_SelectTarget"),
    ):
        # Each has two sites. A retry alone would give a false positive.
        keys = [t.get("InsertAbilityPriority") for t in tasks(source, "TurnInsertAbility")
                if t.get("AbilityName", {}).get("Value") == target]
        key = ABILITY_KEYS[name]
        yield f"{name} {target}", keys, [key, key]
        yield f"scheduler {name} {key}", abilities.get(key), ABILITY_PRIORITY[key]

    trigger = aha.get("GlobalModifiers", {}).get("MAvatar_Nihilux_10_Passive_Main", {})
    yield "Aha Punchline listener", [
        t["AbilityName"]["Value"] for t in tasks(trigger.get("OnElationPointChange"), "TurnInsertAbility")
    ], ["Avatar_Nihilux_10_Passive_Insert_Phase01"]
    effects = []
    for ability in aha.get("AbilityList", []):
        if ability.get("Name") == "Avatar_Nihilux_10_Passive_Insert_Phase02":
            for task in ability.get("OnStart", []):
                if task.get("$type") == "RPG.GameCore.ModifySpecialSP":
                    effects.append("Wishpower")
                if task.get("ReferenceModifierName") == "MReference_CriticalDamageUp":
                    effects.append("CRIT DMG")
    yield "Aha inserted payload order", effects, ["Wishpower", "CRIT DMG"]

    pearl = [t for t in tasks(data["Pearl_00"], "TurnInsertAction")
             if {"Value": "Pearl_Skill03_ExtraTurn"} in t.get("CustomTags", [])]
    pommy = [t for t in tasks(data["pamAlly"], "TurnInsertAction")
             if t.get("PrepareAbilityName") == "Avatar_W5_PamPart_PassiveSkill_InsertAbility"]
    for label, found in (("Pearl extra turn", pearl), ("Pommy enhanced basic", pommy)):
        yield label + " InsertActionPriority", [t.get("InsertActionPriority", "omitted") for t in found], ["omitted"]

    stage = data["stageElation"]
    for key in ("StartElationTime", "RestartElationTime"):
        yield key + " PendingInsertAbilityPriority", [
            t.get("PendingInsertAbilityPriority") for t in tasks(stage, "TurnInsertAction")
            if t.get("InsertActionPriority") == key
        ], ["Highest"]
    passive = stage.get("GlobalModifiers", {}).get("MBattleEvent_Elation_Passive", {})
    events = {e["Event"]: e for e in passive.get("_CallbackList", [])}
    start = events.get("OnListenElationTimeStart", {})
    end = events.get("OnListenElationTimeEnd", {})
    yield "Stage Elation start/end callback priorities", (start.get("Priority"), end.get("Priority")), (100, -100)
    changes = list(tasks(start, "GlobalModifyInsertAbilityPriority"))
    mapping = changes[0].get("PriorityKeyMapping", {}) if len(changes) == 1 else {}
    yield "Unexpected stage remap keys", sorted(mapping.keys() - REMAP.keys()), []
    for number, (key, original) in enumerate(REMAP.items(), 71):
        dest = mapping.get(key)
        yield f"Stage {key} remap", (abilities.get(key), dest, abilities.get(dest)), (
            original, "DuringElationTime_" + key, number
        )
    yield "Stage end ResetToDefault", [
        t.get("ResetToDefault") for t in tasks(end, "GlobalModifyInsertAbilityPriority")
    ], [True]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", "--data-dir", type=Path, metavar="DIR",
                        help="only read DIR, with short filenames or the original Config/ tree")
    args = parser.parse_args(argv)
    data = {}
    for name, path in FILES.items():
        print(f"{name}  https://github.com/{REPO}/blob/{REV}/{path}")
        try:
            data[name] = read_source(name, args.offline)
        except (OSError, ValueError) as exc:
            print(f"Cannot load {name} ({exc})", file=sys.stderr)
            return 2
    failures = 0
    try:
        for label, actual, expected in audit(data):
            if actual != expected:
                print(f"DRIFT  {label} = {actual!r}, expected {expected!r}")
                failures += 1
            else:
                print(f"OK     {label} = {actual!r}")
    except (AttributeError, TypeError, KeyError) as exc:
        print(f"DRIFT  Unexpected data or scheduler structure ({exc})", file=sys.stderr)
        return 1
    print("The JSON alone leaves queue precedence, ties, player input timing and Pommy's opening charge unresolved.")
    print("The model assumes omitted action keys use PROG_Default.")
    print(f"{failures} mismatches")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
