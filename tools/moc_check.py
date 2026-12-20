"""Compare the floor-12 Hoolay data with the pinned public 4.7 JSON release."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __package__:
    from .release_map import Files, REV
    from .inspect_priority import nodes
else:
    from release_map import Files, REV
    from inspect_priority import nodes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
import moc_data as moc


def _element(name):
    return "Lightning" if name == "Thunder" else name


def _kind(task):
    return task.get("$type", "").split(".")[-1]


def _fixed(field):
    return field["FixedValue"]["Value"]


def _named(rows, name):
    result, = (r for r in rows if r["Name"] == name)
    return result


def _optional(files, path, missing):
    # The compact checkout predates several auxiliary files. Never access
    # the network to fill a missing --offline file.
    if files.offline and not (files.offline / path).is_file():
        missing.append(path)
        return None
    return files.data(path)


def _instant(files, missing):
    paths = ("ExcelOutput/BattleEventSkillConfig.json", "ExcelOutput/ElationBasicLevelDamage.json",
             "Config/ConfigAbility/BattleEvent/StageAbility_Elation.json",
             "Config/ConfigCharacter/BattleEvent/BattleEvent_Elation_Config.json")
    skills, levels, stage, actor = [_optional(files, p, missing) for p in paths]
    if not all((skills, levels, stage, actor)):
        return
    speed, = (s for s in skills if s["SkillID"] == 7000102)
    skill, = (s for s in skills if s["SkillID"] == 7000103)
    level, = (s for s in levels if s["Level"] == moc.LEVEL)
    yield "natural Instant base and speed", (
        level["ElationBasicLevelDamage"]["Value"], speed["ParamList"][0]["Value"]
    ), (moc.INSTANT_BASE, moc.INSTANT_SPD)
    ability = _named(stage["AbilityList"], "BattleEventAbility_Elation_00_Skill41_Phase2")
    loop, = [item for item in nodes(ability) if _kind(item) == "LoopExecuteTaskListWithInterval"]
    odds, = (x for x in loop["TaskList"] if _kind(x) == "RandomConfig")
    hit, = [x for x in nodes(odds) if _kind(x) == "DamageByAttackProperty"
            and x["AttackProperty"].get("FormulaType") == "ByElationDamage"]
    gain, = [x for x in nodes(odds) if _kind(x) == "ModifySPNew"]

    def param(expr):
        ref, = expr["PostfixExpr"]["DynamicHashes"]
        field = actor["DynamicValues"]["Floats"][str(ref)]["ReadInfo"]
        if field["Type"] != "SkillParam" or field["TriggerKey"] != skill["SkillTriggerKey"]:
            raise ValueError(f"Expected a direct Skill41 parameter, got {field}")
        return skill["ParamList"][field["Index"]]["Value"]

    yield "Instant rolls, damage and ally Energy", (
        _fixed(loop["MaxLoopCount"]), tuple(param(x) for x in odds["OddsList"]),
        param(hit["AttackProperty"]["ElationDamagePercentage"]), param(gain["AddValue"])
    ), (moc.INSTANT_HITS, moc.INSTANT_ODDS, moc.INSTANT_COEF, moc.INSTANT_ENERGY)


def _nova(files, missing):
    """Two assumptions that matter for the printed-gear alternatives."""
    skills = _optional(files, "ExcelOutput/AvatarSkillConfig.json", missing)
    if skills:
        basic, = (s for s in skills if s["SkillID"] == 151001 and s["Level"] == 6)
        yield "Nova Basic damage, Energy, SP and Toughness", (
            basic["AttackType"], basic["ParamList"][0]["Value"], basic["SPBase"]["Value"],
            basic["BPAdd"]["Value"], basic["StanceDamageDisplay"]
        ), ("Normal", 1, 20, 1, 10)
    script = _optional(files, "Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json", missing)
    if not script:
        return
    skill = _named(script["AbilityList"], "Avatar_HimekoNova_00_Skill01_Phase02")
    hits = [x for x in nodes(skill) if _kind(x) == "DamageByAttackProperty"]
    yield "Nova Basic packet count", len(hits), 1
    resume = script["GlobalModifiers"]["MAvatar_HimekoNova_00_ReStartUltraSkill"]
    events = {x["Event"] for x in resume["_CallbackList"]}
    yield "Nova wave and HP phase listeners", {"OnWaveMonster", "OnMonsterPhaseChanged"} <= events, True
    request, = [x for x in nodes(resume) if _kind(x) == "TurnInsertAction"]
    yield "Nova resume request", (request["SkillType"], request["InsertActionPriority"],
                                  request["CanInsertUltraSkill"], request["IgnoreSPDec"]), (
        "ControlSkill03", "Character_ChainSkill", True, True)


def _event_script(script):
    ability = _named(script["AbilityList"], moc.EVENT_ABILITY)
    modifier, = ability["Modifiers"].values()
    hooks = {c["Event"]: c["CallbackConfig"][0] for c in modifier["_CallbackList"]}
    phase, listen = hooks["OnPhase1"], hooks["OnListenBeforeSkillUse"]

    def param(expr):
        ref, = expr["PostfixExpr"]["DynamicHashes"]
        link = ability["DynamicValues"]["Floats"][str(ref)]["ReadInfo"]
        return link["Type"], link["Index"]

    dynamic = phase["DynamicValues"]
    yield "cycle event", (phase["Name"], param(dynamic["TryStartElationTime_OverrideElationPoint"]),
                          _fixed(dynamic["TryStartElationTime_ElationTimeIsNoConsume"])), (
        "Elation_StartElationTime", ("BattleEvent", 1), int(not moc.AHA_CONSUMES_PUNCHLINE))
    predicates = listen["Predicate"]["PredicateList"]
    add, = listen["SuccessTaskList"]
    yield "allied Ultimate", (predicates[0]["Team"], predicates[1]["SkillType"], _kind(add),
                              add["FKCKKFALPBK"], param(add["AJHHCOHFIFA"])), (
        "TeamLight", "Ultra", "JDOLDFECMPL", "EGFCFCBHJJP", ("BattleEvent", 0))


def _summon_script(script, actor):
    event = _named(script["AbilityList"], moc.SUMMON_EVENT_ABILITY)
    zero, = (x for x in event["OnAdd"] if _kind(x) == "SetActionDelay")
    modifier, = event["Modifiers"].values()
    hook, = modifier["_CallbackList"]
    guard, = hook["CallbackConfig"]
    req, = guard["SuccessTaskList"]
    yield "wolf event entry and condition", (
        _fixed(zero["Value"]), hook["Event"], guard["Predicate"]["CompareType"],
        _fixed(guard["Predicate"]["CompareNumber"]), req["InsertAbilityPriority"]
    ), (moc.SUMMON_EVENT_INITIAL_RATIO, "OnPhase1", "Less", moc.SUMMON_TEAM_LIMIT,
        "MonsterChangeState")
    spawn = _named(script["AbilityList"], req["AbilityName"]["Value"])
    chances, targets = (x for x in spawn["OnStart"] if _kind(x) == "Retarget")
    yield "ordinary wolf weights", tuple(
        _fixed(x["Value"]) for x in chances["FailedTaskList"]), moc.SUMMON_WEIGHTS
    regular, extra, _ = targets["TaskList"]
    threshold = extra["Predicate"]["PredicateList"][0]
    yield "wolf request counts", (
        int(_kind(regular) == "RandomConfig"), threshold["CompareType"],
        _fixed(threshold["CompareValue"]),
        1 + sum(_kind(t) == "RandomConfig" for t in extra["SuccessTaskList"])
    ), (moc.SUMMON_REQUESTS[1], "GreaterEqual", 2, moc.SUMMON_REQUESTS[2])
    calls = [x for x in nodes(script) if _kind(x) == "CreateBattleEvent"
             and _fixed(x["EventID"]) == moc.SUMMON_EVENT_ID and len(x["DynamicValues"]) == 2]
    call, = calls
    links = actor["DynamicValues"]["Floats"]
    indices = []
    for expr in call["DynamicValues"].values():
        ref, = expr["PostfixExpr"]["DynamicHashes"]
        info = links[str(ref)]["ReadInfo"]
        indices.append((info["TriggerKey"], info["Index"]))
    yield "wolf delay references", indices, [("SkillP03", 1), ("SkillP03", 2)]
    change = _named(script["AbilityList"], "Monster_W2_LycanKing_00_PassiveSkill_Insert")
    tasks = list(nodes(change["OnStart"]))
    yield "Hoolay phase reset", (
        any(_kind(t) == "DispelStatus" for t in tasks),
        any(t.get("Name") == "Monster_ChangePhase" for t in tasks),
        [_fixed(t["ResetValue"]) for t in tasks if _kind(t) == "DefineDynamicValue"
         and t["DynamicKey"]["Value"] == "AIFlag"]
    ), (True, True, [1])


def _moon_script(files, missing, script, actor):
    """Check the data flow connecting the wolf controller to Hoolay's actions."""
    abilities = script["AbilityList"]
    boss = "Monster_W2_LycanKing_00_"
    init = _named(abilities, boss + "PassiveSkillInitiate")
    mods = init["Modifiers"]

    def tasks(node, kind):
        return [x for x in nodes(node) if _kind(x) == kind]

    def callback(mod, event):
        row, = (x for x in mod["_CallbackList"] if x["Event"] == event)
        return row["CallbackConfig"]

    def param(expr):
        ref, = expr["PostfixExpr"]["DynamicHashes"]
        link = actor["DynamicValues"]["Floats"][str(ref)]["ReadInfo"]
        return moc.ENEMIES[moc.HOOLAY].skills[link["TriggerKey"]].params[link["Index"]]

    ctrl, = [x for x in tasks(init["OnStart"], "AddModifier")
             if x["ModifierName"]["Value"].endswith("RageControllerV2")]
    yield "Bloodlust initial threshold", param(ctrl["DynamicValues"]["MaxAttackCount"]), moc.RAGE_ATTACK_LIMIT
    lycan = _optional(files, "Config/ConfigAbility/Monster/Monster_W2_Lycan_00_Ability.json", missing)
    if lycan:
        controller = lycan["GlobalModifiers"][ctrl["ModifierName"]["Value"]]
        hit = callback(controller, "OnListenAfterAttack")
        add, = tasks(hit, "SetDynamicValueByAddValue")
        test, = [t for t in tasks(hit, "ByCompareDynamicValue")
                 if t["DynamicKey"]["Value"] == "Wolf_AttackCount"]
        reaction, = [t for t in tasks(hit, "TurnInsertAbility")
                     if t["AbilityName"]["Value"] == boss + "Skill07_Phase01"]
        yield "enemy attack counter and Moon Rage insertion", (
            hit[0]["Predicate"]["PredicateList"][0]["Team"], add["Key"]["Value"],
            _fixed(add["AddValue"]), test["CompareType"], add["Max"] == test["CompareValue"],
            reaction["InsertAbilityPriority"]
        ), ("TeamDark", "Wolf_AttackCount", 1, "Equal", True, "MonsterChangeState")
        timer = _named(lycan["AbilityList"], "BattleEventAbility_Monster_Lycan_Rage")
        yield "RageEnd initial distance", _fixed(timer["OnAdd"][0]["NormalizedValue"]), 1
    phase = _named(abilities, boss + "PassiveSkill_Insert")
    yield "bar resets Bloodlust", [_fixed(t["Value"]) for t in tasks(phase, "SetDynamicValue")
                                   if t["DynamicKey"]["Value"] == "Wolf_AttackCount"], [0]
    rage = callback(mods["M" + boss + "RageListener"], "OnModifierAdd")
    yield "Moon Rage ready gauge, cost and SPD by bar", (
        [_fixed(t["Value"]) for t in tasks(rage, "SetActionDelay")],
        [_fixed(t["NormalizedValue"]) for t in tasks(rage, "ModifyCurrentSkillDelayCost")],
        [param(t["DynamicValues"]["MDF_SpeedUpRatio"]) for t in tasks(rage, "AddModifier")
         if "MDF_SpeedUpRatio" in t.get("DynamicValues", {})]
    ), ([0, 0], [0, 0], [moc.RAGE_SPEED_BONUS[i] for i in (1, 2)])
    second = callback(mods["M" + boss + "RageStatusPhase2"], "OnStack")
    yield "bar two Moon Rage AIFlag", [_fixed(t["Value"]) for t in tasks(second, "SetDynamicValue")
                                      if t["DynamicKey"]["Value"] == "AIFlag"], [5]
    irate = mods["M" + boss + "BloodRage"]
    enter = callback(irate, "OnStack")
    own = callback(irate, "OnAfterAttack")
    each = callback(irate, "OnListenAfterAttack")
    yield "Irate cap and initial count", (
        [param(t["Value"]) for t in tasks(init["OnStart"], "SetDynamicValue")
         if t["DynamicKey"]["Value"] == "WolfBoss_BloodRageMaxCount"],
        param(enter[0]["Value"])
    ), ([moc.BLOOD_RAGE_LIMIT], moc.IRATE_INITIAL)
    yield "Irate per Hoolay, dark and light attack", (
        [t["Team"] for t in tasks(each, "ByTargetTeam")],
        [_fixed(t["AddValue"]) for t in tasks(own, "SetDynamicValueByAddValue")],
        [_fixed(t["AddValue"]) for t in tasks(each, "SetDynamicValueByAddValue")]
    ), (["TeamDark", "TeamLight"], [1], [1, -1])
    reset, = [t for t in tasks(each, "TurnInsertAbility")
              if t["AbilityName"]["Value"].endswith("_StanceDamage")]
    fields = reset["DynamicValues"]
    yield "Irate depletion", (reset["InsertAbilityPriority"], param(fields["ResetBloodRageCount"]),
                               param(fields["DelayRatio"]), param(fields["StanceDamage"]) / 3), (
        "MonsterChangeState", moc.IRATE_RESET, moc.IRATE_DELAY, moc.IRATE_TOUGHNESS)
    roar = _named(abilities, boss + "Skill04_Phase02")
    yield "Skill04 delay by team", [(t["TargetType"]["Alias"], param(t["AddNormalizedValue"]))
                                     for t in tasks(roar, "ModifyActionDelay")], [
        ("AllLightTeam", .2), ("AllTeammate", .3)]
    yield "Skill04 damage by team", [
        (t["TargetType"]["Alias"], param(t["AttackProperty"]["DamagePercentage"]))
        for t in tasks(roar, "DamageByAttackProperty")], [("AllEnemy", .5), ("AllTeammate", 1000)]


