"""Four E0 Elation characters, max traces, S5/S1/S1/S1, Supreme Joy.

The host manages time, scheduled actions, enemy health and damage resolution.
Each function mutates one node. All new fields are scalars or immutable tuples.
See ACTIONS.md for the contract, references and simplifying assumptions.
"""

from hits import elation

S, Y, P, A = range(4)
ALL = (S, Y, P, A)
ZERO = (0, 0, 0, 0)
# E2 sensitivity switches (env HSR_E2_STEP, HSR_E2_MULTI=0).
import os as _os
E2_STEP = int(_os.environ.get("HSR_E2_STEP", 120))
E2_MULTI = _os.environ.get("HSR_E2_MULTI", "1") != "0"
ROPE = 0.194394015


def put(xs, i, v):
    return xs[:i] + (v,) + xs[i + 1 :]


def init(s):
    """Initialize one fight. The host separately dispatches opening techniques."""
    s.sp = 3
    s.err = getattr(s, "err", (1, 1.17 + ROPE, 1 + ROPE, 1))
    s.energy = (0, 105 if getattr(s, "yg_sig", True) else 90, 90, 0)
    s.first_ults = 0
    s.mmr = s.god = s.wish = s.ascend = s.points = s.punchline_total = 0
    s.luck = s.woe = s.pearldebuff = 0
    s.certified = s.respen = s.dreamcd = s.dreamlit = s.pearl_lit = s.pearl_cd = ZERO
    s.owner = -1
    s.echo = s.diviner = s.threshold = s.heal_used = False
    s.echo_cd = 0
    s.firewall = s.archetype = Y
    s.learn = 2
    s.temp = -1
    s.proc = ZERO
    s.cb = (0, 0, 20, 0)
    s.cb_expiry = ((), (), (), ())
    s.pearl_turn_cb = 0
    s.zone = 3
    s.fortune = 3 if getattr(s, "yg_sig", True) else 0
    s.e2_bank = s.e2_given = 0
    s.city_ready = True
    s.city_basics = 0
    s.mushy = 0
    s.box_rate = 1.0
    s.item_weights = (1.0, 1.0, 1.0)
    s.resume_eba = s.carry_buff = False
    s.eba_step = 0
    s.deferred_box = False
    hit(s, Y, 30)
    punch(s, 3)


def hit(s, i, base=0, fixed=0):
    """Incoming hit, kill, action or other energy. No ERR on fixed energy."""
    if i in (Y, P) and s.hp[i] > 0:
        cone = i == Y and getattr(s, "yg_sig", True)
        rate = s.err[i] - (0.12 if cone and not s.fortune else 0)
        value = min(180, max(0, s.energy[i] + base * rate + fixed))
        s.energy = put(s.energy, i, value)


def _eidolon(s, i):
    return getattr(s, "eidolons", ZERO)[i]


def mmr(s, amount):
    if s.hp[S] > 0:
        before = s.mmr
        s.mmr = min(420 if s.ascend else 300, s.mmr + amount)
        if s.god and _eidolon(s, S) >= 2 and s.mmr > before:
            s.e2_bank += s.mmr - before
            _e2_grant(s)


def _e2_grant(s):
    # E2: every 120 Hidden MMR gained in this Godmode, counting the MMR held on
    # entry, gives 1 extra turn and 1 more Enhanced Basic ATK. The release script
    # seeds the bank on entry and adds positive gains. Several crossings in one
    # gain each grant a turn (text reading; not confirmed by the script).
    while s.e2_bank >= E2_STEP * (s.e2_given + 1):
        s.e2_given += 1
        s.god += 1
        s.extra(S, "e2")
        if not E2_MULTI:
            break


def wish(s):
    if s.hp[A] > 0:
        s.wish = min(10, s.wish + 1)


def punch(s, n):
    if n <= 0:
        return
    s.punchline_total += n
    s.points += n
    mmr(s, n)
    if s.points >= 40 and not s.threshold and s.hp[A] > 0:
        s.threshold = True
        s.certified = (3,) * 4
        wish(s)


