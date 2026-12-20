"""Strict replay of BV1ThsT6aE5P on the ordinary solver state machine.

The fixture fixes decisions and ONE assignment of rolls, never damage, HP,
resources, or next actions. --seed N discards all conditioned rolls including
the opening hit. Time labels and screen checks are attached after execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from functools import lru_cache
import itertools
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))
import roster
import universal_sim as sim
if __package__:
    from .panel_grid import attack_grid, attack_candidates
else:
    from panel_grid import attack_grid, attack_candidates

# Slots are zero based. Wait closes one opportunity to buffer an Ultimate,
# not a delay in AV. The log distinguishes inputs from animations played.
WAIT = ("wait", -1, -1)
EVA = ("ult", 0, 0)
YAO = ("ult", 1, 1)
AHA = ("ult", 2, 2)
INPUTS = (
    EVA, ("ult", 3, 1), ("basic", 1, -10), YAO, WAIT, WAIT, AHA, WAIT,
    # Queue EVA #3 during #2. Queue EVA #4 and Aha while Fox #4 runs.
    EVA, EVA, EVA, AHA, WAIT,
    WAIT, WAIT, ("skill", 2, 0), WAIT, WAIT, ("skill", 0, -12),
    YAO, ("ult", 3, 0), WAIT, WAIT, WAIT, ("skill", 0, -13),
    EVA, WAIT, EVA, WAIT, EVA, ("skill", 0, -10), EVA, WAIT,
)


@dataclass(frozen=True)
class Rolls:
    bounces: str = ""
    boons: str = ""
    crits: str = ""


# K King, P Physical, F Fire, Q Quantum, I Imaginary.
# Crit bits only for susceptible packets with a nontrivial roll. The engine
# visits King first, then surviving adds in screen order. Some assignments
# below are interchangeable. In particular the video cannot recover their
# exact order or the target of every immune roll. No hidden RNG seed implied.
WITNESS = {
    "entry_1": Rolls("", "K"),
    "fox_1": Rolls("", "K"),
    "instant_Yao_1": Rolls("FFKKK", "K"),
    "instant_Eva_1": Rolls("", "K"),
    "instant_Aha_1": Rolls("", "P", "1101111"),
    "e1_1": Rolls("", "K"),
    "ult_Eva_1": Rolls("KKKKKF", "K"),
    "basic_Yao_1": Rolls("", "F"),
    "fox_2": Rolls("", "K"),
    "e1_2": Rolls("", "K"),
    "instant_Yao_2": Rolls("KPKFF", "F"),
    "instant_Eva_2": Rolls("", "P"),
    "instant_Aha_2": Rolls("", "K", "0111101"),
    "ult_Aha_1": Rolls("KPPKF", "K", "111111111"),
    "ult_Eva_2": Rolls("KKKFKFK", "K"),
    "fox_3": Rolls("", "K"),
    "ult_Eva_3": Rolls("K" * 9, "K"),
    "fox_4": Rolls("", "K"),
    "e1_3": Rolls("", "K"),
    "ult_Eva_4": Rolls("K" * 9, "K"),
    "ult_Aha_2": Rolls("K" * 5, "", "111111"),
    "e1_4": Rolls("", "I"),
    "emanator_1": Rolls("", "P", "1111"),
    "skill_Eva_1": Rolls("", "IK"),
    "instant_Yao_3": Rolls("IIQKK", "K"),
    "instant_Eva_3": Rolls("", "Q"),
    "instant_Aha_3": Rolls("", "P", "1101111"),
    "fox_5": Rolls("", "I"),
    "skill_Eva_2": Rolls("", "QK"),
    "e1_5": Rolls("", "K"),
    "ult_Eva_5": Rolls("IFIFQF", "F"),
    "fox_6": Rolls("", "Q"),
    "e1_6": Rolls("", "Q"),
    "ult_Eva_6": Rolls("KKQPPP", "K"),
    "ult_Eva_7": Rolls("KKKKKKP", "K"),
    "skill_Eva_3": Rolls("", "KK"),
    "fox_7": Rolls("", "K"),
    "ult_Eva_8": Rolls("K" * 9),
}

NAMES = ("Eva", "Yao", "Aha", "Pearl")


@lru_cache(maxsize=1)
def representative():
    """Deterministic tie-break before looking at damage. Fewest ATK rolls."""
    def choose(char_id):
        return float(min(attack_grid(char_id), key=lambda v: (
            v.flat_rolls + v.pct_rolls, v.value)).value)
    return choose("1505"), choose("1502")


def team(attack=None):
    raw = roster.presets()[1]["units"]
    units = [sim.UnitSpec.from_ui(i, item) for i, item in enumerate(raw)]
    if [u.char_id for u in units] != ["1505", "1502", "1511", "1503"]:
        raise ValueError("Record preset has changed")
    for unit, value in zip(units[:2], attack or representative(), strict=True):
        unit.atk = unit.orig_atk = value
    return units


def short(target):
    return "K" if target == "boss" else target.elem[0]


class Divergence(ValueError):
    """The replay asked for a roll or decision that is not available."""


class Replay(sim.UniversalSim):
    """Add an observer and optionally replace just the RNG decisions."""
    def __init__(self, units, *, seed=None, rolls=None, opening=None):
        if seed is not None and rolls is not None:
            raise ValueError("Choose sampled or conditioned rolls")
        if opening is None and seed is None:
            opening = 1
        super().__init__(units, as_buff="banana", seed=seed or 0,
                         forced_hits=[] if opening is None else [opening],
                         max_av=.1)
        self.witness = (WITNESS if rolls is None else rolls) if seed is None else None
        self.record = True
        self.counts = Counter()
        self.event = ""
        self.actions = []
        self.packets = []
        self.decisions = []
        self.kills = []
        self.refills = []
        self.consumed = set()

    def _state(self):
        adds = " ".join(f"{t.elem[0]}{'*' if t.second_bar else ''}={t.hp:.2f}"
                        for t in self.adds if not t.dead)
        return {
            "phase": self.phase, "elapsed_av": self.av, "energy": self.energy[0],
            "cb": self.cb(0), "pt": self.eva_party, "ready": int(self.eva_boost),
            "overflow": self.eva_overflow, "fox": self.eva_fox_acc,
            "fox_pct": self.eva_fox_acc / 2.4, "pl": self.points,
            "pommy": self.pommy, "wish": self.aha_wish, "sp": self.sp,
            "king_hp": self.boss_hp, "toughness": self.boss_tough,
            "stacks": self.stacks, "broken": int(self.broken),
            "protected": int(self.boss_weakness_protected()), "ranger_hp": adds,
            "yao_energy": self.energy[1], "yao_cb": self.cb(1),
            "aha_cb": self.cb(2), "pearl_cb": self.cb(3),
        }

    def _observe(self, event, slot=-1):
        if self.event:
            self._close_event()
        if not event:
            self.event = ""
            return
        tag = event if slot == -1 else f"{event}_{NAMES[slot]}"
        self.counts[tag] += 1
        self.event = f"{tag}_{self.counts[tag]}"
        self.rolls = Rolls()
        self.damage_before = self.damage_total
        self.hits_before = len(self.hit_log)
        self.timeline_before = len(self.timeline)
        self.before = self._state()
        self.refund = 0.
        self.ult_snapshot = None

    def _close_event(self):
        if self.witness is not None:
            required = self.witness.get(self.event, Rolls())
            if self.rolls != required:
                raise Divergence(f"{self.event} used {self.rolls} from {required}")
            if self.event in self.witness:
                self.consumed.add(self.event)
        entry = self.before
        state = self._state()
        damage = self.damage_total - self.damage_before
        snapshot = self.ult_snapshot or ("", "", "", "", "", "")
        # Field HP loss, Voracity and HP caps do not enter damage_total.
        lost = sum(float(x.split("=")[1]) for x in entry["ranger_hp"].split())
        lost -= sum(float(x.split("=")[1]) for x in state["ranger_hp"].split())
        self.actions.append({
            "event": self.event, **state, "damage": damage, "display": int(damage),
            "before_energy": entry["energy"], "before_cb": entry["cb"],
            "before_pt": entry["pt"], "before_ready": entry["ready"],
            "before_pl": entry["pl"], "before_fox_pct": entry["fox_pct"],
            "before_overflow": entry["overflow"], "refund": self.refund,
            "before_king_hp": entry["king_hp"], "before_toughness": entry["toughness"],
            "before_stacks": entry["stacks"], "before_protected": entry["protected"],
            "before_broken": entry["broken"],
            "hit_cb": snapshot[0], "effective_cb": snapshot[1], "hit_pt": snapshot[2],
            "boost": snapshot[3], "field_loss": lost if self.event.startswith("field_") else "",
            "bounces": self.rolls.bounces, "boons": self.rolls.boons, "crit_bits": self.rolls.crits,
            "kills": " ".join(v for ev, v in self.kills if ev == self.event),
            "refills": " ".join(f"{v} +{hp}" for ev, v, hp in self.refills if ev == self.event),
            "pending_abilities": " ".join(self.inserts.abilities),
            "pending_actions": " ".join(a[0] for a in self.inserts.actions),
            "at_close": " ".join(a[0] for a in self.inserts.after),
        })
        for seq, (actor, target, kind, coef, crit, amount, tough) in enumerate(
                self.hit_log[self.hits_before:], 1):
            self.packets.append(dict(event=self.event, packet=seq, actor=NAMES[actor],
                                     target=target, kind=kind, coefficient=coef,
                                     critical=int(crit), damage=amount, toughness_before=tough))

    def _settle_kills(self):
        self.kills.extend((self.event, victim) for _, victim in self._kill_credits)
        targets = [a for a in self.adds if a.pending_refill]
        super()._settle_kills()
        self.refills.extend((self.event, a.elem, int(a.max_hp)) for a in targets)

    def gain_energy(self, i, base=0., fixed=0., couple=True, count_fox=True):
        if i == self.eva_slot and fixed and not couple:
            self.refund += fixed
        super().gain_energy(i, base, fixed, couple, count_fox)

    def _read(self, kind):
        book = getattr(self.witness.get(self.event, Rolls()), kind)
        index = len(getattr(self.rolls, kind))
        if index >= len(book):
            raise Divergence(f"Missing {self.event} {kind}[{index}]")
        return book[index]

    def _random_target(self, reason, targets):
        kind = "boons" if reason == "Great Boon" else "bounces"
        if self.witness is None:
            pick = super()._random_target(reason, targets)
        else:
            want = self._read(kind)
            possible = {short(t): t for t in targets}
            if want not in possible:
                raise Divergence(f"{self.event} {reason} needs {want}, legal {tuple(possible)}")
            pick = possible[want]
            self._log(f"[RNG] {reason} -> {'King' if pick == 'boss' else pick.elem}")
        b, g, c = self.rolls.bounces, self.rolls.boons, self.rolls.crits
        self.rolls = Rolls(b + short(pick), g, c) if kind == "bounces" else Rolls(b, g + short(pick), c)
        return pick

    def _critical(self, rate, actor, target, kind, coef):
        if rate >= 1. or rate <= 0.:
            return rate >= 1.
        if self.witness is None:
            yes = super()._critical(rate, actor, target, kind, coef)
        else:
            bit = self._read("crits")
            if bit not in ("0", "1"):
                raise Divergence(f"{self.event} invalid crit bit {bit!r}")
            yes = bit == "1"
        self.rolls = Rolls(self.rolls.bounces, self.rolls.boons, self.rolls.crits + str(int(yes)))
        return yes

    def step(self, act):
        self.decisions.append(dict(n=len(self.decisions) + 1, after=self.event,
                                   window=self.ult_window, request=repr(tuple(act)),
                                   eva=self.energy[0], yao=self.energy[1],
                                   wish=self.aha_wish, pearl=self.energy[3],
                                   buffered=" ".join(a[0] for a in self.inserts.actions),
                                   closing=" ".join(a[0] for a in self.inserts.after)))
        super().step(act)


def replay(*, seed=None, rolls=None, opening=None, attack=None, inputs=INPUTS):
    run = Replay(team(attack), seed=seed, rolls=rolls, opening=opening)
    done = sim.replay_steps(run, inputs, .1)
    run._observe("")
    if run.witness is not None:
        if done != len(inputs) or not run.cleared or run.wiped or run.av:
            raise Divergence(f"Stopped after {done}/{len(inputs)} decisions. {run.timeline[-2:]}")
        if run.consumed != run.witness.keys():
            raise Divergence(f"Unused RNG events {run.witness.keys() - run.consumed}")
    return run


def observations():
    """Produce ordered checks from the transcript. No simulator input here."""
    with (ROOT / "docs/BV1ThsT6aE5P.tsv").open(encoding="utf-8") as f:
        ledger = list(csv.DictReader(f, delimiter="\t"))
    counts = Counter()
    for item in ledger:
        tag, actor, action = item["tag"], item["actor"], item["action"]
        unit = {"Yao Guang": "Yao", "Aeon ★ Aha": "Aha",
                "Pearl": "Pearl", "Evanescia": "Eva"}.get(actor)
        key = None
        if tag == "TURN":
            key = ("basic" if action.startswith("Basic") else "skill") + "_" + unit
        elif tag == "TECH" and item["av"]:
            key = "entry" if unit == "Eva" else "yao_tech"
        elif tag == "ULT":
            key = "ult_" + unit
        elif tag == "AHA" and unit:
            key = "instant_" + unit
        elif tag == "PROC":
            if actor == "Aha Instant":
                key = "payout"
            elif unit == "Eva":
                key = "e1"
            elif unit == "Aha":
                key = "aha_crit"
            elif unit == "Pearl":
                who = "Eva" if item["target"] == "Evanescia" else "Yao"
                key = ("extra_end_" if "ends" in action else "extra_") + who
        elif tag == "POMMY":
            key = "pommy"
        elif tag == "FuA":
            key = "fox" if unit == "Eva" else "emanator"
        elif tag == "BOSS":
            key = {"Soulmend Shears": "shears", "Steam Wash ends": "steam_exit",
                   "Potent Foam Soap": "soap", "Zero-Blind-Spot Cleanse": "cleanse"}.get(action)
            if action == "High-Temperature Sterilization" and item["phase"] == "1":
                key = "steam"
        elif tag == "ADD" and action == "Force field collapses":
            key = "field_" + actor
        elif tag == "PHASE" and item["phase"] == "2":
            key = "transition"
        if key:
            counts[key] += 1
            yield f"{key}_{counts[key]}", item
        elif item["damage"]:
            raise ValueError(f"Unaccounted damage record {item}")


def compare(run):
    """Check event order before comparing numbers. Never sum a displayed
    Instant end total with the three damage counters that make it up.
    """
    import re
    records = [r for r in run.actions if not r["event"].startswith("start_")]
    checks = []
    instant_total = 0.
    for row, (key, obs) in zip(records, observations(), strict=True):
        if key != row["event"] or int(obs["phase"]) != row["phase"]:
            raise Divergence(f'Expected {key} in phase {obs["phase"]}, got {row["event"]}')
        row["time"] = obs["time"]
        channel = "attack"
        value = row["damage"]
        recorded = obs["damage"]
        if key.startswith("instant_"):
            instant_total += value
            if "Pearl" not in key:
                recorded = re.search(r"\d[\d,]+", obs["detail"])[0].replace(",", "")
                channel = "instant_part"
        if key.startswith("payout_"):
            value, instant_total = instant_total, 0.
            channel = "instant_sum"
        if key.startswith("field_"):
            channel, value = "field_loss", row["field_loss"]
        if recorded:
            checks.append(dict(time=row["time"], event=key, channel=channel,
                               predicted=value, display=int(value), observed=int(recorded),
                               difference=int(value) - int(recorded)))
        elif value:
            raise Divergence(f"Unexpected damage for {key}")
    for row in run.actions:
        row.setdefault("time", "")
    return checks


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows for {path}")
    def render(value):
        return f"{value:.8f}" if isinstance(value, float) else value
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: render(v) for k, v in row.items()})


def sample(seeds):
    """No conditioning and no automatic substitutions for a failed input."""
    if seeds < 1:
        raise ValueError("Seed count must be positive")
    units = team()
    counts, wins, stopped = Counter(), Counter(), Counter()
    first = None
    for seed in range(seeds):
        run = sim.UniversalSim(units, as_buff="banana", seed=seed, max_av=.1)
        done = sim.replay_steps(run, INPUTS, .1)
        target = run.hit_seq[0]
        counts[target] += 1
        if run.cleared and not run.wiped and not run.av:
            wins[target] += 1
            if first is None:
                first = seed
        else:
            stopped[done] += 1
    return counts, wins, stopped, first


def grid_results():
    """Change ATK only. Abort if any combination cannot complete the route."""
    for pair in itertools.product(attack_candidates("1505"), attack_candidates("1502")):
        observed = replay(attack=pair)
        deltas = [x["difference"] for x in compare(observed)]
        yield pair, deltas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--seed", type=int, help="replay inputs with all RNG sampled")
    group.add_argument("--seeds", type=int, help="sample seeds 0 through N-1")
    group.add_argument("--grid", action="store_true", help="sweep the legal five-star ATK grid")
    parser.add_argument("--out", type=Path, help="directory for replay CSVs")
    parser.add_argument("--timeline", action="store_true")
    args = parser.parse_args()
    if args.seeds is not None:
        counts, wins, stopped, first = sample(args.seeds)
        print(f"Sampled {args.seeds} seeds, {sum(wins.values())} 0 AV clears, first seed {first}")
        for slot, name in enumerate(NAMES):
            print(f"Shears on {name}   {wins[slot]} / {counts[slot]}")
        print("Stopped after decision", sorted(stopped.items()))
        return
    if args.grid:
        results = list(grid_results())
        hist = Counter(d.count(0) for _, d in results)
        print(f"{len(results)} ATK pairs cleared. Histogram of matching counters {sorted(hist.items())}")
        return
    run = replay(seed=args.seed)
    if args.timeline:
        print(*run.timeline, sep="\n")
    print(f"{len(run.decisions)} decisions, clear={run.cleared}, elapsed AV {run.av}, "
          f"PL {run.points}, SP {run.sp}, Fox {run.eva_fox_acc / 2.4:.3f}%")
    checks = []
    if args.seed is None:
        checks = compare(run)
        misses = [r for r in checks if r["difference"]]
        print(f"Conditioned rolls, ATK {representative()}. Matched {len(checks)-len(misses)}/{len(checks)} displays.")
        for row in misses:
            print(row["time"], row["event"], f'{row["predicted"]:.5f}', "vs", row["observed"])
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
        prefix = f"seed_{args.seed}_" if args.seed is not None else ""
        for name, rows in (("actions", run.actions), ("packets", run.packets),
                           ("decisions", run.decisions), ("checks", checks)):
            if rows:
                write_csv(args.out / f"{prefix}{name}.csv", rows)


if __name__ == "__main__":
    main()