def _ai_edges(decisions, flag_key):
    """Read all branches without choosing targets or simulating their order."""
    edges = {}
    for decision in decisions:
        axis, = (x for x in nodes(decision["ConsiderAxisList"])
                 if x.get("DynamicKey", {}).get("Value") == flag_key)
        flag = _fixed(axis["CompareValue"])
        tasks = list(nodes(decision["RootTask"]))
        skills = frozenset(x["SkillName"] for x in tasks if _kind(x) == "UseSkill")
        resets = frozenset(_fixed(x["ResetValue"]) for x in tasks
                           if _kind(x) == "DefineDynamicValue"
                           and x["DynamicKey"]["Value"] == flag_key)
        edges[flag] = (skills, resets)
    return edges


def _attack_script(mid, script):
    abilities = script["AbilityList"]
    if mid == moc.REBEL:
        for key, reverse in moc.REBEL_HIGHEST_FIRST.items():
            prefix = f"Monster_W4_Claymore_02_{key}_"
            start = _named(abilities, prefix + "Phase01")
            fire, = (x for x in nodes(start) if _kind(x) == "TriggerAbility"
                     and x["AbilityName"]["Value"] == prefix + "Phase02")
            group, sort, alive, index = fire["AbilityInherentTargetType"]["Sequence"]
            yield key + " deterministic blast center", (
                group["Alias"], _kind(sort), sort.get("HighestFirst", False),
                alive["Mask"], _fixed(index["IndexValue"])
            ), ("AllLightTeam", "TargetSortByFormation", reverse, "Mask_AliveOnly",
                moc.REBEL_BLAST_INDEX)
            hit = _named(abilities, prefix + "Phase02")
            yield key + " positions and hit energy", {
                x["TargetType"]["Alias"]: _fixed(x["AttackProperty"]["SPHitRatio"])
                for x in nodes(hit) if _kind(x) == "DamageByAttackProperty"
            }, {"AbilityTargetLeftEntity": 1, "AbilityTargetEntity": 1, "AbilityTargetRightEntity": 1}
    if mid == moc.SHADOW:
        hit = _named(abilities, "Monster_XP_Elite02_01_Skill03_Phase02")
        yield "Shadow Skill03 energy shares", tuple(
            _fixed(x["AttackProperty"]["SPHitRatio"]) for x in nodes(hit)
            if _kind(x) == "DamageByAttackProperty"), moc.SHADOW_SKILL03_ENERGY_SHARES


