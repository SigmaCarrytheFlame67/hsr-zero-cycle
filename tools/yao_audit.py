"""Independent check of the 0:40 Yao Guang Basic in Bilibili BV1ThsT6aE5P.

Run python tools/yao_audit.py from the project root. Inputs are the build,
the targeted enemies and the preceding actions. No meter or damage readings
enter the predictions. Each possible Great Boon target is evaluated separately.

Release data at https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25
Line references below use Config/ConfigAbility/Avatar/Avatar_*_Ability.json,
Monster/Monster_W5_Ranger_00_Ability_IF.json and BattleEvent/StageAbility_Elation.json.
Record IDs refer to ExcelOutput. The panel is from the end of the showcase.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal as D
from functools import lru_cache
from math import floor
from typing import Iterable


PHYSICAL, KING, FIRE = "Physical", "King", "Fire"
IMAGINARY, QUANTUM = "Imaginary", "Quantum"
BLAST = (PHYSICAL, KING, FIRE)
CAP = 16  # MonsterSkillConfig 50130{4,5,6,7}203, params [8, 1, 2, 16].
PANEL_ATK = 1868
PANEL_SPD = 177
BIG_HELP_ATK, BIG_HELP_SPD = 300, 12  # MazeBuff 3034013, Lv3


@lru_cache(maxsize=1)
def panel_cd() -> D:
    """Recover the possible CRIT DMG from the displayed 92.7% alone.

    Yao's base is 50%. No trace, set or cone adds panel CD on this build.
    A CD body would already exceed the panel. RelicSubAffixConfig group 5,
    affix 9, normalized to the six decimals in solver/data/starrailres.
    """
    values = set()
    for rolls in range(6 * 6 + 1):
        for steps in range(2 * rolls + 1):
            cd = D(".50") + rolls * D(".05184") + steps * D(".00648")
            if floor(1000 * cd) == 927:  # truncate to tenths of a percent
                values.add(cd)
    if len(values) != 1:
        raise ValueError(f"Ambiguous five-star CD totals: {values}")
    return values.pop()


def held_cb(*, temporary: int = 30, share_temporary: bool = True) -> D:
    """At Basic, before Pearl removes the actual temporary gain.

    Stage 1844 grants 20 before Eva's mark. The opening Instant grants 20
    (2509–2535). Eva 4443–4638 shares 50% of later grants with the mark.
    Pearl 8634–8910 uses AddElationEchoPoint for the extra turn's 30 CB.
    With sharing enabled, she measures 15 on Yao and removes it at 8926–9028.
    """
    share = D(".5")  # AvatarSkillTreeConfig 1505101
    return 20 + 20 * (1 - share) + temporary * (1 - share if share_temporary else 1)


@dataclass(frozen=True)
class Prediction:
    # Half-open intervals retain the hidden fractional ATK from the build.
    split_range: tuple[D, D]
    boon: D

    @property
    def total_range(self) -> tuple[D, D]:
        low, high = self.split_range
        return 4 * low + self.boon, 4 * high + self.boon


def predict(target: str, *, cb: D | None = None, aha_buff: bool = False) -> Prediction:
    """Damage to Fire. The other two targets are immune to Physical here.

    Assume five-star gear, no Physical DMG orb, Broken Keel active and the
    shown max-level traces. Panel CR 84.2% plus 18% Diviner guarantees CRIT.
    The counterfactual activates Aha's +40% CRIT DMG early (Nihilux_10 1642).
    """
    if target not in BLAST:
        raise ValueError("Great Boon must choose one of the three surviving targets")
    if cb is None:
        cb = held_cb()
    if cb < 0:
        raise ValueError("CB cannot be negative")
    # Big Help, Yao 1502102, Keel and Dreamlit. The +40% is additive.
    crit = 1 + panel_cd() + D(".30") + D(".60") + D(".10") + D(".12")
    if aha_buff:
        crit += D(".40")

    # Woe (Yao 1414), Master Fox (Eva 2198, 6026) and Eva's S1
    # (Equip/Equip42.json 396–471). All three include the Rangers.
    taken = 1 + D(".16") + D(".12") + D(".15")
    # Unbroken lv90 Fire Ranger 5013052, zero Physical RES. Pam SkillEX04
    # 501402414 reduces damage by 75% while the field is up.
    common = crit * D(".90") * (1 - D(".75"))
    # Basic lv6 150201, four 25% splits, each adjacent target gets 30% ATK.
    # Yao 3–148 and 4097–4419. The stage's Skill / Ult bonus is inapplicable.
    per_atk = D(".30") / 4 * common * taken * 1000 / (1000 + 1100)
    atk = PANEL_ATK + BIG_HELP_ATK
    splits = (atk * per_atk, (atk + 1) * per_atk)
    if target != FIRE:
        return Prediction(splits, D(0))

    # Trace nodes, 1502101, Mushy S5, Diviner and Dreamlit, then Yao's Zone.
    speed_bonus = D(".30") + (PANEL_SPD + BIG_HELP_SPD - 120) * D(".01")
    elation = (D(".10") + speed_bonus + D(".20") + D(".10") + D(".16")) * D("1.20")
    # Ruinous Embers 3110018, StrongChallengeEX_Environment_Ability.json
    # 3160–3326 (TeamDark), and three different Mushy S5 wearers.
    # Equip/Equip40.json 202–276 stacks by caster, only for Elation packets.
    elation_taken = taken + D(".15") + 3 * D(".10")
    # Yao 2867–2898 reads her own CB. ElationBasicLevelDamage lv80, talent
    # 150204 lv10, Aha E1 Merrymake, Yao E1 DEF ignore (3954–3997).
    punchline = 1 + 5 * cb / (cb + 240)
    boon = (D("7535.107") * D(".20") * common * (1 + elation) * D("1.15")
            * punchline * elation_taken * 1000 / (1000 + 1100 * D(".80")))
    return Prediction(splits, boon)


def attack(fields: dict[str, int], direct: Iterable[str],
           elation: Iterable[str]) -> dict[str, int]:
    """Resolve one attack. A capped counter represents a collapsed field.

    Ranger 10285–10646 latches direct contact and any Elation packet per
    target, even if physical immunity set the damage to zero. 10647–10713
    updates the preview. 10957–11440 commits once, queues Skill05 at cap
    and clears the latches. An indirect packet alone cannot open an attack.
    """
    touched, upgraded = set(direct), set(elation)
    return {name: min(CAP, count + (1 + int(name in upgraded) if name in touched else 0))
            for name, count in fields.items()}


def phase_one(target: str) -> dict[str, dict[str, int]]:
    """Return field states for a boss-centered Basic and one random rider.

    Yao 2899–3188 picks one living attack target with ByRandom. Only an SP
    spend permits a second pick. Pearl's all-target rider (3132, 9590–9634)
    was consumed by Yao's opening Elation Skill. No sampling weights assumed.
    """
    if target not in BLAST:
        raise ValueError("Target was not hit by Basic")
    fields = {PHYSICAL: 0, FIRE: 0}
    # Pearl's Instant skill only buffs. Each of the other three attacks has
    # Elation on every enemy, as do Fox, E1 and the opening Ultimate.
    rows = {}
    for event in ("Fox 1", "Yao", "Eva", "Aha", "E1 #1", "Ult 1"):
        fields = attack(fields, fields, fields)
        rows[event] = fields
    rows["Basic"] = attack(fields, BLAST * 4, [target])
    rows["Fox 2"] = attack(rows["Basic"], BLAST, BLAST)
    rows["E1 #2"] = attack(rows["Fox 2"], BLAST, BLAST)
    return rows


def phase_two() -> dict[str, dict[str, int]]:
    """Cross-check the rule on both blast placements at 2:02 and 2:24."""
    all_rangers = (PHYSICAL, IMAGINARY, QUANTUM, FIRE)
    fields = dict.fromkeys(all_rangers, 0)
    left = (PHYSICAL, IMAGINARY, KING)
    right = (KING, QUANTUM, FIRE)
    # Eva 510–859 ends with Elation on primary and both adjacent targets.
    # Aha's Skill21 hits all (1056–1148). Pommy's shot hits only King.
    rows = {}
    for event, targets in (("E1 carry", all_rangers), ("Aha Skill", all_rangers),
                           ("Eva left", left), ("Yao", all_rangers), ("Eva", all_rangers),
                           ("Aha", all_rangers), ("Fox", all_rangers), ("Eva right", right),
                           ("E1", all_rangers)):
        fields = attack(fields, targets, targets)
        rows[event] = fields
    return rows


def main() -> None:
    print(f"Yao Guang, projected panel CRIT DMG {100 * panel_cd():.3f}%")
    print("P1 fields (Physical, Fire), 16 means collapsed")
    print("Boon target    Basic    Fox 2    E1 #2    Fire damage [lower, upper)")
    for target in BLAST:
        rows = phase_one(target)
        states = "   ".join("/".join(map(str, rows[k].values()))
                            for k in ("Basic", "Fox 2", "E1 #2"))
        lo, hi = predict(target).total_range
        print(f"{target:12}   {states}    [{lo:.4f}, {hi:.4f})")
    print("Fire branch, raw damage before display truncation")
    print("Scenario                    CB   Each Basic split       Great Boon")
    for label, cb, buff in (("No temporary CB", held_cb(temporary=0), False),
                            ("Shared temporary CB", held_cb(), False),
                            ("Unshared temporary CB", held_cb(share_temporary=False), False),
                            ("Aha CRIT DMG early", held_cb(), True)):
        p = predict(FIRE, cb=cb, aha_buff=buff)
        lo, hi = p.split_range
        print(f"{label:26}  {cb:2.0f}   [{lo:.4f}, {hi:.4f})   {p.boon:.4f}")
    print("Each line already crits. The last line adds Aha's 40% CRIT DMG before Basic.")
    print("Sum the unrounded packets. The hidden ATK fraction can change the final digit.")
    print("P2 fields (Physical, Imaginary, Quantum, Fire)")
    for event, fields in phase_two().items():
        print(f"{event:12}  " + "/".join(map(str, fields.values())))


if __name__ == "__main__":
    main()
