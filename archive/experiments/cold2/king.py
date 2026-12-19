"""Asat Pramad, 30511021. Conditional encounter model, see KING.md.

Timers and HP follow the level tables. All phase origins come from HP loss.
No replay or fixed action timeline is used. Tuple state permits cheap copies.
"""
from math import inf

LEVEL = 1.32
ATK = 18 * 35.628147 * 1.1
BASE = 14880 * .375 * 484.69086 * 6.2
HP = tuple(round(BASE * k) for k in (1, 1.2, 1.65))
ADD_HP = round(279 * 1.833333 * 484.69086 * 6.2)
# MazeBuff 3034004 uses its fifth parameter for multi-phase enemies.
VORACITY = .65 * HP[2]
EPS = 1e-8
PARTY = (0, 1, 2, 3)
BOSS, SPAWN, ENSEMBLE, ULTRA, DICE, SETUP, RECOVER = range(7)
NAMES = ("Asat", "Take the Stage", "Comedian Ensemble", "The Game Is On",
         "Gambit", "Formation", "Knockdown ends")


def _av(speed, fraction=1):
    return 10000 * fraction / (speed * LEVEL)


def _put(xs, i, value):
    return xs[:i] + (value,) + xs[i+1:]


def _log(s, msg):
    if hasattr(s, "log"):
        s.log(msg)


def _timer(s, i, time):
    s.king_times = _put(s.king_times, i, time)


def _spawn(s):
    # Phase three removes the two hidden faces from team formation.
    slots = 4
    prior = sum(x > 0 for x in s.enemy[1:])
    s.enemy = (s.enemy[0],) + tuple(
        (s.enemy[i] or ADD_HP) if i <= slots else 0 for i in range(1,5))
    if not prior:
        _timer(s, ENSEMBLE, s.t + _av(167))
    _log(s, f"Comediologists +{slots-prior}")


def init(s):
    """The caller applies opening Tainted Remains, equipment and party effects."""
    s.debt = s.himeko = s.voracity = 0.
    s.tragic = 0.
    s.ally_barrier = 0
    s.ally_shield = (0.,)*4
    s.ally_weaken = s.boss_weaken = 0
    s.meme = ()
    s.dice = False
    s.knocked = s.broken = False
    s.vor_active = False
    s.vor_refills = 0
    s.suppression = 0.
    s.dice_count = 0
    s.charge_time = s.t
    _enter(s, 1)


def _enter(s, phase):
    s.phase = phase
    s.king_times = (inf,)*7
    s.enemy = (0,)*5
    s.king_round = 0
    s.boss_barrier = s.boss_shield = 0
    s.dice = s.broken = s.knocked = False
    s.meme = ()
    if phase == 4:
        _log(s, "Asat defeated")
        return
    cap = HP[phase-1]
    s.debt = min(s.debt, .1)  # carry a fraction, capped at phase change
    s.enemy = (cap * (1.-s.debt), 0, 0, 0, 0)
    _log(s, f"Phase {phase}, {s.enemy[0]:.0f} HP")
    _timer(s, BOSS, s.t + _av(140 * (1.35 if phase == 3 else 1)))
    _timer(s, SPAWN, s.t + _av(115 * (1,1.15,1.30)[phase-1]))
    _spawn(s)
    if phase >= 2:
        _timer(s, ULTRA, s.t + _av(95 * (1.35 if phase == 3 else 1)))
    if phase == 2:
        s.dice = True
    if phase == 3:
        s.himeko, s.charge_time = 30., s.t
        s.dice_count = 0
        _timer(s, DICE, s.t + _av(140, .5))
        _timer(s, SETUP, s.t + _av(120))
        _face(s)


def active(s):
    return tuple(i for i,hp in enumerate(s.enemy) if hp > 0)


def resistance(s, target, element):
    weak = ("fire", "imaginary", "wind" if not target or s.knocked else "physical")
    return 0. if element.lower() in weak else .2


def vulnerability(s, target=0):
    return .3 if s.knocked else 0.


def weaken(s):
    return .3 if s.ally_weaken else 0.


def remaining(s):
    """Boss HP proxy, counting linked faces once. Forecast assumes full carry cap."""
    if s.phase == 4:
        return 0.
    reserve = 0. if s.vor_active else VORACITY * (1.-s.debt if s.phase == 3 else .9)
    return s.enemy[0] + .9*sum(HP[s.phase:]) + reserve