def _unit(files, row, template, skills, level, elite, missing):
    mid = row["MonsterID"]
    data = moc.ENEMIES[mid]
    tag = str(mid)

    def scaled(key):
        return (template[key + "Base"]["Value"] * row[key + "ModifyRatio"]["Value"]
                * level[key + "Ratio"]["Value"] * elite[key + "Ratio"]["Value"])

    yield tag + " variant", (row["MonsterTemplateID"], template["Rank"],
                             row["OverrideSkillParams"], row["OverrideAIPath"],
                             row["OverrideAISkillSequence"]), (data.template_id, data.rank, [], "", [])
    yield tag + " scaled stats", (
        round(scaled("HP")), round(scaled("HP"), 6), round(scaled("Attack"), 6),
        round(scaled("Defence")), round(scaled("Speed"), 6), scaled("Stance") / 3,
        template["InitialDelayRatio"]["Value"],
        round(template["StatusResistanceBase"]["Value"] + level["StatusResistance"]["Value"], 6),
        level["StatusProbability"]["Value"]
    ), (data.hp, round(data.raw_hp, 6), round(data.atk, 6), data.defense, data.spd,
        data.toughness, data.initial_ratio, data.effect_res, data.effect_hit)
    yield tag + " weaknesses and resistance", (
        frozenset(map(_element, row["StanceWeakList"])),
        {_element(x["DamageType"]): x["Value"]["Value"] for x in row["DamageTypeResistance"]},
        {x["Key"]: x["Value"]["Value"] for x in row["DebuffResist"]}
    ), (data.weaknesses, data.res, data.debuff_res)
    yield tag + " skill IDs", tuple(row["SkillList"]), tuple(s.id for s in data.skills.values())
    for skill in data.skills.values():
        s = skills[skill.id]
        yield f"{skill.id} parameters, energy and phases", (
            s["SkillTriggerKey"], tuple(p["Value"] for p in s["ParamList"]),
            s.get("SPHitBase", {}).get("Value", 0), tuple(s["PhaseList"]),
            _element(s.get("DamageType")), s["DelayRatio"]["Value"]
        ), (skill.key, skill.params, skill.energy, skill.phases, skill.element, skill.delay_ratio)

    if mid in moc.SUMMONS:
        seq = tuple(t["MNAHFIGOHML"] for t in template["AISkillSequence"])
        yield tag + " ordinary wolf skill", seq, (data.skills[moc.AI[mid][1][0].skill].id,)
        actor = _optional(files, template["JsonConfig"], missing)
        if actor is None:
            return
    else:
        actor = files.data(template["JsonConfig"])
        flag_key, = (key for key in actor["CustomValues"] if key.endswith("AIFlag"))
        yield tag + " initial decision", actor["CustomValues"][flag_key], moc.INITIAL_FLAG[mid]
        decisions = files.data(template["AIPath"])["DecisionList"]
        expected = {
            flag: (frozenset(t.skill for t in options),
                   frozenset(t.next_flag for t in options if t.next_flag is not None))
            for flag, options in moc.AI[mid].items()
        }
        yield tag + " decision skill and reset sets", _ai_edges(decisions, flag_key), expected
        path = template["JsonConfig"].replace("ConfigCharacter/", "ConfigAbility/").replace(
            "_Config.json", "_Ability.json")
        script = files.data(path)
        yield from _attack_script(mid, script)
        one_more = any(_kind(t) == "AddModifier" and t["ModifierName"]["Value"] == "OneMorePerTurn"
                       for a in script["AbilityList"] for t in a.get("OnStart", ()))
        yield tag + " OneMorePerTurn", one_more, mid in moc.ONE_MORE
        if mid == moc.HOOLAY:
            yield tag + " phase list", tuple(p["PhaseNum"] for p in actor["PhaseList"]), (1, 2)
            yield tag + " summons", tuple(row["SummonIDList"]), moc.SUMMONS
            yield from _summon_script(script, actor)
            yield from _moon_script(files, missing, script, actor)
    yield tag + " HP bars", actor.get("MaxMonsterPhase", 1), data.phases
    for s in data.skills.values():
        info = _named(actor["SkillList"], s.key)["TargetInfo"]
        target = {"single": "EnemySelect", "blast": "EnemySelect", "passive": "Caster",
                  "self": "Caster", "all": "AllEnemy", "projectile": "AllEnemy",
                  "team": "AllTeamMember"}[s.target]
        yield f"{s.id} targeting", (info["TargetType"], info.get("SubTargetType")), (
            target, "TargetAdjoinEntity" if s.target == "blast" else None)