def banger(s, i, n, temporary=False):
    """Pearl has a persistent pool. Others track individual stack lifetimes."""
    if n <= 0 or not s.hp[i]:
        return
    if i == P:
        s.cb = put(s.cb, P, min(75 if s.ascend else 50, s.cb[P] + n))
        return
    s.cb = put(s.cb, i, s.cb[i] + n)
    if not temporary:
        stack = (n, 3 if i == Y else 2)
        s.cb_expiry = put(s.cb_expiry, i, s.cb_expiry[i] + (stack,))
    if i == S and s.ascend:
        mmr(s, int(n * 0.2))


def protect(s, i, damage):
    """Return remaining incoming damage. The caller applies it to HP."""
    if not s.hp[P]:
        return damage
    if s.hp[i] <= 0.5 * s.max_hp[i]:
        damage *= 0.7
    absorbed = min(0.6 * damage, s.cb[P] * 200)
    s.cb = put(s.cb, P, max(0, s.cb[P] - absorbed / 200))
    return damage - absorbed


def _heal(s, ratio, flat=0, lowest=False):
    living = [i for i in ALL if s.hp[i] > 0]
    if not living:
        return
    defense = s.defense[P]
    amount = (ratio * defense + flat) * (1 + 0.2 * elation(s, P) + getattr(s, "healing_bonus", 0))
    hp = list(s.hp)
    for i in living:
        hp[i] = min(s.max_hp[i], hp[i] + amount)
        if lowest:
            s.cleanse(i)
    if lowest:
        i = min(living, key=lambda j: hp[j] / s.max_hp[j])
        hp[i] = min(s.max_hp[i], hp[i] + amount)
    s.hp = tuple(hp)
    if not s.heal_used and s.hp[A]:
        wish(s)
        s.heal_used = True


def start(s, i, extra=False, kind="pearl"):
    if not extra:
        if i == Y:
            s.zone = max(0, s.zone - 1)
        if i == A:
            s.echo_cd = max(0, s.echo_cd - 1)
            s.ascend = max(0, s.ascend - 1)
            if not s.ascend:
                s.cb = put(s.cb, P, min(50, s.cb[P]))
                s.mmr = min(300, s.mmr)
        if i == P:
            s.pearl_turn_cb = 0
    if s.owner == i:
        wish(s)
    if s.pearl_turn_cb < 50:
        banger(s, P, 5)
        s.pearl_turn_cb += 5
    if extra and kind == "pearl":
        # Pearl-given extra turns. SW carry uses resume(); E2 turns grant nothing here.
        s.temp = i
        banger(s, i, 30, temporary=True)
        punch(s, 60)


def end(s, i, extra=False):
    if extra:
        if s.temp == i:
            s.cb = put(s.cb, i, max(0, s.cb[i] - 30))
            s.points = max(0, s.points - (54 if s.ascend else 60))
            if s.ascend:
                s.cb = put(s.cb, i, s.cb[i] + 3)
                stack = (3, 3 if i == Y else 2)
                s.cb_expiry = put(s.cb_expiry, i, s.cb_expiry[i] + (stack,))
            s.temp = -1
        return
    if i == S and s.carry_buff:
        s.carry_buff = False
        return
    if i != P:
        layers = tuple((n, t - 1) for n, t in s.cb_expiry[i] if t > 1)
        s.cb_expiry = put(s.cb_expiry, i, layers)
        s.cb = put(s.cb, i, sum(n for n, _ in layers))
    for attr in ("dreamlit", "dreamcd", "pearl_lit", "pearl_cd", "certified", "respen"):
        timers = getattr(s, attr)
        if timers[i]:
            setattr(s, attr, put(timers, i, timers[i] - 1))
    if i == Y:
        s.fortune = max(0, s.fortune - 1)


def enemy_turn(s):
    s.mushy = max(0, getattr(s, "mushy", 0) - 1)
    s.woe = max(0, s.woe - 1)
    s.pearldebuff = max(0, s.pearldebuff - 1)


