"""Independent checks on the gear pictured at the end of the Hoolay video.

Under a *one piece*, same main, same set hypothesis, enumerate only the
substats that affect HP, AV and DEF. The other lines are free. No damage
dealt, attack stat or critical rolls are inferred from these checkpoints.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
from math import ceil, floor

from card_relics import lines
from moc_builds import H, R, T, W, pieces, team
from moc_data import ENEMIES, LEVEL, REBEL, WOLF_2, HOOLAY
from relic_builds import SPD, HP, DEF, FHP, FDEF

# (video time, measured HUD, countdown relative to current turn)
CLOCKS = (
    ("0:25", 56, "T before DDD"),
    ("0:27", 14, "T on R1 before Mem"),
    ("0:30", 2, "W on T1"),
    ("0:30", 84, "Instant on T1"),
    ("0:35", 47, "T on W1"),
    ("1:15", 6, "T on W2"),
    ("1:50", 11, "T on H2"),
    ("1:55", 5, "T on W3"),
    ("2:05", 41, "T on R3"),
    ("2:54", 9, "T on boss W1"),
    ("3:39", 7, "T on boss W2"),
    ("4:29", 19, "T on boss W3"),
    ("5:19", 23, "R on boss T3"),
)
HITS = (
    # Timestamp of the HP reading, monster ID, skill, multiplier index, HP
    ("1:04", REBEL, "Skill01", 0, 2037),
    ("2:59", WOLF_2, "Skill01", 0, 1443),
    ("3:59", HOOLAY, "Skill02", 1, 965),
    ("5:19", HOOLAY, "Skill03", 0, 329),
)
ENTRY_HP = 2929


def countdowns(units):
    """Closed form using the actions in docs/moc. Never read the observed AV."""
    h, w, r, t = units
    hs, ws, rs, ts = [u.panel_spd + .08 * u.base_spd for u in units]  # Amphoreus
    haste = .20 * t.base_spd
    r1 = 4600 / r.panel_spd  # 30% opening and DDD
    w1 = r1 + (7600 - w.panel_spd * r1) / ws
    t1 = r1 + (7600 - t.panel_spd * r1) / ts
    t2 = t1 + 10000 / (ts + haste)
    t3 = t2 + 10000 / ts
    r3 = r1 + 20000 / rs
    w2 = w1 + 7500 / ws  # Eagle
    w3 = w2 + 10000 / ws
    h2 = w1 + 10000 / hs  # advanced by Mem
    b1 = 7600 / (ts + haste)  # new wave, DDD, T's previous Skill is still active
    b2 = b1 + 10000 / ts
    b3 = b2 + 10000 / ts
    return (10000 / t.panel_spd, 7600 / t.panel_spd - r1, w1 - t1, 125 - t1,
            t2 - w1, t2 - w2, t3 - h2, t3 - w3, t3 + 10000 / (ts + haste) - r3,
            b1 - 5100 / ws, b2 - 15100 / ws, b3 - 22600 / ws, 27600 / rs - b3)


def incoming(hp, defense):
    """Assumes no shields or damage reduction. Only the HUD truncates."""
    factor = (200 + 10 * LEVEL) / (200 + 10 * LEVEL + defense)
    for _, mid, key, index, _ in HITS:
        enemy = ENEMIES[mid]
        hp -= enemy.atk * enemy.skills[key].params[index] * factor
        yield max(0., hp)


@dataclass(frozen=True)
class Change:
    slot: int
    lines: tuple
    spd: float
    hp: float
    defense: float


def _possibilities(stat, main):
    return (None,) if stat == main else (None, *lines(stat))


def _value(line):
    return line.value if line else 0.


def _completable(known):
    # Three- or four-line starter. Up to four distinct missing lines can be
    # drawn from stats other than the five inferred ones and the main stat.
    free = 4 - len(known)
    used = sum(len(l.tiers) for l in known)
    return free >= 0 and any(
        used + free <= count <= used + (count - 3) * free and
        all(len(l.tiers) <= count - 3 for l in known)
        for count in (8, 9)
    )


def candidates(clock_count=9, hit_count=1):
    """Constrain only the first wave by default. The rest is a holdout."""
    units = team()
    t = units[T]
    for piece in pieces(T).pieces:
        old = {line.stat: line.value for line in piece.lines}
        base_hp = t.hp - t.base_hp * old.get(HP, 0.) - old.get(FHP, 0.)
        if floor(base_hp) > ENTRY_HP:
            continue
        base_def = t.defense - t.base_def * old.get(DEF, 0.) - old.get(FDEF, 0.)
        for speed in _possibilities(SPD, piece.main):
            spd = t.panel_spd - old.get(SPD, 0.) + _value(speed)
            units[T] = replace(t, panel_spd=spd)
            if any(ceil(dt) != row[1] for dt, row in
                   zip(countdowns(units), CLOCKS[:clock_count])):
                continue
            for pct, flat in product(_possibilities(HP, piece.main), _possibilities(FHP, piece.main)):
                hp = base_hp + _value(pct) * t.base_hp + _value(flat)
                if floor(hp) != ENTRY_HP:
                    continue
                for d, f in product(_possibilities(DEF, piece.main), _possibilities(FDEF, piece.main)):
                    known = tuple(x for x in (speed, pct, flat, d, f) if x)
                    if not _completable(known):
                        continue
                    defense = base_def + _value(d) * t.base_def + _value(f)
                    if all(floor(v) == row[-1] for v, row in
                           zip(incoming(hp, defense), HITS[:hit_count])):
                        yield Change(piece.slot, known, spd, hp, defense)