def audit(files, missing=None):
    if missing is None:
        missing = []

    def table(name):
        return files.data(f"ExcelOutput/{name}.json")

    def one(name, **match):
        row, = (r for r in table(name) if all(r.get(k) == v for k, v in match.items()))
        return row

    yield "release", REV, moc.REV
    group = one("ChallengeGroupConfig", GroupID=moc.GROUP_ID)
    maze = one("ChallengeMazeConfig", ID=moc.MAZE_ID)
    yield "group, floor, node and buff", (
        group["ChallengeGroupType"], group["MazeBuffID"], maze["GroupID"], maze["Floor"],
        maze[f"EventIDList{moc.NODE}"], maze["MazeBuffID"]
    ), ("Memory", moc.MAZE_BUFF_ID, moc.GROUP_ID, moc.FLOOR, [moc.STAGE_ID], moc.MAZE_BUFF_ID)
    stage = one("StageConfig", StageID=moc.STAGE_ID)
    yield "stage", (
        stage["Release"], stage["StageType"], stage["Level"], stage["HardLevelGroup"],
        stage["EliteGroup"], tuple(tuple(wave[k] for k in sorted(wave)) for wave in stage["MonsterList"])
    ), (True, "Challenge", moc.LEVEL, moc.HARD_LEVEL_GROUP, moc.ELITE_GROUP, moc.WAVES)
    event_id, = (x["MNDFOPKBHKP"] for x in stage["StageConfigData"]
                 if x["BFLIFKBEOPJ"] == "_CreateBattleEvent")
    yield "battle event", int(event_id), moc.EVENT_ID
    events = {r["BattleEventID"]: r for r in table("BattleEventConfig")}
    yield "Aha event allegiance", [events[i]["Team"] for i in (70001, 70002)], [
        "TeamNeutral", "TeamNeutral"]
    for eid, ability, speed in [(moc.EVENT_ID, moc.EVENT_ABILITY, moc.EVENT_SPD),
                                (moc.RAGE_EVENT_ID, "BattleEventAbility_Monster_Lycan_Rage",
                                 moc.RAGE_EVENT_SPD),
                                (moc.SUMMON_EVENT_ID, moc.SUMMON_EVENT_ABILITY, moc.SUMMON_EVENT_SPD)]:
        e = events[eid]
        yield f"event {eid}", (e["AbilityList"], e["Speed"]["Value"]), ([ability], speed)
    for source, row in (("event", events[moc.EVENT_ID]), ("buff", one("MazeBuff", ID=moc.MAZE_BUFF_ID))):
        yield source + " Punchline", tuple(p["Value"] for p in row["ParamList"]), (
            moc.PUNCHLINE_PER_ULT, moc.AHA_PUNCHLINE)
    extra = _optional(files, "Config/ConfigAbility/BattleEventAbility_2.json", missing)
    if extra is not None:
        yield from _event_script(extra)
    yield from _instant(files, missing)
    yield from _nova(files, missing)
    for source, sid, removable in (("AvatarStatusConfig", 10010047, False),
                                   ("AvatarStatusConfig", 10010044, True),
                                   ("StatusConfig", 40210611, True)):
        rows = _optional(files, f"ExcelOutput/{source}.json", missing)
        if rows:
            status, = (row for row in rows if row["StatusID"] == sid)
            yield f"dispel {sid}", status.get("CanDispel", False), removable
    scores = files.data("Config/GlobalConfig/GameCoreConstValue.json")["MonsterRankScore"]
    yield "rank scores only, not a kill-energy proof", {
        k: scores[k]["Value"] for k in moc.RANK_SCORE}, moc.RANK_SCORE
    level = one("HardLevelGroup", HardLevelGroup=stage["HardLevelGroup"], Level=stage["Level"])
    elite = one("EliteGroup", EliteGroup=stage["EliteGroup"])
    variants = {r["MonsterID"]: r for r in table("MonsterConfig") if r["MonsterID"] in moc.ENEMIES}
    templates = {r["MonsterTemplateID"]: r for r in table("MonsterTemplateConfig")}
    skills = {r["SkillID"]: r for r in table("MonsterSkillConfig")}
    for mid in moc.ENEMIES:
        row = variants[mid]
        yield from _unit(files, row, templates[row["MonsterTemplateID"]], skills, level, elite, missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="4.7 checkout or compact backend-map cache")
    parser.add_argument("--strict", action="store_true", help="Fail if auxiliary JSON files are missing")
    parser.add_argument("--verbose", action="store_true", help="List passing checks too")
    args = parser.parse_args()
    count = failures = 0
    missing = []
    try:
        for name, actual, expected in audit(Files(args.offline), missing):
            count += 1
            if actual != expected:
                print("FAIL", name, actual, "expected", expected)
                failures += 1
            elif args.verbose:
                print("OK", name)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        print(f"Unable to verify release data: {exc!r}", file=sys.stderr)
        return 2
    for path in missing:
        print("SKIP missing auxiliary source", path)
    print(f"{count - failures}/{count} checks passed, {len(missing)} files skipped at {REV}")
    return int(bool(failures or (args.strict and missing)))


if __name__ == "__main__":
    raise SystemExit(main())