def choices(s):
    """Yield (unit, move, target). The host handles incapacitation and waiting."""
    if s.resume_eba:
        return
    if not s.bonus:
        if s.hp[S] and not s.god and s.mmr >= 60:
            yield (S, "ult", -1)
        if s.hp[Y] and s.energy[Y] >= 180:
            yield (Y, "ult", -1)
        if s.hp[P] and s.energy[P] >= 180:
            for j in (S, Y, A):
                if s.hp[j]:
                    yield (P, "ult", j)
        if s.hp[A] and s.wish >= 8:
            yield (A, "ult", -1)
    i = s.active
    if i not in ALL or not s.hp[i]:
        return
    if i == S and s.god:
        yield (S, "eba", -1)
        return
    if i == P and s.learn:
        yield (P, "eba", -1)
    else:
        for j in s.targets():
            yield (i, "basic", j)
    if s.sp > 0:
        if i == A:
            for j in (S, Y, P):
                if s.hp[j]:
                    yield (A, "skill", j)
        else:
            yield (i, "skill", -1)


def _damage(s, i, kind, target=-1, *, credit=False, **kwargs):
    if not s.targets():
        return 0
    return s.attack(i, kind, target=target, credit=credit, **kwargs) or 0


def _bonus(s, i, target=-1, spent=False):
    """One attack can trigger an allied proc and one or two Great Boons."""
    total = 0
    if s.proc[i]:
        s.proc = put(s.proc, i, 0)
        total += _damage(s, i, "pearl_proc", target, actor=i, points=s.cb[i])
    if s.cb[Y] and s.hp[Y]:
        for _ in range(1 + int(spent)):
            total += _damage(s, i, "yg_boon", -2 if target < 0 else target, actor=i, points=s.cb[Y])
    return total


def _dream(s, i, target):
    if i == P:
        if getattr(s, "pearl_eagle", False) or not getattr(s, "pearl_dreamlit", True):
            return
        s.pearl_lit = put(s.pearl_lit, target, 3)
        if s.cb[P] >= 10:
            s.pearl_cd = (3,) * 4
        return
    s.dreamlit = put(s.dreamlit, target, 3)
    if s.cb[i] >= 10:
        s.dreamcd = (3,) * 4


def box_weights(s):
    """Public 4.7 RollItemIndex multipliers, before renormalization."""
    sword, bomb, bean = s.item_weights
    bomb *= 10 if s.sp <= 1 else 0.001 if s.sp >= 5 else 0.1 if s.sp >= 4 else 1
    cap = 420 if s.ascend else 300
    bean *= 10 if s.mmr < 60 else 0.001 if s.mmr >= cap else 0.1 if s.mmr >= 120 else 1
    return sword, bomb, bean


def _box(s, embedded=False, credit=False):
    """Roll one item. Built-in EBA boxes are part of the original attack."""
    weights = box_weights(s)
    r = s.random() * sum(weights)
    item = 0 if r < weights[0] else 1 if r < weights[0] + weights[1] else 2
    s.item_weights = put((1.0, 1.0, 1.0), item, 0.01 * weights[item])
    dmg = _damage(s, S, "sw_box", points=s.cb[S], credit=credit or not embedded, enhanced=embedded)
    if item == 0:
        _damage(s, S, "sw_sword", -3, total=dmg)
    elif item == 1:
        s.sp = min(5, s.sp + 2)
    else:
        punch(s, 3)
    if not embedded:
        _bonus(s, S)
    s.log(("Sword", "SP bomb", "Punchline bean")[item])


def technique(s):
    """Optional SW overworld technique. Pearl and YG techniques are in init()."""
    _damage(s, S, "sw_tech", points=99, credit=True)
    punch(s, 3)


def _sp_box(s):
    if s.hp[S] and s.god and s.cb[S] and (s.box_rate >= 1 or s.random() < s.box_rate):
        s.box_rate *= 0.2
        if s.targets():
            _box(s)
        else:
            s.deferred_box = True


