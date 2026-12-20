"""Index insertion sites and resolve per-avatar references in public combat data.

This reads JSON only. The output describes requests, not the native engine's
decision to accept, cancel, or order them. No game process or account is used.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

if __package__:
    from .inspect_priority import FILES, REPO, REV
else:
    from inspect_priority import FILES, REPO, REV

BASE = f"https://github.com/{REPO}/blob/{REV}/"
STAGE = [FILES["stageElation"], FILES["pamAlly"],
         "Config/ConfigAbility/Monster/Monster_W5_Pam_00_Ability_IF.json",
         "Config/ConfigAbility/Monster/Monster_W5_Ranger_00_Ability_IF.json"]
SHOWCASE = {1505: 1, 1502: 1, 1511: 2, 1503: 0}
TABLES = ("AvatarConfig", "AvatarSkillConfig", "AvatarSkillTreeConfig", "AvatarRankConfig")


class Files:
    def __init__(self, offline: Path | None):
        self.offline = offline

    def read(self, path):
        if not re.fullmatch(r"(?:Config|ExcelOutput)/[a-zA-Z0-9_/.-]+\.json", path) or ".." in path:
            raise ValueError(f"Unexpected data path {path!r}")
        if self.offline:
            return (self.offline / path).read_text(encoding="utf-8-sig")
        with urlopen(f"https://raw.githubusercontent.com/{REPO}/{REV}/{path}", timeout=45) as src:
            return src.read().decode("utf-8-sig")

    def data(self, path):
        return json.loads(self.read(path))


@dataclass(frozen=True)
class Parameter:
    owner: int
    key: int
    source: str
    record: int
    level: int
    trigger: str
    index: int
    value: float
    unlocked: bool


def binding_map(avatar, character, records, eidolon, *, aha_level=None):
    """Resolve references in one owner's scope. Never take a global hash match.

    Max trained skill levels come from the trace tree, then rank bonuses are
    added. SkillAha is a team override. Its second level is not a normal trace.
    Dormant rank constants are deliberately tagged as locked.
    """
    who = avatar["AvatarID"]
    ranks = [d for d in records["AvatarRankConfig"] if d["RankID"] in avatar["RankIDList"]]
    levels, bonuses = {}, Counter()
    options = defaultdict(list)
    for rank in ranks:
        n = rank["Rank"]
        if n <= eidolon:
            bonuses.update({int(k): v for k, v in rank["SkillAddLevelList"].items()})
        options["SkillRank", f"Rank{n:02}"].append(
            ("AvatarRankConfig", rank["RankID"], n, rank["Param"], n <= eidolon))
    tree = [r for r in records["AvatarSkillTreeConfig"] if r["AvatarID"] == who]
    for point in tree:
        for sid in point.get("LevelUpSkillID", []):
            levels[sid] = max(levels.get(sid, 0), point["MaxLevel"])
        if point["Level"] == point["MaxLevel"] and point.get("ParamList"):
            options["SkillTreeParam", point["PointTriggerKey"]].append(
                ("AvatarSkillTreeConfig", point["PointID"], point["Level"], point["ParamList"], True))
    for skill in records["AvatarSkillConfig"]:
        sid = skill["SkillID"]
        if sid not in avatar["SkillList"]:
            continue
        trig = skill["SkillTriggerKey"]
        want = levels.get(sid, 1) + bonuses[sid]
        if trig == "SkillAha":
            want = aha_level or 1
        if skill["Level"] == want:
            options["SkillParam", trig].append(
                ("AvatarSkillConfig", sid, want, skill["ParamList"], trig != "SkillAha" or bool(aha_level)))
    resolved, unknown = {}, {}
    for key, spec in character["DynamicValues"]["Floats"].items():
        info = spec.get("ReadInfo", {})
        trigger = info.get("TriggerKey")
        if not trigger or info["Type"] in ("ClientOnly", "None"):
            continue  # runtime or client value, not a reference to a table row
        candidates = options[info["Type"], trigger]
        index = info.get("Index", 0)
        if len(candidates) != 1 or not 0 <= index < len(candidates[0][3]):
            unknown[int(key)] = info
            continue
        source, record, level, params, active = candidates[0]
        resolved[int(key)] = Parameter(who, int(key), source, record, level, trigger, index,
                                       params[index]["Value"], active)
    return resolved, unknown


def walk(value, path=(), owner="", event="", priority=None):
    if isinstance(value, dict):
        if "Name" in value and isinstance(value["Name"], str) and len(path) <= 2:
            owner = value["Name"]
        if "Event" in value:
            event, priority = value["Event"], value.get("Priority")
        yield path, owner, event, priority, value
        for key, child in value.items():
            label = key if path and path[-1] in ("GlobalModifiers", "Modifiers") else owner
            hook = event
            if key.startswith("On") and (not event or key != "OnChange"):
                hook = key
            if key == "TaskListTemplate" or key == "GlobalTemplates":
                hook = "template"
            yield from walk(child, path + (key,), label, hook, priority)
    if isinstance(value, list):
        for i, item in enumerate(value):
            yield from walk(item, path + (i,), owner, event, priority)


def sites(path, data, priorities, raw=""):
    """Emit separate scopes. Missing fields stay null, even if a default seems likely."""
    locations = defaultdict(list)
    for n, line in enumerate(raw.splitlines(), 1):
        for name in re.findall(r'"\$type"\s*:\s*"(?:RPG\.GameCore\.)?(\w+)"', line):
            locations[name].append(n)
    counts = Counter()
    for address, owner, event, order, obj in walk(data):
        task = obj.get("$type", "").removeprefix("RPG.GameCore.")
        if task not in ("TurnInsertAbility", "TurnInsertAction", "BIKKDNAMGMG",
                        "GlobalModifyInsertAbilityPriority"):
            continue
        pos = counts[task]
        counts[task] += 1
        line = locations[task][pos] if pos < len(locations[task]) else None
        namespace = {"TurnInsertAction": "InsertActionPriority",
                     "TurnInsertAbility": "InsertAbilityPriority"}.get(task)
        key = obj.get(namespace)
        numeric = priorities.get("ConfigList", {}).get(namespace, {}).get("PriorityKeys", {}).get(key)
        target = (obj.get("AbilityName", {}).get("Value") or obj.get("PrepareAbilityName")
                  or obj.get("SkillType") or next((t["Value"] for t in obj.get("CustomTags", [])
                                                   if isinstance(t, dict) and "Value" in t), ""))
        if task == "BIKKDNAMGMG":
            target = "candidate standalone Elation Skill (inferred)"
        if task == "GlobalModifyInsertAbilityPriority":
            target = "reset" if obj.get("ResetToDefault") else "remap"
        yield dict(source=path, line=line, owner=owner, hook=event, callback_priority=order,
                   task=task, target=target, namespace=namespace, key=key, priority=numeric,
                   pending_ability=obj.get("PendingInsertAbilityPriority"),
                   precheck=obj.get("PreCheck", {}).get("Type"),
                   path="/" + "/".join(map(str, address)))


def index(files, team, extra=()):
    records = {key: files.data(f"ExcelOutput/{key}.json") for key in TABLES}
    priority = files.data(FILES["priority"])
    result = {"revision": REV, "team": team, "owners": {}, "sites": []}
    for who, eidolon in team.items():
        avatar = next((r for r in records["AvatarConfig"] if r["AvatarID"] == who), None)
        if avatar is None:
            raise ValueError(f"Unknown AvatarID {who}")
        config_path = avatar["JsonPath"]
        actor = files.data(config_path)
        # The 4.7 team bonus is scoped to supported Elation characters.
        aha = (1 + int(team[1511] >= 2)) if 1511 in team and avatar["AvatarBaseType"] == "Elation" else None
        resolved, pending = binding_map(avatar, actor, records, eidolon, aha_level=aha)
        script_path = config_path.replace("/ConfigCharacter/", "/ConfigAbility/").replace(
            "_Config.json", "_Ability.json")
        raw = files.read(script_path)
        refs = defaultdict(list)
        for n, line in enumerate(raw.splitlines(), 1):
            key = line.strip().rstrip(",")
            if key.lstrip("-").isdigit() and int(key) in resolved:
                refs[int(key)].append(n)
        result["owners"][who] = {
            "config": config_path, "script": script_path, "unresolved": pending,
            "parameters": {k: dict(**asdict(v), lines=refs[k]) for k, v in resolved.items()},
        }
        result["sites"].extend(sites(script_path, json.loads(raw), priority, raw))
    for path in extra:
        raw = files.read(path)
        result["sites"].extend(sites(path, json.loads(raw), priority, raw))
    return result

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="read an existing release checkout, no network")
    parser.add_argument("--team", nargs="+", metavar="ID:E", help="e.g. 1505:1 1502:1 1511:2 1503:0")
    parser.add_argument("--stage", action="store_true", help="include Instant, Pommy, King and Ranger scripts")
    parser.add_argument("--extra", action="append", default=[], help="additional script path in the same release")
    parser.add_argument("--json", type=Path, help="also write all entries and source line numbers")
    parser.add_argument("--key", type=int, help="look up one signed numeric key in each owner's scope")
    args = parser.parse_args(argv)
    try:
        team = SHOWCASE
        if args.team:
            team = {}
            for item in args.team:
                who, rank = map(int, item.split(":"))
                if not 0 <= rank <= 6 or who in team:
                    raise ValueError("Use distinct AvatarIDs and eidolons 0–6")
                team[who] = rank
        result = index(Files(args.offline), team, [*(STAGE if args.stage else []), *args.extra])
        if args.json:
            args.json.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, KeyError, ValueError) as exc:
        print(f"Could not map this release layout ({exc})", file=sys.stderr)
        return 2
    matches = 0
    for who, owner in result["owners"].items():
        if args.key is not None:
            r = owner["parameters"].get(args.key)
            if r:
                matches += 1
                print(f"{who} E{team[who]}  {r['trigger']}[{r['index']}]  {r['source']}"
                      f" {r['record']} Lv{r['level']}  {r['value']}"
                      + ("  (locked)" if not r['unlocked'] else ""))
                print(BASE + owner["config"])
                for line in r["lines"][:10]:
                    print(BASE + owner["script"] + f"#L{line}")
        else:
            print(f"{who} E{team[who]}  {len(owner['parameters'])} references resolved"
                  f"  {len(owner['unresolved'])} unresolved")
    if args.key is not None:
        if not matches:
            print(f"No static binding for {args.key} on this team")
        return int(not matches)
    for entry in result["sites"]:
        short = Path(entry["source"]).stem
        num = entry["priority"] if entry["priority"] is not None else "?"
        print(f"{short}:{entry['line']}  {entry['hook']}  {entry['task']}  "
              f"{entry['key'] or '—'} ({num})  {entry['target']}")
    print("Site counts include retry and conditional paths. ? means no explicit numeric priority.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
