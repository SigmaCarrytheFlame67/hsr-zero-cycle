"""Independent Energy and Master Fox audit for Bilibili BV1ThsT6aE5P.

Run python tools/fox_audit.py [--sensitivity | --csv] from the project root.
The input is an action transcript, the panel DEF values and the stated build.
No solver, downloaded data or observed damage, HP loss or meters are inputs.

Source key for the line numbers below
https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25
  Eva, Pearl, Aha = Config/ConfigAbility/Avatar/Avatar_{Evanescia_00,
      Pearl_00,Nihilux_10}_Ability.json respectively
  Stage = Config/ConfigAbility/BattleEvent/StageAbility_Elation.json
  Numeric IDs refer to ExcelOutput/*.json records.

This tests the resource feasibility of a proposed order. It does not choose
actions, assign kill ownership from damage, prove buff lifetimes, or identify
which Fox created a deferred E1 insert. See NOTES for the open assumptions.
"""
from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass, replace
from decimal import Decimal as D

# RelicMainAffixConfig 56/2 +15 and EquipmentSkillConfig 23058 S1, params 4-7.
MAX_ENERGY = 480
COST = 240  # Ult and Fox each spend 240 of their own resource.
ROPE = D("0.031104") + 15 * D("0.010886001")
CONE = D("0.1") + min(MAX_ENERGY - 120, 360) // 10 * D("0.0029999998")
ERR = 1 + ROPE + CONE
SHARE = D("0.5")    # AvatarSkillTreeConfig 1505101, param 5
RECYCLE = D("0.5")  # 1505103, param 1
BLOCK = D("0.6")    # AvatarSkillConfig 150304 Lv10, params 2 and 5
DAMAGE_PER_CB = 200
PANEL_DEF = (1020, 1111, 946, 3071)  # Eva, Yao Guang, Aha, Pearl
# MonsterConfig 501402404, MonsterTemplateConfig 5014024, HardLevelGroup
# (1,90), EliteGroup 92. Both attack modifiers equal 1. The +240 DEF comes
# from Aha's Big Help Lv3. MonsterSkillConfig Skill01/04/02 param 1 and
# Skill03 rage param 1. A multi-hit attack's damage fractions sum to one.
ATK = 18 * D("36.821384")
COEFF = {"single": D(3), "aoe1": D("1.5") * D("1.3"), "aoe2": 3 * D("1.3")}


def incoming(attack: str, defense: int) -> D:
    """Damage before Pearl's reduction, using the level 90 attacker."""
    k = 200 + 10 * 90
    return ATK * COEFF[attack] * k / (k + defense + 240)


@dataclass(frozen=True)
class Scenario:
    p1_kill: str = "during"  # relative to P1 U2
    p2_kills: tuple[int, ...] = (0, 2, 1, 1)  # U1, Fox, U2, U3
    aha_e2: bool = True
    aha_marked: bool = True
    rebank: bool = True
    shield_return: bool = True
    extra_turn_tick: bool = False
    hit_credits: tuple[int, int, int] = (1, 1, 0)  # AoE 1, AoE 2, after Aha tick
    deferred_e1: str = "p2"  # p2, immediate or omit
    def_offset: int = 0
    # Counterfactual only. Stage 2438-2555 pays out after the four casts.
    extra_aha_energy: bool = False


REFERENCE = Scenario()
VARIANTS = {
    "reference": REFERENCE,
    "p1-early-kill": replace(REFERENCE, p1_kill="before"),
    "p1-no-kill": replace(REFERENCE, p1_kill="none"),
    "p2-one-fox-kill": replace(REFERENCE, p2_kills=(0, 1, 1, 1)),
    "p2-no-u2-kill": replace(REFERENCE, p2_kills=(0, 2, 0, 1)),
    "p2-split": replace(REFERENCE, p2_kills=(1, 1, 1, 1)),
    "p2-two-on-u1": replace(REFERENCE, p2_kills=(2, 0, 1, 1)),
    "aha-no-e2": replace(REFERENCE, aha_e2=False),
    "aha-unmarked": replace(REFERENCE, aha_marked=False),
    "double-count-aha": replace(REFERENCE, extra_aha_energy=True),
    "no-rebank": replace(REFERENCE, rebank=False),
    "no-shield-return": replace(REFERENCE, shield_return=False),
    "tick-on-extra": replace(REFERENCE, extra_turn_tick=True),
    "one-hit-credit": replace(REFERENCE, hit_credits=(1, 0, 0)),
    "three-hit-credits": replace(REFERENCE, hit_credits=(1, 2, 0)),
    "late-hit-credit": replace(REFERENCE, hit_credits=(1, 0, 1)),
    "immediate-e1": replace(REFERENCE, deferred_e1="immediate"),
    "omit-e1": replace(REFERENCE, deferred_e1="omit"),
    "def-plus-one": replace(REFERENCE, def_offset=1),
}