def _eba(s):
    # 33 + box, 33 + box, 34 + box, then the separate final hit.
    # eba_step is the next packet index, including the three box positions.
    # Skill11Succession is an inserted chain attack. Credit the first packet
    # of each segment, including when the resumed segment starts at a box.
    first = s.eba_step
    while s.eba_step < 104:
        if not s.targets():
            s.resume_eba = True
            s.carry_buff = True
            return
        step = s.eba_step
        s.eba_step += 1
        if step in (33, 67, 102):
            _box(s, embedded=True, credit=step == first)
        elif step == 103:
            _damage(s, S, "sw_finisher", points=s.cb[S], enhanced=True, credit=step == first)
        else:
            _damage(s, S, "sw_bounce", -2, points=s.cb[S], enhanced=True, credit=step == first)
    _bonus(s, S)
    s.god -= 1
    _city_basic(s)
    if not s.god:
        # E1 keeps 20% of Hidden MMR when Godmode ends.
        s.mmr = int(0.2 * s.mmr) if _eidolon(s, S) >= 1 else 0
        s.e2_bank = s.e2_given = 0
    s.resume_eba = False
    s.eba_step = 0


def resume(s):
    """Continue one interrupted EBA after a new target appears, at no AV cost."""
    if not s.targets():
        return
    if s.deferred_box:
        s.deferred_box = False
        _box(s)
    if s.resume_eba:
        s.resume_eba = False
        _eba(s)


def instant(s, fixed=0):
    """Execute one Aha Instant. A positive fixed count leaves the regular pool intact."""
    n = fixed or s.points
    if not fixed:
        s.points = 0
    for i in ALL:
        if s.hp[i]:
            s.cleanse(i)
    total = 0
    if s.hp[P]:
        s.proc = (1, 1, 1, 1)
        if getattr(s, "pearl_sig", True):
            s.pearldebuff = 3
            hit(s, P, 5, 10)
            _heal(s, 0.10)
        else:
            hit(s, P, 5)
    if any(s.hp[i] and w for i, w in enumerate(getattr(s, "mushy_wear", ZERO))):
        s.mushy = 2  # Mushy S5: Elation DMG taken +10% for 2 enemy turns; no stacking
    if s.hp[Y]:
        s.diviner = True
        s.woe = 3
        total += _damage(s, Y, "yg_instant", points=n, credit=True)
        for _ in range(5):
            total += _damage(s, Y, "yg_bounce", -2, points=n)
        total += _bonus(s, Y)
        s.sp = min(5, s.sp + 1)
        hit(s, Y, 5)
    if s.hp[S]:
        s.luck = min(2, s.luck + 1)
        mmr(s, 20 * (n >= 20) + 20 * (n >= 40))
        if s.god:
            for k in range(6):
                total += _damage(s, S, "sw_instant", -2, points=n, enhanced=True, credit=k == 0)
            total += _bonus(s, S)
            s.box_rate = 1.0
        else:
            mmr(s, 15)
    if s.hp[A]:
        total += _damage(s, A, "aha_instant", points=n, credit=True)
        _damage(s, A, "aha_true", total=total)
        _bonus(s, A)
        wish(s)
    for i in ALL:
        banger(s, i, n)
    if not fixed:
        s.threshold = False
        if s.ascend:
            punch(s, int(n * 0.10))


def _ult(s, i, target):
    if i == Y and getattr(s, "yg_sig", True):
        s.fortune = 3  # Equip 23054 OnBeforeSkillUse, before the 5-energy refund
    if i in (Y, P):
        s.energy = put(s.energy, i, 0)
        hit(s, i, 5)
    if i == s.firewall:
        hit(s, P, fixed=90)
        s.firewall = -1
    if not s.first_ults & (1 << i):
        punch(s, 30)
        s.first_ults |= 1 << i
    if i == S:
        s.god = 3
        s.box_rate = 1.0
        if _eidolon(s, S) >= 2:
            _extend_sw_buffs(s)
            s.e2_bank, s.e2_given = s.mmr, 0
        mmr(s, 20)
        if _eidolon(s, S) >= 2:
            _e2_grant(s)
        if getattr(s, "sw_city", False) and s.city_ready:
            s.city_ready = False
            punch(s, 20)
        s.advance(S, 1.0)
    elif i == Y:
        s.respen = (3,) * 4
        punch(s, 5)
        if s.ascend:
            hit(s, Y, fixed=12)
            punch(s, 10)
        s.instant(20)
    elif i == P:
        _dream(s, P, target)
        banger(s, P, 20)
        s.firewall = s.archetype = target
        s.learn = 3
        s.advance(target, 0.30)
        if getattr(s, "pearl_eagle", False):
            s.advance(P, 0.25)
        s.extra(target)
    else:
        s.wish -= 8
        s.heal_used = False
        s.ascend = 3
        s.pull_instant(0.20)
        _damage(s, A, "aha_ult", credit=True, points=s.cb[A])
        for _ in range(5):
            _damage(s, A, "aha_bounce", -2, points=s.cb[A])
        _bonus(s, A)