def _boss_hp(s, hp):
    if s.knocked:
        s.enemy = (hp,hp,hp,0,0)
    else:
        s.enemy = (hp,) + s.enemy[1:]


def deal(s, dmg, target=0, elation=False):
    """Credit only damage absorbed. Caller has already applied vulnerability."""
    if s.phase > 3 or dmg <= 0 or s.enemy[target] <= 0:
        return 0.
    if s.boss_barrier & (1 << target):
        s.boss_barrier &= ~(1 << target)
        return 0.
    if target and not s.knocked:
        loss = min(s.enemy[target], dmg)
        s.enemy = _put(s.enemy,target,s.enemy[target]-loss)
        if not s.enemy[target]:
            s.tragic += 1.2 * ATK
            if not any(s.enemy[1:]):
                _timer(s, ENSEMBLE, inf)
            s.kill(5)
        return loss
    blocked = min(s.boss_shield, dmg)
    s.boss_shield -= blocked
    ratio = (1. if elation else .5) if s.vor_active else 0.
    loss = min(s.enemy[0] / (1.+ratio), dmg - blocked)
    pressure = ratio * loss
    hp = max(0., s.enemy[0] - (loss+pressure))
    cap = VORACITY if s.vor_active else HP[s.phase-1]
    if s.hp[3] > 0:
        s.debt += .25 * loss / cap
    if s.vor_active:
        s.suppression += pressure / cap
        s.voracity = 0. if hp <= EPS else hp
    _boss_hp(s, 0. if hp <= EPS else hp)
    return loss


def _charge(s):
    if s.phase == 3:
        s.himeko = min(100., s.himeko + .8 * (s.t-s.charge_time))
        s.charge_time = s.t


def attack(s):
    """Once after a qualifying Elation-path attack, never per damage packet."""
    if s.phase == 3:
        _charge(s)
        s.himeko = min(100., s.himeko+2)


def _assist(s):
    s.himeko = 0.
    s.knocked = s.broken = True
    _boss_hp(s, max(1., s.enemy[0] - .08 * (VORACITY if s.vor_active else HP[2])))
    if s.vor_active:
        s.voracity = s.enemy[0]
    s.king_times = (inf,)*6 + (s.t + _av(140),)
    s.meme = ()
    _log(s, "Void Slash, all three faces exposed")
    s.advance_all()


def after_action(s):
    """Call after each atomic action, including one combined multi-hit attack."""
    if s.phase > 3:
        return
    if not s.enemy[0] and s.phase == 3 and s.debt+s.suppression < .8-EPS:
        s.vor_active = True
        s.vor_refills += 1
        s.voracity = VORACITY * (1.-s.debt-s.suppression)
        _boss_hp(s, s.voracity)
        _log(s,f"Voracity refill {s.vor_refills}, {s.voracity:.0f} HP")
    elif not s.enemy[0]:
        _enter(s,s.phase+1)
        return
    _charge(s)
    if s.himeko >= 100-EPS and not s.knocked:
        _assist(s)


def protect(s, i, amount):
    """Apply to post-defense damage, before Pearl's barrier."""
    if s.ally_barrier & (1 << i):
        s.ally_barrier &= ~(1 << i)
        return 0.
    if s.ally_shield:
        used = min(s.ally_shield[i], amount)
        amount -= used
        s.ally_shield = _put(s.ally_shield, i, s.ally_shield[i]-used)
    used = min(amount,s.tragic)
    s.tragic -= used
    return amount-used


def _live(s):
    return tuple(i for i in PARTY if s.hp[i] > 0)


def _hit(s, name, scale, energy=10, targets=None):
    targets = _live(s) if targets is None else targets
    if targets:
        s.hit(targets, energy, ATK*scale*(.7 if s.boss_weaken else 1.), name)


def _single(s):
    live = _live(s)
    if live:
        who = s.single(live) if hasattr(s, "single") else s.rng.choice(live)
        _hit(s, "Mocked Gaze", 3.5, 10, (who,))


def _cc(s, probability):
    live = _live(s)
    if live and s.rng.random() < probability:
        s.control(s.rng.choice(live))


def _face(s):
    if s.king_round % 2:
        _hit(s, "Triple Contempt", 3.5)
    else:
        _hit(s, "Nihility's Joy", 2.5)
    _hit(s, "Board-Clearing Ball Game", 3.3)
    _cc(s, .6)
    s.king_round += 1


