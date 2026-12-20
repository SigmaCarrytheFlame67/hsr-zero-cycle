"""Offline tests for the priority checker. No game data checkout is required."""
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __package__:
    from . import inspect_priority as check
else:
    import inspect_priority as check


def sample():
    def task(kind, **kwargs):
        return {"$type": "RPG.GameCore." + kind, **kwargs}

    def insert(name, priority="AvatarInsertAttackSelf"):
        return task("TurnInsertAbility", AbilityName={"Value": name}, InsertAbilityPriority=priority)

    crit = insert("Avatar_Nihilux_10_Passive_Insert_Phase01", "AvatarBuffSelf")
    emanator = insert("Avatar_Nihilux_10_Skill21_Phase01")
    fox = insert("Avatar_EvanesciaCombat_00_Insert_SelectTarget")
    mapping = {key: "DuringElationTime_" + key for key in check.REMAP}
    abilities = {"Highest": 0, "AvatarBuffSelf": 85, "AvatarInsertAttackSelf": 95, **check.REMAP}
    abilities.update({dest: number for number, dest in enumerate(mapping.values(), 71)})
    start = task("GlobalModifyInsertAbilityPriority", PriorityKeyMapping=mapping)
    end = task("GlobalModifyInsertAbilityPriority", ResetToDefault=True)
    return {
        "priority": {"ConfigList": {
            "InsertAbilityPriority": {"PriorityKeys": abilities},
            "InsertActionPriority": {"PriorityKeys": {
                "PROG_Default": 0, "StartElationTime": 50, "RestartElationTime": 51,
            }},
        }},
        "Nihilux_10": {
            "GlobalModifiers": {"MAvatar_Nihilux_10_Passive_Main": {"OnElationPointChange": [crit]}},
            "AbilityList": [{"Name": "Avatar_Nihilux_10_Passive_Insert_Phase02", "OnStart": [
                task("ModifySpecialSP"), task("AddModifier", ReferenceModifierName="MReference_CriticalDamageUp"),
            ]}],
            "Other": [crit, emanator, emanator],
        },
        "Evanescia_00": [fox, fox.copy()],
        "Pearl_00": [task("TurnInsertAction", CustomTags=[{"Value": "Pearl_Skill03_ExtraTurn"}])],
        "pamAlly": [task("TurnInsertAction", PrepareAbilityName="Avatar_W5_PamPart_PassiveSkill_InsertAbility")],
        "stageElation": {
            "AbilityList": [task("TurnInsertAction", InsertActionPriority=key, PendingInsertAbilityPriority="Highest")
                            for key in ("StartElationTime", "RestartElationTime")],
            "GlobalModifiers": {"MBattleEvent_Elation_Passive": {"_CallbackList": [
                {"Event": "OnListenElationTimeStart", "Priority": 100, "CallbackConfig": [start]},
                {"Event": "OnListenElationTimeEnd", "Priority": -100, "CallbackConfig": [end]},
            ]}},
        },
    }


class PriorityAuditTest(unittest.TestCase):
    def test_mixed_offline_layout_and_exit_codes(self):
        with TemporaryDirectory() as folder, patch.object(check, "urlopen", side_effect=AssertionError):
            for name, data in sample().items():
                path = Path(folder) / (check.FILES[name] if name == "priority" else name + ".json")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data), encoding="utf8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()):
                self.assertEqual(check.main(["--offline", folder]), 0)
                self.assertIn("0 mismatches", output.getvalue())
                path.write_text("{}", encoding="utf8")
                self.assertEqual(check.main(["--offline", folder]), 1)
                self.assertIn("DRIFT", output.getvalue())
                path.unlink()
                self.assertEqual(check.main(["--offline", folder]), 2)

    def test_pinned_remote(self):
        with patch.object(check, "urlopen", return_value=io.BytesIO(b"{}")) as fetch:
            self.assertEqual(check.read_source("priority", None), {})
        self.assertEqual(fetch.call_args.args[0],
                         f"https://raw.githubusercontent.com/{check.REPO}/{check.REV}/Config/GlobalConfig/PriorityConfig.json")

    def test_wrong_key_missing_trigger_and_reordered_effects(self):
        data = sample()
        data["priority"]["ConfigList"]["InsertActionPriority"]["PriorityKeys"]["PROG_Default"] = 100
        data["Evanescia_00"][1]["InsertAbilityPriority"] = "AvatarBuffSelf"
        data["Nihilux_10"]["AbilityList"][0]["OnStart"].reverse()
        data["Pearl_00"][0]["InsertActionPriority"] = "StartElationTime"
        data["pamAlly"].clear()
        with patch.dict(check.ABILITY_PRIORITY, AvatarBuffSelf=86):
            failed = {label for label, actual, expected in check.audit(data) if actual != expected}
        self.assertEqual(failed, {
            "InsertActionPriority.PROG_Default", "fox Avatar_EvanesciaCombat_00_Insert_SelectTarget",
            "Aha inserted payload order", "Pearl extra turn InsertActionPriority",
            "Pommy enhanced basic InsertActionPriority", "scheduler aha_crit AvatarBuffSelf",
        })

    def test_changed_remap_or_missing_reset(self):
        data = sample()
        start, end = data["stageElation"]["GlobalModifiers"]["MBattleEvent_Elation_Passive"]["_CallbackList"]
        start["CallbackConfig"][0]["PriorityKeyMapping"]["UseElationSkill"] = "AvatarBuffSelf"
        end["CallbackConfig"].clear()
        failed = {label for label, actual, expected in check.audit(data) if actual != expected}
        self.assertEqual(failed, {"Stage UseElationSkill remap", "Stage end ResetToDefault"})


if __name__ == "__main__":
    unittest.main()