def _city_basic(s):
    # Cosmic City: the 20-Punchline trigger resets after 3 Basic ATKs. Enhanced
    # Basic ATKs are counted as Basic ATKs (assumption).
    if getattr(s, "sw_city", False) and not s.city_ready:
        s.city_basics += 1
        if s.city_basics >= 3:
            s.city_ready, s.city_basics = True, 0


def _extend_sw_buffs(s):
    # E2: all buffs on SW with time left last 1 more turn (release script: Buff,
    # LifeTime > 0, +1). Cooldowns are not buffs and are left alone.
    for attr in ("dreamlit", "pearl_lit", "certified", "respen"):
        t = getattr(s, attr)
        if t[S]:
            setattr(s, attr, put(t, S, t[S] + 1))
    s.cb_expiry = put(s.cb_expiry, S, tuple((n, k + 1) for n, k in s.cb_expiry[S]))


def perform(s, action):
    """Apply one action produced by choices(). Turn boundaries are host events."""
    i, move, target = action
    if move == "ult":
        _ult(s, i, target)
        return
    spend = move == "skill"
    if spend:
        if not s.sp:
            raise ValueError("Cannot spend SP from zero")
        s.sp -= 1
    elif i != S or move != "eba":
        s.sp = min(5, s.sp + 1)

    if i == S:
        if move == "eba":
            _eba(s)
            return
        if spend:
            punch(s, 5)
        else:
            _city_basic(s)
        _damage(s, S, "sw_skill" if spend else "sw_basic", target, credit=True)
        if s.cb[S]:
            _damage(s, S, "sw_extra", target, points=s.cb[S])
        _bonus(s, S, target, spent=spend)
    elif i == Y:
        hit(s, Y, 30)
        if spend:
            s.zone = 3
        else:
            adjacent = [x for x in s.targets() if abs(x - target) == 1]
            _damage(s, Y, "yg_basic", target, credit=True)
            for j in adjacent:
                _damage(s, Y, "yg_adjacent", j)
            _bonus(s, Y, target)
        if s.zone:
            punch(s, 3)
    elif i == P:
        hit(s, P, 20 if move == "basic" else 30)
        if spend:
            banger(s, P, 15)
            _heal(s, 0.12, 240, lowest=True)
        elif move == "eba":
            _damage(s, P, "pearl_eba", credit=True)
            if s.cb[P]:
                _damage(s, P, "pearl_extra", points=s.cb[P])
            _damage(s, P, "pearl_copy", actor=s.archetype, points=s.cb[s.archetype])
            _bonus(s, P)
            _heal(s, 0.08, 160, lowest=True)
            s.learn -= 1
        else:
            _damage(s, P, "pearl_basic", target, credit=True)
            _bonus(s, P, target)
    else:
        if spend:
            s.owner = target
            _dream(s, A, target)
            if getattr(s, "aha_sig", True):
                s.echo = True
                if not s.echo_cd:
                    punch(s, 10)
                    s.echo_cd = 2
            _damage(s, A, "aha_skill", points=s.cb[A], credit=True)
            _damage(s, A, "aha_extra", actor=target, points=s.cb[target])
            _bonus(s, A)
            s.sp = min(5, s.sp + 1)
        else:
            _damage(s, A, "aha_basic", target, points=s.cb[A], credit=True)
            _bonus(s, A, target)
        wish(s)
    if spend:
        _sp_box(s)