def _meme(s):
    if s.meme:
        _detonate(s,s.meme)
    else:
        s.meme = _live(s)
        _log(s,"Meme Setup")


def _detonate(s, marks):
    s.meme = tuple(i for i in s.meme if i not in marks)
    for i in marks:
        if s.hp[i] > 0:
            _hit(s, f"Meme {i}", 3., 0)


def choices(s):
    if s.phase > 3:
        return ()
    if s.dice:
        return (("dice weaken", "dice shield", "dice damage") if s.dice_count % 2
                else ("dice instant", "dice barrier", "dice damage"))
    return tuple(f"meme {i}" for i in s.meme if s.hp[i] > 0)


def choose(s, token):
    if token not in choices(s):
        raise ValueError(f"Illegal encounter choice {token}")
    _log(s,token)
    if token.startswith("meme "):
        _detonate(s, (int(token.split()[1]),))
        return
    first = s.dice_count % 2 == 0
    s.dice_count += 1
    s.dice = False
    if first:
        if token == "dice barrier":
            s.ally_barrier = 15
        else:
            s.boss_barrier = sum(1 << i for i in active(s))
        if token != "dice instant":
            _timer(s, ULTRA, s.t)
    else:
        if token == "dice shield":
            s.ally_shield = tuple(.5 * hp for hp in s.max_hp)
        else:
            s.boss_shield += .05 * HP[s.phase-1]
        if token == "dice weaken":
            s.boss_weaken = 2
        else:
            s.ally_weaken = 2
    if token == "dice damage":
        for i in active(s):
            deal(s,.025*(ADD_HP if i else HP[s.phase-1]),i)
    else:
        _hit(s, "Die backlash", 3., 0)
        _cc(s, .9)
    if token == "dice instant":
        s.instant(20)


def next_av(s):
    return min(s.king_times)


def _boss(s):
    getattr(s,"enemy_turn",lambda:None)()
    s.ally_weaken = max(0,s.ally_weaken-1)
    s.boss_weaken = max(0,s.boss_weaken-1)
    n = s.king_round
    if s.phase == 3:
        _face(s)
        return
    s.king_round += 1
    if s.phase == 1:
        if n == 0:
            _single(s)
            _hit(s,"Existential Farce",2.5)
        elif n % 2:
            _hit(s,"Existential Farce",2.5)
            _meme(s)
        else:
            _meme(s)
            _single(s)
    else:
        if n % 4 in (0,1):
            _single(s)
        else:
            _hit(s,"Existential Farce",2.5)
        if n % 2:
            s.dice = True
        else:
            _meme(s)


def act(s):
    """Resolve a single due clock. Resolve ties by calling again at the same AV."""
    due = next_av(s)
    if due == inf or abs(s.t - due) > EPS:
        raise ValueError("Set s.t to the next due enemy clock before calling act")
    i = s.king_times.index(due)
    _charge(s)
    _log(s,NAMES[i])
    if i == RECOVER:
        s.knocked = s.broken = False
        s.enemy = (s.enemy[0],0,0,0,0)
        s.king_times = (s.t, s.t, inf, s.t+_av(95*1.35), s.t+_av(140,.5), s.t+_av(120), inf)
    elif i == BOSS:
        _timer(s,i,s.t+_av(140*(1.35 if s.phase == 3 else 1)))
        _boss(s)
    elif i == SPAWN:
        _timer(s,i,s.t+_av(115*(1,1.15,1.3)[s.phase-1]))
        _spawn(s)
    elif i == ENSEMBLE:
        _timer(s,i,s.t+_av(167))
        live = _live(s)
        count = sum(h>0 for h in s.enemy[1:])
        if live:
            targets = list(live)
            if len(live) > count:
                s.rng.shuffle(targets)
            _hit(s,"Punchline Analysis",2.,5,tuple(targets[:count]))
            # When no unmarked target remains, the ability falls back to a draw.
            for _ in range(count-len(live)):
                alive = _live(s)
                if alive:
                    _hit(s,"Punchline Analysis",2.,5,(s.rng.choice(alive),))
    elif i == ULTRA:
        _timer(s,i,s.t+_av(95*(1.35 if s.phase == 3 else 1)))
        s.broken = False
        _hit(s,"The Game Is On",6.5,20)
    elif i == DICE:
        _timer(s,i,s.t+_av(140))
        s.dice = True
    else:
        _timer(s,i,s.t+_av(120))
        _meme(s)
    after_action(s)