@dataclass(frozen=True)
class Row:
    time: str
    event: str
    energy: D
    fox: D
    bank: D
    cb_flow: D
    pt: D
    queued: bool
    boosted_cast: bool

    @property
    def percent(self) -> D:
        return 100 * self.fox / COST


class Unavailable(ValueError):
    """The proposed order asks for a Fox attack or Ult too early."""


class Ledger:
    def __init__(self, case: Scenario = REFERENCE):
        self.case = case
        self.energy = self.fox = self.cb_flow = D(MAX_ENERGY // 2)
        self.bank = self.pt = D(0)
        self.pearl_cb = D(20)  # Stage paid Pearl before Eva applied marks.
        self.ascended = self.queued = False
        self.rows: list[Row] = []

    def record(self, time, event, boosted=False):
        self.rows.append(Row(time, event, self.energy, self.fox, self.bank,
                             self.cb_flow, self.pt, self.queued, boosted))

    def add_cb(self, amount):
        # Eva 3042-3195. Only positive CB increments build Party Trick (PT).
        # A single pending boost survives until consumed by an Ult.
        self.cb_flow += amount
        if self.ascended and amount > 0:
            self.pt += amount
            if self.pt >= 480:
                self.pt %= 480
                self.queued = True

    def gain(self, amount, kind="base"):
        # Eva 3799-4090. Each sync blocks the reverse sync. Refund and break
        # are fixed. A CB packet awards at most 100 base Energy.
        if kind == "cb":
            self.add_cb(amount)
            amount = min(amount, 100)
        if kind in ("base", "cb"):
            amount *= ERR
        actual = min(MAX_ENERGY - self.energy, amount)
        self.energy += actual
        self.fox += min(actual, COST)
        if kind in ("base", "break"):
            self.add_cb(actual)
        # Eva 3460-3510 listens for ClampedAdd, even during a fixed refund.
        if self.ascended and (kind != "refund" or self.case.rebank):
            cap = 240 if self.case.aha_e2 else 60  # 150529 Lv2 vs Lv1
            self.bank = min(D(cap), self.bank + (amount - actual))

    def pearl(self, amount):
        # 150304, 150329. Eva takes half before Pearl's own cap. We do not
        # treat a discarded overcap as a second CB removal event.
        self.gain(amount * SHARE, "cb")
        cap = 75 if self.ascended else 50
        self.pearl_cb = min(D(cap), self.pearl_cb + amount * (1 - SHARE))

    def shield(self, attack, defenses):
        # Pearl 7437-7777 and Eva 4639-4750. PierceCost can merge its CB.
        damage = sum(incoming(attack, d + self.case.def_offset) for d in defenses)
        spent = damage * BLOCK / DAMAGE_PER_CB
        if spent > self.pearl_cb:
            raise ValueError("Insufficient Pearl CB for the assumed absorption")
        self.pearl_cb -= spent
        if self.case.shield_return:
            self.gain(spent * RECYCLE, "cb")

    def settle(self, amount):
        # Stage 2438-2555. Each Elation unit receives the Instant payout.
        self.gain(amount, "cb")          # Eva
        self.pearl(amount)               # Pearl
        self.gain(amount * SHARE, "cb")  # Yao Guang
        if self.case.aha_marked:
            self.gain(amount * SHARE, "cb")

    def elation(self):
        # AvatarSkillConfig 150520 + AvatarRankConfig 150501 param 2.
        self.gain(5)
        self.gain(5 + 10, "cb")

    def spend_fox(self, time, kills=0):
        if self.fox < COST:
            raise Unavailable(f"{time} Fox short by {COST - self.fox:.3f}")
        self.fox -= COST  # Eva 2095-2126, 2454-2539 and 150504 param 4
        self.gain(10)
        for _ in range(kills):
            self.gain(10)
        self.record(time, "Fox")

    def ult(self, time, name, kills=0):
        if self.energy < COST:
            raise Unavailable(f"{time} {name} short by {COST - self.energy:.3f}")
        boosted, self.queued = self.queued, False
        self.energy -= COST
        self.gain(5)  # 150503 SPBase
        for _ in range(kills):
            self.gain(10)
        # Eva 3350-3446. Empty the bank first, then restore without ERR.
        refund, self.bank = self.bank, D(0)
        self.gain(refund, "refund")
        self.record(time, name, boosted)

    def run(self):
        c = self.case
        # Stage 1818-1862 at -90, Eva marks 4350-4443 at -85, Pearl
        # technique 6170/6681 at -81, Eva technique 5120/5235 at -60.
        # 150507 has no SPBase. No extra +20 base Energy for opening damage.
        self.gain(20, "cb")
        self.pearl(20)
        self.gain(20, "cb")
        self.record("0:10", "Entry")
        self.spend_fox("0:14")
        self.elation()
        self.settle(20)
        self.elation()
        self.record("0:24", "Instant + E1")
        self.shield("single", [PANEL_DEF[1]])
        self.record("0:27", "Hit on Yao Guang")
        self.ult("0:30", "P1 U1")

        # Pearl 150303 params 3,7,8 and Pearl 8678-9024. Her Ult gives
        # herself 20. Temporary CB on Yao splits 15/15. Removal of Yao's
        # remaining 15 yields 7.5 via Eva's A6. No Eva Energy for the Basic.
        self.pearl(20)
        self.gain(30 * SHARE, "cb")
        if c.extra_turn_tick:
            self.pearl(5)
        self.record("0:40", "Yao extra turn")
        self.gain(30 * (1 - SHARE) * RECYCLE, "cb")
        self.record("0:43", "Yao turn ends")
        self.spend_fox("0:45")
        self.elation()
        self.record("0:53", "E1")
        self.elation()
        self.record("1:04", "Instant attack")
        self.settle(40)
        self.record("1:05", "Instant payout")
        # Aha 4-48 gives SkillAha +1 level at E2. The first Ult activates
        # the path. There is no separate lump sum in the reference case.
        self.ascended = True
        if c.extra_aha_energy:
            self.gain(100)
        if c.p1_kill == "before":
            self.gain(10)
        self.record("1:10", "Before P1 U2")
        self.ult("1:12", "P1 U2", int(c.p1_kill == "during"))
        self.spend_fox("1:17")
        if c.deferred_e1 == "immediate":
            self.elation()
            self.record("1:17", "Immediate E1")
        self.ult("1:18", "P1 U3")
        self.gain(MAX_ENERGY - self.energy, "break")
        self.record("1:25", "P1 break")
        self.spend_fox("1:27")
        self.elation()
        self.record("1:29", "E1")
        self.ult("1:31", "P1 U4")

        # Eva 2454-2520 and 6506-6645. A retry can cross waves. The
        # current transcript fixes the attack window, not its parent.
        if c.deferred_e1 == "p2":
            self.gain(5)
        self.record("1:47", "Elation attack" if c.deferred_e1 == "p2" else "P2 start")
        if c.deferred_e1 == "p2":
            self.gain(15, "cb")
            self.record("1:48", "Elation CB")
        # MonsterSkillConfig 501402404 and 501402402, SPHitBase 10 each.
        # Keep damage fixed when varying the number of Energy packets.
        first, second, late = c.hit_credits
        for _ in range(first):
            self.gain(10)
        self.shield("aoe1", PANEL_DEF)
        self.record("1:49", "First AoE")
        for _ in range(second):
            self.gain(10)
        self.shield("aoe2", PANEL_DEF)
        self.record("1:55", "Second AoE")
        self.pearl(5)  # 1503102. Natural ally turns give Pearl 5 before share.
        self.record("1:56", "Aha turn tick")
        # Aha A2 (1511101, Aha 1094-1178) deals damage using the selected
        # ally and gives team boost. No direct Eva Energy or kill assumed.
        for _ in range(late):
            self.gain(10)
        if late:
            self.record("1:57", "Late hit credit")
        self.pearl(5)
        self.gain(30)  # 150502 SPBase
        self.record("2:01", "Eva Skill")
        self.pearl(20)
        self.record("2:08", "Pearl Ult")
        self.elation()
        self.record("2:18", "Instant attack")
        self.settle(40)
        self.record("2:21", "Instant payout")
        self.spend_fox("2:22")
        if c.extra_turn_tick:
            self.pearl(5)
        self.gain(30, "cb")
        self.gain(30)
        # 150329 Lv2/Lv1 retains 20%/10%. Removal does not roll back PT.
        retention = D("0.2") if c.aha_e2 else D("0.1")
        self.add_cb(-30 * (1 - retention))
        self.record("2:25", "Extra Eva Skill")
        self.elation()
        self.record("2:26", "E1")
        u1, fox, u2, u3 = c.p2_kills
        self.ult("2:38", "P2 U1", u1)
        self.spend_fox("2:40", fox)
        self.elation()
        self.record("2:43", "E1")
        self.ult("2:52", "P2 U2", u2)
        self.ult("2:58", "P2 U3", u3)
        self.pearl(5)
        self.gain(30)
        self.record("3:01", "Eva Skill")
        self.gain(MAX_ENERGY - self.energy, "break")
        self.record("3:04", "P2 break")
        self.spend_fox("3:08")
        # Avatar_Common_Ability.json L499-548. Only final OnTriggerDeath
        # pays another +10 base. A phase transition does not. Record at hit,
        # not selection. The HUD still reads 82% during the cut-in.
        self.ult("3:17", "P2 U4", kills=1)
        return self.rows


NOTES = """Approximate video times. Each row follows the named event.
Fox% uses unrounded charge. Check both sides of the 1:56 turn tick.
CB flow = starting CB + gains - modeled Pearl removal. Ordinary expiry,
other teammate losses and fraction rounding are unresolved. Do not use it
as current held CB. PT and boosts assume no further positive CB events.
Assumptions include half-full entry, Aha marked, full fixed break refills,
10 base Energy per credited kill, two AoE credits, and shield recovery.
Reference P1 credits U2. P2 credits Fox twice, U2, U3 and the final boss kill on U4.
The 1:56 Aha A2 hit has no assumed kill. Aha E2 raises the bank cap to 240.
Kill ownership, exact E1 parentage and queue order are not inferred.
Scenarios test one change at a time. A stopped row marks an unavailable action."""


def sensitivity():
    times = ("1:05", "1:17", "1:47", "1:55", "1:56", "2:18", "2:52", "3:17")
    print(f"{'Fox% by scenario':<19}", *(f"{t:>7}" for t in times), " status")
    for name, case in VARIANTS.items():
        ledger = Ledger(case)
        status = "complete"
        try:
            ledger.run()
        except Unavailable as exc:
            status = str(exc)
        # At 1:17 show the Fox itself, before any hypothetical immediate E1.
        values = {}
        for row in ledger.rows:
            values.setdefault(row.time, f"{row.percent:.3f}")
        print(f"{name:<19}", *(f"{values.get(t, '-'):>7}" for t in times), "", status)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--scenario", choices=VARIANTS, default="reference")
    group.add_argument("--sensitivity", action="store_true", help="compare scenario checkpoints")
    parser.add_argument("--csv", action="store_true", help="write one ledger to stdout as CSV")
    args = parser.parse_args()
    if args.csv and args.sensitivity:
        parser.error("--csv requires one scenario")
    if args.sensitivity:
        sensitivity()
        print("\n" + NOTES)
        return
    ledger = Ledger(VARIANTS[args.scenario])
    stopped = None
    try:
        ledger.run()
    except Unavailable as exc:
        stopped = str(exc)
    if args.csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("time", "event", "energy", "fox", "fox_pct", "bank",
                         "cb_flow_before_ordinary_expiry", "pt", "boost_pending", "boost_used"))
        for r in ledger.rows:
            writer.writerow((r.time, r.event, r.energy, r.fox, r.percent, r.bank,
                             r.cb_flow, r.pt, int(r.queued), int(r.boosted_cast)))
    else:
        print(f"{args.scenario}   ERR {ERR}   Enemy ATK {ATK}\n")
        print("Time  Event                Energy      Fox     Fox%     Bank  CB flow       PT  Boost")
        for r in ledger.rows:
            boost = "used" if r.boosted_cast else "queued" if r.queued else ""
            print(f"{r.time}  {r.event:<18} {r.energy:8.3f} {r.fox:8.3f} {r.percent:8.3f} "
                  f"{r.bank:8.3f} {r.cb_flow:8.3f} {r.pt:8.3f}  {boost}")
        print("\n" + NOTES)
    if stopped:
        raise SystemExit(stopped)


if __name__ == "__main__":
    main()
