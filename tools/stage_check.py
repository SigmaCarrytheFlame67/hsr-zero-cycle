"""Verify the stage script parameters used by King Pom-Pom IV and the four actors."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __package__:
    from .release_map import Files, REV, SHOWCASE
    from .inspect_priority import nodes
else:
    from release_map import Files, REV, SHOWCASE
    from inspect_priority import nodes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
from action_priority import PARTICIPANT_ID
import rangers
from universal_sim import OPENING


def point_index(character, script, key):
    """Trace the add-Punchline task through the owner's dynamic value table."""
    skills = [s for s in character["SkillAbilityList"] if s["Skill"] == key]
    skill, = skills
    tasks = [t for ability in script["AbilityList"] if ability["Name"] in skill["AbilityList"]
             for t in nodes(ability.get("OnStart")) if t.get("$type") == "JDOLDFECMPL"
             and t["FKCKKFALPBK"] == "EGFCFCBHJJP"]
    task, = tasks
    expr = task["AJHHCOHFIFA"]["PostfixExpr"]
    signed, = expr["DynamicHashes"]
    link = character["DynamicValues"]["Floats"][str(signed)]["ReadInfo"]
    if expr["OpCodes"] != "AQAR" or link["Type"] != "SkillParam" or link["TriggerKey"] != key:
        raise ValueError(f"Expected a direct {key} parameter, got {link}")
    return signed, link.get("Index", 0)


def audit(files):
    def table(name):
        return files.data(f"ExcelOutput/{name}.json")

    king, = [m for m in table("MonsterConfig") if m["MonsterID"] == 501402404]
    template, = [t for t in table("MonsterTemplateConfig")
                 if t["MonsterTemplateID"] == king["MonsterTemplateID"]]
    yield "Stage boss variant", template["JsonConfig"], "Config/ConfigCharacter/Monster/Monster_W5_Pam_00_Config_IF.json"
    actor = files.data(template["JsonConfig"])
    script = files.data("Config/ConfigAbility/Monster/Monster_W5_Pam_00_Ability_IF.json")
    skills = {r["SkillID"]: r for r in table("MonsterSkillConfig") if r["SkillID"] in king["SkillList"]}
    for key, expected in OPENING.items():
        skill, = [s for s in skills.values() if s["SkillTriggerKey"] == key]
        sid = skill["SkillID"]
        params = [v.get("Value", 0) for v in skill["ParamList"]]
        yield f"{sid} has no parameter override", any(
            v["BOKJJKFCFME"] == sid for v in king["OverrideSkillParams"]), False
        signed, index = point_index(actor, script, key)
        yield f"{key} Punchline reference", (signed, index), {
            "Skill01": (-1297412751, 1), "Skill04": (-2110844877, 4), "Skill02": (-111906430, 1)}[key]
        amount = params[index]
        yield f"{sid} base Energy, ATK ratio, PL", (skill["SPHitBase"]["Value"], params[0], amount), expected

    stage, = [s for s in table("StageInvasionConfig") if s["StageID"] == 420564]
    yield "Stage 420564 invasion", stage["InvasionID"], 3
    yield "Ranger invasion masks", {r["DBLDCKODNEN"]: tuple(r["LMEBOHHDIAG"])
                                    for r in stage["MonsterInvasionList"]}, rangers.INVASION_MASKS
    row, = [p for p in table("StageMonsterInvasionParam") if p["InvasionID"] == stage["InvasionID"]]
    yield "Gate, refill, ordinary and Elation suppression", tuple(
        v["Value"] for v in row["ParamList"][:4]), (rangers.GATE, rangers.REFILL, rangers.ORDINARY, rangers.ELATION)
    promo = table("AvatarPromotionConfig")
    order = {r["ElationSkillID"]: r.get("PriorityValue", 0) for r in table("ElationSkill")}
    for aid in SHOWCASE:
        p, = [t for t in promo if t["AvatarID"] == aid and t.get("Promotion") == 6]
        yield f"{aid} base aggro", p["BaseAggro"]["Value"], 100
        yield f"{aid} Elation ID", order[aid * 100 + 20], PARTICIPANT_ID[str(aid)]

    aha = files.data("Config/ConfigCharacter/Avatar/Avatar_Nihilux_10_Config.json")
    skill, = [sk for sk in aha["SkillList"] if sk["Name"] == "Skill02"]
    yield "Aha Skill selectable targets", skill["TargetInfo"], {
        "TargetType": "FriendSelect", "AvoidSelf": True, "AllowFriendServant": "Forbidden"}
    ab = files.data("Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json")
    effect, = [a for a in ab["AbilityList"] if a["Name"] == "Avatar_Nihilux_10_Skill02_Phase02"]
    tasks = effect["OnStart"]
    mark = "MAvatar_Nihilux_10_Skill02_Buff_LingShi"
    yield "Replace Emanator mark before follow-up", [
        (t["$type"].split(".")[-1], t["TargetType"]["Alias"])
        for t in tasks if t.get("ModifierName", {}).get("Value") == mark
    ], [("RemoveModifier", "AllLightTeamWithAllLightTeamUnselectable"),
        ("AddModifier", "AbilityTargetEntity")]
    insert, = [t for t in tasks if t["$type"].endswith(".TurnInsertAbility")]
    yield "Aha Emanator attack gate", (
        insert["AbilityTarget"]["Alias"], insert["ActivePredicate"]["$type"].split(".")[-1],
        tasks.index(insert) > max(i for i, t in enumerate(tasks) if t.get("ModifierName", {}).get("Value") == mark),
    ), ("AbilityTargetEntity", "ByHaveEnemyAlive", True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="Root of the 4.7 checkout")
    source = Files(parser.parse_args().offline)
    count = bad = 0
    for name, actual, expected in audit(source):
        count += 1
        if actual != expected:
            print("FAIL", name, actual, "expected", expected)
            bad += 1
        else:
            print("OK", name, actual)
    print(f"{count - bad}/{count} checks passed at {REV}")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
