"""Finite, conditional opening search for the 4.7 AA King. Read HOS.md before using."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from itertools import product

ROPE = 0.194394015
S, Y, P, A = range(4)
NAMES = ("SW", "YG", "Pearl", "Aha")
A_MOVES = ("skill SW", "skill YG", "skill Pearl", "basic")
Y_MOVES = ("basic", "skill")
P_MOVES = ("EBA", "skill")
EPS = 1e-8
M = 10000 / 220.44
B = 10000 / 184.8
SPAWN = 10000 / (115 * 1.32)


@dataclass(frozen=True)
class Build:
    # Effective combat SPD. Change these together with equipment.
    speed: tuple = (185.7, 211.74, 172.84, 172.62)
    pearl_e: int = 0
    aha_e: int = 0
    yao_e: int = 0  # E1 changes the bonus Instant. E2 changes all SPD, out of scope.
    yao_sig: bool = True
    pearl_sig: bool = True
    yao_err: float = ROPE + 0.05  # excludes sig
    pearl_err: float = ROPE
    yao_start: float = 90
    pearl_start: float = 90
    add_energy: float = 5
    boss_energy: float = 10
    initial_mmr: int = 0
    instant_base: float = 106
    opening_pull: float = 0.70
    spawn: float = SPAWN
    deadline: float = 72
    need_box: bool = True
    min_mmr: int = 120
    # Conservative Wishpower. Disable optional threshold and/or healing credit.
    count_threshold: bool = True
    count_heal: bool = True

    @property
    def instant(self):
        return self.instant_base + sum(
            s / (5 * 2**i) for i, s in enumerate(sorted(self.speed, reverse=True))
        )

    @property
    def rates(self):
        return (1 + self.yao_err + 0.12 * self.yao_sig, 1 + self.pearl_err)

    def check(self):
        if self.pearl_e not in (0, 1, 2) or self.aha_e not in (0, 1) or self.yao_e not in (0, 1):
            raise ValueError("Supported Pearl E0-2, Aha and Yao E0-1.")
        s, y, p, a = self.speed
        t = 10000 / self.instant
        # Restrict to a one-turn opening before B, and one scheduled Instant.
        if not (
            min(s, y, p, a) > 0
            and 0 < (1 - self.opening_pull) * 10000 / a < M < 10000 / y
            and 11000 / y
            < B
            < min(10500 / s, 10500 / p, (2 - self.opening_pull - 0.3) * 10000 / a, t)
            and 0.3 < self.opening_pull <= 1
            and self.min_mmr <= 300
            and min(10000 / p, 10000 / a) > self.deadline - B
            and t < self.spawn <= self.deadline < min(2 * B, 2 * t, 2 * M, 17500 / y)
        ):
            raise ValueError("Outside the one-add, one-boss-turn opening domain in HOS.md")


@dataclass(frozen=True)
class Rolls:
    add: tuple
    target: int
    single: int
    aoe: tuple


FILM = Rolls((10, 10, 5, 5), S, 10, (5, 10, 5, 10))


def scenarios(target=None):
    values = tuple(product((5, 10), repeat=4))
    for args in product(values, range(4) if target is None else (target,), (5, 10), values):
        yield Rolls(*args)


@dataclass(frozen=True)
class Plan:
    first: str
    yao: str
    pearl_target: int | None
    bonus: str = ""

    def __str__(self):
        tail = (
            "hold Pearl"
            if self.pearl_target is None
            else f"Pearl U -> {NAMES[self.pearl_target]} {self.bonus}"
        )
        return f"Aha {self.first}, YG {self.yao} + U, {tail}"


def plans():
    for first, yao in product(A_MOVES, Y_MOVES):
        for target, moves in ((A, A_MOVES), (Y, Y_MOVES), (None, ("",))):
            for move in moves:
                yield Plan(first, yao, target, move)


@dataclass
class State:
    due: tuple
    ye: float
    pe: float
    sp: int = 3
    wish: int = 0
    healing: bool = False
    mmr: int = 0
    points: int = 0
    owner: str = ""
    firewall_target: int | None = None
    pearl_used: bool = False
    instant_used: bool = False
    log: tuple = ()

    def note(self, t, action):
        self.mmr = min(300, self.mmr)
        self.log += (
            f"{t:7.3f}  {action:<27} Y {self.ye:6.2f}  P {self.pe:6.2f}  "
            f"W>={self.wish}  MMR>={self.mmr:3}  SP {self.sp}",
        )

    def energy(self, b, yg, pearl):
        ry, rp = b.rates
        self.ye = min(180, self.ye + yg * ry)
        self.pe = min(180, self.pe + pearl * rp)

    def heal(self, b):
        if b.count_heal and not self.healing:
            self.wish += 1
            self.healing = True

    def punch(self, b, n):
        if b.count_threshold and self.points < 40 <= self.points + n:
            self.wish += 1
        self.points += n
        self.mmr += n

    def instant(self, b, t, fixed=0):
        count = fixed or self.points
        if not fixed:
            self.points = 0
            self.instant_used = True
        self.energy(b, 5, 5)
        if b.pearl_sig:
            self.pe = min(180, self.pe + 10)
            self.heal(b)
        self.sp = min(5, self.sp + 1)
        self.wish += 1
        self.mmr += 15 + 20 * (count >= 20) + 20 * (count >= 40)
        self.note(t, f"{'Bonus' if fixed else 'Natural'} Instant {count}")

    def attack(self, b, t, name, delays, energy):
        self.due = tuple(u + d * 100 / v for u, d, v in zip(self.due, delays, b.speed))
        self.energy(b, energy if delays[Y] else 0, energy if delays[P] else 0)
        self.note(t, name)

    def move(self, b, t, who, move, extra=False, started=False):
        spend = move.startswith("skill")
        if spend and not self.sp:
            return False
        if not started and self.owner == NAMES[who]:
            self.wish += 1
        if not extra:
            self.due = tuple(
                t + 10000 / b.speed[i] if i == who else u for i, u in enumerate(self.due)
            )
        self.sp = min(5, self.sp + (-1 if spend else 1))
        if who == A:
            self.wish += 1
            if spend:
                self.owner = move.split()[1]
                self.sp += 1  # Aha's follow-up refund
        elif who == Y:
            self.energy(b, 30, 0)
            self.punch(b, 3)
        elif who == P:
            self.energy(b, 0, 30)
            self.heal(b)
        self.note(t, f"{NAMES[who]} {'bonus ' if extra else ''}{move}")
        return True

    def yao_ult(self, b, t):
        if self.ye < 180 - EPS:
            return False
        self.ye = 0
        self.energy(b, 5, 0)
        # Pearl's technique on YG. Her next target has not yet been selected.
        self.pe = min(180, self.pe + 90)
        self.punch(b, 35)
        self.note(t, "YG U, Firewall +90")
        return True

    def pearl_ult(self, b, t, target):
        if self.pe < 180 - EPS or self.pearl_used:
            return False
        self.pe = 0
        self.pearl_used = True
        self.firewall_target = target
        self.energy(b, 0, 5)
        self.due = tuple(
            max(t, u - 3000 / b.speed[i]) if (i == target or (b.pearl_e >= 2 and i != P)) else u
            for i, u in enumerate(self.due)
        )
        self.punch(b, 30)
        self.note(t, f"Pearl U -> {NAMES[target]}")
        return True


@dataclass
class Result:
    time: float
    state: State
    window: str


def opening(b, r, plan):
    """Integrate clocks through both boss attacks. Plan is fixed before RNG."""
    s, y, p, a = b.speed
    ta = (1 - b.opening_pull) * 10000 / a
    z = State(
        (10000 / s, 10000 / y, 10000 / p, ta),
        b.yao_start + 15 * b.yao_sig,
        b.pearl_start,
        wish=5 * b.aha_e,
        mmr=b.initial_mmr,
    )
    z.energy(b, 30, 0)
    z.punch(b, 3)
    z.instant(b, 0, 20)
    z.move(b, ta, A, plan.first)
    z.attack(b, M, "Ensemble", r.add, b.add_energy)
    ty = z.due[Y]
    if not z.move(b, ty, Y, plan.yao) or not z.yao_ult(b, ty):
        return
    if plan.pearl_target is not None:
        if not z.pearl_ult(b, ty, plan.pearl_target):
            return
        # E2 can pull SW immediately. Do not let later enemy delays undo that.
        if z.due[S] <= B + EPS:
            return
    z.instant(b, ty, 40 if b.yao_e else 20)
    if plan.pearl_target is not None:
        if not z.move(b, ty, plan.pearl_target, plan.bonus, extra=True):
            return
    z.attack(
        b,
        B,
        "Gaze -> " + NAMES[r.target],
        tuple(r.single if i == r.target else 0 for i in range(4)),
        b.boss_energy,
    )
    z.attack(b, B, "Farce", r.aoe, b.boss_energy)
    return z


def finishes(b, z):
    """Search the remaining player actions. Delays are fully observed by now."""
    if min(z.due[S], b.deadline) < b.spawn - EPS:
        return
    ti = float("inf") if z.instant_used else 10000 / b.instant
    who = min(range(4), key=z.due.__getitem__)
    t = z.due[who]
    if ti < t - EPS:
        z.instant(b, ti)
        yield from finishes(b, z)
        return
    if t > b.deadline + EPS:
        return
    if abs(t - ti) < EPS or sum(abs(u - t) < EPS for u in z.due) > 1:
        return  # uncalibrated priority tie
    if z.owner == NAMES[who]:
        z.wish += 1
    moves = (("EBA",), Y_MOVES, P_MOVES, A_MOVES)[who]
    if t >= b.spawn + EPS and z.mmr >= 60 and z.wish >= 8:
        for move in moves:
            if b.need_box and not move.startswith("skill"):
                continue
            x = replace(z)
            x.punch(b, 30)
            x.mmr += 20
            x.note(t, "SW U, advance 100%")
            x.wish -= 8
            x.healing = False
            x.punch(b, 30)
            if z.firewall_target == A:
                x.pe = min(180, x.pe + 90)
            x.note(t, "Aha U, advance Instant 20%")
            if who != S and not x.move(b, t, who, move, started=True):
                continue
            if x.owner != "SW" or x.mmr < b.min_mmr:
                continue
            x.note(t, "SW first EBA")
            yield Result(t, x, NAMES[who] + " " + move)
    if who == S:
        return
    # Save both Ults for a later turn. Equivalent choices for each resulting
    # Emanator are merged by keeping the SP-positive move when possible.
    for move in moves:
        if who in (Y, P) and move == "skill":
            continue
        x = replace(z)
        if x.move(b, t, who, move, started=True):
            yield from finishes(b, x)


def solve(b, r, plan):
    # If SW will already have acted before the summon, advancing it cannot help.
    d = r.add[S] + r.aoe[S] + r.single * (r.target == S)
    if b.pearl_e >= 2 and plan.pearl_target is not None:
        d -= 30
    if (10000 + 100 * d) / b.speed[S] <= b.spawn + EPS:
        return
    z = opening(b, r, plan)
    if z is not None:
        return min(finishes(b, z), key=lambda h: h.time, default=None)


@dataclass
class Score:
    plan: Plan
    hits: int
    total: int
    mean: float
    example: tuple | None


def grouped(rs):
    # In this speed domain YG always acts once before the boss and never
    # again after the boss. Her delay rolls cannot change the score. Pearl
    # and Aha cannot act between the two group hits. Preserve SW's initial
    # delay separately for the E2 pull before Mocked Gaze.
    groups = {}
    for r in rs:
        key = (
            r.target,
            r.add[S],
            r.aoe[S] + r.single * (r.target == S),
            r.add[P] + r.aoe[P],
            r.add[A] + r.aoe[A],
        )
        old, n = groups.get(key, (r, 0))
        groups[key] = (r if r == FILM else old, n + 1)
    return list(groups.values())


def search(b, target=None, candidates=None, merge=True):
    b.check()
    rs = list(scenarios(target))
    weighted = grouped(rs) if merge else [(r, 1) for r in rs]
    scores = []
    for plan in plans() if candidates is None else candidates:
        times = []
        example = None
        for r, n in weighted:
            result = solve(b, r, plan)
            if result:
                times.extend([result.time] * n)
                if example is None or r == FILM:
                    example = r, result
        scores.append(
            Score(
                plan,
                len(times),
                len(rs),
                sum(times) / len(times) if times else float("inf"),
                example,
            )
        )
    return sorted(scores, key=lambda row: (-row.hits, row.mean))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--speed", type=float, nargs=4, default=Build.speed, metavar=("SW", "YG", "P", "A")
    )
    ap.add_argument("--target", choices=NAMES)
    ap.add_argument("--no-box", action="store_true")
    ap.add_argument("--no-pearl-sig", action="store_true")
    ap.add_argument("--no-yao-sig", action="store_true")
    ap.add_argument("--no-threshold", action="store_true")
    ap.add_argument("--no-heal", action="store_true")
    ap.add_argument("--deadline", type=float, default=72)
    ap.add_argument("--pearl-e", type=int, choices=(0, 1, 2))
    ap.add_argument("--aha-e", type=int, choices=(0, 1), default=0)
    ap.add_argument("--yao-e", type=int, choices=(0, 1), default=0)
    args = ap.parse_args()
    print("Opening only. Branch counts are conditional on the specified hit coverage.")
    for e in (0, 2) if args.pearl_e is None else (args.pearl_e,):
        b = Build(
            tuple(args.speed),
            e,
            args.aha_e,
            args.yao_e,
            not args.no_yao_sig,
            not args.no_pearl_sig,
            deadline=args.deadline,
            need_box=not args.no_box,
            count_threshold=not args.no_threshold,
            count_heal=not args.no_heal,
        )
        rows = search(b, NAMES.index(args.target) if args.target else None)
        print(f"\nPearl E{e}, {len(rows)} policies. Mean AV on successes only.")
        for target in (A, Y, None):
            row = next(x for x in rows if x.plan.pearl_target == target)
            print(f"{row.hits:4}/{row.total}  {row.mean:7.3f}  {row.plan}")
        if rows[0].example:
            r, x = rows[0].example
            print("Example", r, "\n" + "\n".join(x.state.log))


if __name__ == "__main__":
    main()
