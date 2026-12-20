"""Bounded search of the 4.7 Hoolay lineup. Does not load the recorded route."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json

from moc import MocSim, WAIT
from moc_builds import H, W, T
from moc_data import CYCLE_AV, ENEMIES, HOOLAY, REV, STAGE_ID

BAR = ENEMIES[HOOLAY].raw_hp
FORMAT = "hoolay-actions-v1"


def load(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("format"), data.get("stage"), data.get("revision")) != (FORMAT, STAGE_ID, REV):
        raise ValueError("Expected a compatible Hoolay action file")
    if data.get("gear") not in ("card", "hands"):
        raise ValueError("Unknown glove choice")
    return data, tuple(tuple(x) for x in data["actions"])


@dataclass(slots=True)
class Node:
    state: MocSim
    path: tuple = ()


@dataclass(slots=True)
class Attempt:
    node: Node
    expanded: int
    exits: Counter
    starts: int

    @property
    def clear(self):
        return self.node.state.victory


def remaining(s):
    if s.wave == 1:
        return 2 * BAR + sum(t.hp for t in s.enemies)
    return s.enemies[0].hp + (BAR if s.phase == 1 else 0.)


def _resources(s, transition=False):
    """Value actions and resources in rough millions of potential damage."""
    h, w, m, t = s.kits
    power = [e / u.max_energy for e, u in zip(s.energy, s.units)]
    ready = [float(p >= .999999) for p in power]
    weights = (1.08, .31, .32, .74) if s.wave == 1 or transition else (.81, .30, .23, .56)
    bars = sum(cost * (.8 * p + .2 * full) for cost, p, full in zip(weights, power, ready))
    setup = (.23 * min(2, m.support.get(H, 0)) + .35 * m.charge +
             .16 * t.ult_turns[H] + (.17 if t.bene == H else 0.) + .12 * h.co_drive)
    # Readiness becomes more important as the time left to earn another
    # Ultimate runs out. Carrying a party advance into a new wave makes it
    # available to all four allies, including those done with wave one.
    if transition or (s.wave == 1 and s.av > CYCLE_AV * .57):
        setup += 1.50 * power[T]**3 + .38 * power[H]**2 + .55 * power[W]**3
        setup += .24 * (h.protocol == 'verdict' and h.decimation >= 4)
    if transition:
        setup += .23 * ready[W] + .21 * ready[T] + .23 * ready[H]
        setup += .21 * t.bene_turns + .26 * h.semaphore + .15 * float(m.epic > 0)
    elif s.wave == 2:
        setup += .83 * ((-10, w.WEIGHTLESS) in s.debuffs)
        setup += .17 * m.support.get(H, 0) + .10 * t.bene_turns + .21 * h.semaphore
    attacks = .055*h.decimation + .21*h.verdict + .38*h.uses
    if h.auto_pending:
        attacks += .13
    if s.inserts.actions and s.inserts.actions[0][0] == "kit_auto:nova_manual":
        attacks += .48
    return bars + setup + attacks + .052 * min(s.sp, 3)


def _rank(node):
    s = node.state
    eff = (CYCLE_AV - s.av) / CYCLE_AV
    if s.wave == 1:
        progress = -sum(t.hp for t in s.enemies) / 1e6 + 6.75 * eff
        spread = abs(s.enemies[0].hp - s.enemies[1].hp)
        progress -= .10 * spread / 1e6
    else:
        progress = -remaining(s) / 1e6 + 11.25 * eff
        if s.phase == 2 and s.av > 110:
            return progress + _resources(s) * max(.08, (150-s.av) / 40)
    return progress + _resources(s)


def _profile(node):
    # Approximate diversity buckets only. No state is considered proven
    # equivalent and the search never claims an impossibility proof.
    s = node.state
    h, w, m, t = s.kits
    return (s.phase, int(s.av / 8), s.active, s.active_kind, h.protocol, h.uses,
            h.decimation, h.verdict, tuple(round(e / 25) for e in s.energy),
            min(3, s.sp), int(5*m.charge), m.support.get(H), t.bene,
            tuple(s.inserts.actions), tuple(int(t.hp / 100000) for t in s.enemies))


def _keep(pool, width, key=_rank):
    ranked = sorted(pool, key=key, reverse=True)
    seen, chosen, reserve = set(), [], []
    for node in ranked:
        sig = _profile(node)
        if sig in seen:
            reserve.append(node)
            continue
        chosen.append(node)
        seen.add(sig)
        if len(chosen) == width:
            return chosen
    return chosen + reserve[:width - len(chosen)]


def _choices(s, finish_assists):
    actions = s.legal_actions()
    # A player preference, independent of the engine's legal input model.
    # Keep the demonstrated wave-entry window before the free Skill.
    if (finish_assists and s.inserts.actions and WAIT in actions
            and s.inserts.actions[0][0] != "kit_auto:nova_entry"):
        return [WAIT]
    return actions


def _moves(s, wide=False, finish_assists=False):
    """Prefer Himeko for single-ally buffs in the narrower search."""
    for action in _choices(s, finish_assists):
        kind, who, target = action
        if not wide:
            if (kind == "support" or (who == T and kind in ("skill", "ult"))) and target != H:
                continue
            if who == H and kind == "basic" and s.sp > 0:
                continue
        yield action


def _child(node, move, finish_assists):
    s = node.state.clone()
    path = node.path + (move,)
    wave = s.wave
    s.step(move)
    while not s.stop and s.wave == wave and _choices(s, finish_assists) == [WAIT]:
        s.step(WAIT)
        path += (WAIT,)
    return Node(s, path)


def _refine(root, attempt, width, depth, wide, finish_assists, avoid_rage):
    """Reopen the last fifth of the clock on the most promising line.

    A narrow beam can discard an entire ending because a Basic appears to
    lose damage until the next unit spends the SP. Let more alternatives
    survive once the search has an affordable prefix to retry.
    """
    s = root.state
    path = attempt.node.path
    for j, action in enumerate(path):
        s.step(action)
        if s.wave == 2 and s.av >= .8 * CYCLE_AV and not s.stop:
            break
    else:
        return
    beam = [Node(s, path[:j+1])]
    for _ in range(depth):
        pool = []
        for node in beam:
            for move in _moves(node.state, wide, finish_assists):
                child = _child(node, move, finish_assists)
                attempt.expanded += 1
                if avoid_rage and child.state.moon_entries:
                    attempt.exits["Avoid Moon Rage"] += 1
                    continue
                if child.state.victory:
                    attempt.node = child
                    return
                if remaining(child.state) < remaining(attempt.node.state):
                    attempt.node = child
                if child.state.stop:
                    attempt.exits[child.state.stop] += 1
                else:
                    pool.append(child)
        if not pool:
            return
        beam = _keep(pool, width)


def search(units, seed, *, width=10, depth=75, wide=False, report=None, refine=True,
           finish_assists=False, avoid_rage=False, elite_energy=15):
    if width < 1 or depth < 1:
        raise ValueError("Positive search limits required")
    root = Node(MocSim(units, seed=seed, record=False, elite_energy=elite_energy))
    beam, best = [root], root
    expanded = starts = 0
    exits = Counter()
    for wave in (1, 2):
        winners = []
        for d in range(depth):
            pool = []
            for node in beam:
                for move in _moves(node.state, wide, finish_assists):
                    child = _child(node, move, finish_assists)
                    expanded += 1
                    s = child.state
                    if avoid_rage and s.moon_entries:
                        exits["Avoid Moon Rage"] += 1
                        continue
                    if s.victory:
                        return Attempt(child, expanded, exits, starts)
                    if s.stop:
                        exits[s.stop] += 1
                    elif s.wave != wave:
                        winners.append(child)
                    else:
                        pool.append(child)
                    if remaining(s) < remaining(best.state):
                        best = child
            beam = _keep(pool, width)
            if report:
                report(wave, d, beam, winners, best, expanded)
            if not beam:
                break
        if not winners:
            break
        beam = _keep(winners, width, key=lambda n: _resources(n.state, True))
        starts = len(beam)
    result = Attempt(best, expanded, exits, starts)
    if refine and best.state.wave == 2 and best.state.phase == 2:
        _refine(root, result, width * 3, depth, wide, finish_assists, avoid_rage)
    return result


def execute(units, seed, path, *, record=True, elite_energy=15):
    """Replay from a fresh state, validating every wait as well as every input."""
    s = MocSim(units, seed=seed, record=record, elite_energy=elite_energy)
    for action in path:
        s.step(action)
    return s


def checked_search(units, seed, **limits):
    """Always rebuild the chosen line with full logging before reporting it."""
    attempt = search(units, seed, **limits)
    before = attempt.node.state
    after = execute(units, seed, attempt.node.path, elite_energy=before.elite_energy)
    if limits.get("avoid_rage") and after.moon_entries:
        raise RuntimeError("Unexpected Moon Rage in replay")
    if limits.get("finish_assists") and any(
            row.get("pending") not in (None, "", "kit_auto:nova_entry") for row in after.trace):
        raise RuntimeError("Unexpected interruption while an Assist was pending")
    for attr in ("victory", "stop", "wave", "phase", "av", "energy", "ally_hp",
                 "dealt", "hit_seq", "wolves", "instants", "bloodlust", "irate", "rage_gauge"):
        if getattr(before, attr) != getattr(after, attr):
            raise RuntimeError(f"Replay diverged on {attr}")
    if after.rng.getstate() != before.rng.getstate():
        raise RuntimeError("Replay diverged on random draws")
    attempt.node.state = after
    return attempt


def try_path(units, seed, path, *, record=False, elite_energy=15):
    """Follow exactly the saved player inputs and passes, with fresh rolls.

    A different schedule can reject a pass or a target. Stop at the first
    mismatch, even when the next input would have become available later.
    """
    return follow(MocSim(units, seed=seed, record=record, elite_energy=elite_energy), path)


def follow(s, path):
    """Use a caller-supplied state for controlled interventions."""
    commands = 0
    for move in path:
        if s.stop:
            break
        if s.wave == 2 and s._foes_finished():
            s.step(WAIT)
            break
        if move not in s.legal_actions():
            return s, commands, move
        s.step(move)
        commands += move != WAIT
    if not s.stop and s.wave == 2 and s._foes_finished():
        s.step(WAIT)
    return s, commands, None


def _sample(units, path, first, count, elite_energy):
    wins, stops = [], Counter()
    for seed in range(first, first + count):
        s, n, rejected = try_path(units, seed, path, elite_energy=elite_energy)
        if s.victory:
            wins.append(seed)
        else:
            stops[n, s.stop or (str(rejected) if rejected else "Inputs exhausted")] += 1
    return wins, stops


def verify(units, path, first, count, *, workers=1, elite_energy=15):
    if first < 0 or count < 0 or workers < 1:
        raise ValueError("Use nonnegative seeds and sample sizes and at least one worker")
    workers = min(workers, count)
    if workers < 2:
        wins, stops = _sample(units, path, first, count, elite_energy)
    else:
        from concurrent.futures import ProcessPoolExecutor
        wins, stops = [], Counter()
        with ProcessPoolExecutor(max_workers=workers) as pool:
            step = (count + workers - 1) // workers
            parts = [pool.submit(_sample, units, path, first + start,
                                 min(step, count - start), elite_energy)
                     for start in range(0, count, step)]
            for part in parts:
                ok, bad = part.result()
                wins.extend(ok)
                stops.update(bad)
    return dict(first=first, count=count, wins=wins,
                stops=[dict(after=n, reason=why, count=k)
                       for (n, why), k in stops.most_common()])
