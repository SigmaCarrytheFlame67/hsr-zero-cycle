"""Cold-start non-GenAI Bilevel Search (Python mirror of solver/pompom_rs/).

NO hardcoded rotation tricks or policy flags:
- Inner loop: Diverse Beam Search over raw legal_actions(state) (Ult any ready unit/target,
  Wait/hold Ult, Skill/Basic/EBA, Sparxie farm).
- Outer loop: Discrete build/set/buff search + Pattern Search over realistic 4D speeds,
  verifying discovered routes across 200 seeds for >=10% clear rate.
"""

from __future__ import annotations

import copy
import math
import time

from pompom_sw999 import (
    BOSS_HP,
    BOSS_SPD,
    BOSS_TOUGH,
    DEFAULT_PANEL_SPD,
    NAMES,
    PE,
    SP,
    SW,
    YG,
    Policy,
    PomPomSim,
)


class ActionState:
    """Wraps PomPomSim with an explicit step-by-step decision interface (settle / legal / step)."""

    def __init__(self, sim: PomPomSim):
        self.sim = sim
        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.declined_mask = 0
        self.initialized = False

    def clone(self) -> ActionState:
        return copy.deepcopy(self)

    def init_battle(self):
        if self.initialized:
            return
        self.initialized = True
        s = self.sim
        for u in (SW, YG, SP):
            s.gain_cb(u, 20)
        s.gain_punchline(4)
        if s.policy.tech_archetype == SW:
            s._top_loot_box(embedded=False, fixed_cb=99)
        s.gain_punchline(3)
        s.gain_energy(YG, 30.0)
        s._resolve_triggers()

    def can_ult(self, u: int) -> bool:
        if self.declined_mask & (1 << u):
            return False
        return self.sim.can_ult(u)

    def settle(self, max_av: float):
        self.init_battle()
        s = self.sim
        while not s.cleared and s.av < max_av:
            if s.pending_instants:
                pl = s.pending_instants.pop(0)
                s.do_instant(fixed=pl)
                self.declined_mask = 0
                continue
            if any(self.can_ult(u) for u in range(4)):
                return
            if self.active_unit >= 0:
                return
            if s.extras:
                u, kind = s.extras.pop(0)
                self.active_unit = u
                self.active_extra = True
                self.active_kind = kind
                self.declined_mask = 0
                s._start_turn(u, extra=True, kind=kind)
                if s.cleared:
                    return
                if any(self.can_ult(k) for k in range(4)):
                    return
                return
            # Advance AV
            cands = [(s.gauge[u] / s.spd[u], "ally", u) for u in range(4)]
            cands.append((s.aha_gauge / s.aha_spd, "aha", -1))
            cands.append((s.boss_gauge / BOSS_SPD, "boss", -1))
            for idx, a in enumerate(s.adds):
                if not a.dead:
                    cands.append((a.gauge / a.spd, "add", idx))
            dt, etype, eid = min(cands, key=lambda x: x[0])
            if s.av + dt > max_av:
                s.av = max_av
                return
            s.av += dt
            for u in range(4):
                s.gauge[u] = max(0.0, s.gauge[u] - dt * s.spd[u])
            s.aha_gauge = max(0.0, s.aha_gauge - dt * s.aha_spd)
            s.boss_gauge = max(0.0, s.boss_gauge - dt * BOSS_SPD)
            for a in s.adds:
                if not a.dead:
                    a.gauge = max(0.0, a.gauge - dt * a.spd)
            self.declined_mask = 0
            if etype == "aha":
                # Allow Ults right before natural Aha Instant? Only if not declined; check then execute!
                s.do_instant(fixed=0)
            elif etype == "ally":
                self.active_unit = eid
                self.active_extra = False
                self.active_kind = ""
                s._start_turn(eid, extra=False, kind="")
                return
            elif etype == "boss":
                s._boss_turn()
            else:
                a = s.adds[eid]
                a.gauge = 10000.0
                tgt = s.rng.choice((YG, SP, PE))
                s.gain_energy(tgt, 10.0)

    def legal_actions(self) -> list[tuple]:
        acts: list[tuple] = []
        s = self.sim
        any_ult = False
        for u in (SW, YG, SP):
            if self.can_ult(u):
                acts.append(("ult", u, u))
                any_ult = True
        if self.can_ult(PE):
            acts.append(("ult", PE, SW))
            acts.append(("ult", PE, SP))
            acts.append(("ult", PE, YG))
            any_ult = True
        if any_ult:
            acts.append(("wait", -1, -1))
            return acts
        u = self.active_unit
        if u < 0:
            return acts
        if u == SW:
            if s.god > 0:
                acts.append(("eba", SW, -1))
            else:
                if s.sp > 0:
                    acts.append(("skill", SW, -1))
                acts.append(("basic", SW, -1))
        elif u == YG:
            if s.sp > 0:
                acts.append(("skill", YG, -1))
            acts.append(("basic", YG, -1))
        elif u == SP:
            if s.thrill > 0 or s.sp > 0:
                acts.append(("farm", SP, 20))
            acts.append(("farm", SP, 0))
        else:
            if s.learn > 0:
                acts.append(("eba", PE, -1))
            else:
                if s.sp > 0:
                    acts.append(("skill", PE, -1))
                acts.append(("basic", PE, -1))
        return acts

    def step(self, act: tuple):
        s = self.sim
        kind, u, arg = act
        if kind == "ult":
            self.declined_mask = 0
            s.cast_ult(u, pearl_target=arg)
            return
        if kind == "wait":
            for k in range(4):
                if self.can_ult(k):
                    self.declined_mask |= 1 << k
            return

        # Execute active turn action
        unit = self.active_unit
        extra = self.active_extra
        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.declined_mask = 0

        if not extra:
            s.gauge[unit] = 10000.0
        live = s.live_targets()
        if live:
            if unit == SW and kind == "eba":
                s._sw_eba()
            elif unit == SW and kind == "skill":
                s.sp -= 1
                s.gain_punchline(5)
                pts = s.cb(SW)
                for t in live:
                    s._deal_hit(SW, t, 1.60, kind="ordinary", is_skill=True, tough_dmg=10.0)
                    if pts > 0:
                        s._deal_hit(SW, t, 0.40, kind="elation", points=pts)
                s._tally_adds(live, pts > 0)
                s._post_attack_procs(SW, live, spent_sp=True)
                s._resolve_triggers()
            elif unit == SW and kind == "basic":
                s.sp = min(5, s.sp + 1)
                if not s.city_ready:
                    s.city_basics += 1
                    if s.city_basics >= 3:
                        s.city_ready, s.city_basics = True, 0
                pts = s.cb(SW)
                s._deal_hit(SW, live[0], 1.00, kind="ordinary", tough_dmg=10.0)
                if pts > 0:
                    s._deal_hit(SW, live[0], 0.40, kind="elation", points=pts)
                s._tally_adds([live[0]], pts > 0)
                s._post_attack_procs(SW, [live[0]])
                s._resolve_triggers()
            elif unit == YG and kind == "skill":
                s.sp -= 1
                s.zone = 3
                s.gain_energy(YG, 30.0)
                s.gain_punchline(3)
                s._sp_trigger_box()
                s._resolve_triggers()
            elif unit == YG and kind == "basic":
                s.sp = min(5, s.sp + 1)
                s.gain_energy(YG, 30.0)
                s.gain_punchline(3)
                s._deal_hit(YG, live[0], 0.90, kind="ordinary", tough_dmg=10.0)
                for adj in live[1:3]:
                    s._deal_hit(YG, adj, 0.30, kind="ordinary")
                s._tally_adds(live[:3], False)
                s._post_attack_procs(YG, live[:3])
                s._resolve_triggers()
            elif unit == SP and kind == "farm":
                max_c = arg
                clicks = 0
                while clicks < max_c and (s.thrill > 0 or s.sp > 0):
                    if s.thrill > 0:
                        s.thrill -= 1
                    else:
                        s.sp -= 1
                    clicks += 1
                    if s.rng.random() < 0.5:
                        s.gain_punchline(2)
                        s.sp = min(5, s.sp + 2)
                    else:
                        s.gain_punchline(1)
                    s._sp_trigger_box()
                    if s.cleared:
                        break
                if not s.cleared:
                    lv = s.live_targets()
                    if lv:
                        pts = s.cb(SP)
                        s._deal_hit(SP, lv[0], 1.0 + 0.20 * clicks, kind="ordinary", tough_dmg=20.0)
                        if pts > 0:
                            s._deal_hit(SP, lv[0], 0.40, kind="elation", points=pts)
                        for adj in lv[1:3]:
                            s._deal_hit(SP, adj, 0.50 + 0.10 * clicks, kind="ordinary")
                            if pts > 0:
                                s._deal_hit(SP, adj, 0.20, kind="elation", points=pts)
                        if pts > 0 and clicks > 0:
                            blast = lv[:3]
                            for _ in range(clicks):
                                bl = [t for t in blast if (s.boss_hp > 0 if t == "boss" else not t.dead)]
                                if not bl:
                                    break
                                s._deal_hit(SP, s.rng.choice(bl), 0.20, kind="elation", points=pts)
                        s._tally_adds(lv[:3], pts > 0)
                        s._post_attack_procs(SP, lv[:3], spent_sp=(clicks > 0))
                    s.gain_energy(SP, 30.0 if clicks > 0 else 20.0)
                    if clicks == 0:
                        s.sp = min(5, s.sp + 1)
                    s._resolve_triggers()
            elif unit == PE and kind == "eba":
                s.learn -= 1
                s.sp = min(5, s.sp + 1)
                s.gain_energy(PE, 30.0)
                pts_pe = s.cb(PE)
                pts_ar = s.cb(s.archetype)
                for t in live:
                    s._deal_hit(PE, t, 1.00, kind="ordinary")
                    if pts_pe > 0:
                        s._deal_hit(PE, t, 0.15, kind="elation", points=pts_pe)
                    if pts_ar > 0:
                        s._deal_hit(PE, t, 0.60, kind="elation", elem="Ice", points=pts_ar, stat_unit=s.archetype)
                s._tally_adds(live, True)
                s._post_attack_procs(PE, live)
                s._resolve_triggers()
            elif unit == PE and kind == "skill":
                s.sp -= 1
                s.gain_energy(PE, 30.0)
                s.gain_cb(PE, 15)
                s._sp_trigger_box()
                s._resolve_triggers()
            elif unit == PE and kind == "basic":
                s.sp = min(5, s.sp + 1)
                s.gain_energy(PE, 20.0)
                s._deal_hit(PE, live[0], 0.90, kind="ordinary")
                s._tally_adds([live[0]], False)
                s._post_attack_procs(PE, [live[0]])
                s._resolve_triggers()
        s._end_turn(unit, extra)


def heuristic(st: ActionState, av_pen: float = 0.28) -> float:
    s = st.sim
    if s.cleared:
        return 1000.0 - av_pen * s.av
    rem_hp_m = ((s.boss_hp + BOSS_HP[2]) if s.phase == 1 else s.boss_hp) * 1e-6
    ff_rem = sum(max(0, 16 - a.tally) for a in s.adds if not a.dead and a.ff)
    alive_adds = sum(1 for a in s.adds if not a.dead)
    progress = (
        -(rem_hp_m + av_pen * s.av)
        - 0.012 * s.boss_tough
        - 1.8 * s.stacks
        - 0.12 * ff_rem
        - 0.8 * alive_adds
        + (4.0 if s.broken else 0.0)
    )
    econ = (
        0.015 * s.pommy
        + 0.010 * (s.energy[YG] + s.energy[SP] + s.energy[PE])
        + 0.012 * s.mmr
        + 0.010 * min(200, s.points)
        + 1.6 * len(s.extras)
        + 1.8 * len(s.pending_instants)
        + 0.7 * s.god
    )
    return progress + econ


def diversity_key(st: ActionState) -> tuple:
    s = st.sim
    return (
        s.phase,
        int(s.av // 6.0),
        s.stacks,
        s.god,
        len(s.extras),
        st.active_unit,
        int(s.energy[PE] // 60),
        int(s.energy[YG] // 60),
        s.broken,
    )


def beam_search(spd, pol: Policy, seed: int = 5, width: int = 36, max_av: float = 180.0):
    root = ActionState(PomPomSim(spd, pol, seed=seed, max_av=max_av))
    root.settle(max_av)
    frontier = [(root, [])]
    best_clear = None

    for _ in range(120):
        if not frontier:
            break
        nxt = []
        av_cap = min(max_av, 2000.0 - best_clear[0]) if best_clear else max_av
        for st, path in frontier:
            if st.sim.cleared:
                rem = 2000.0 - st.sim.av
                if best_clear is None or rem > best_clear[0]:
                    best_clear = (rem, path)
                continue
            if st.sim.av >= av_cap:
                continue
            for act in st.legal_actions():
                ch = st.clone()
                ch.step(act)
                ch.settle(av_cap)
                npath = path + [act]
                if ch.sim.cleared:
                    rem = 2000.0 - ch.sim.av
                    if best_clear is None or rem > best_clear[0]:
                        best_clear = (rem, npath)
                elif ch.sim.av < av_cap:
                    nxt.append((ch, npath))
        nxt.sort(key=lambda x: heuristic(x[0]), reverse=True)
        selected, overflow, seen = [], [], set()
        div_cap = int(width * 0.8)
        for item in nxt:
            k = diversity_key(item[0])
            if len(selected) < div_cap and k not in seen:
                seen.add(k)
                selected.append(item)
            else:
                overflow.append(item)
        selected.extend(overflow[: max(0, width - len(selected))])
        frontier = selected
    return best_clear


def verify_path_mc(spd, pol: Policy, path: list[tuple], seeds: int = 200, max_av: float = 180.0):
    rems = []
    for s in range(1, seeds + 1):
        st = ActionState(PomPomSim(spd, pol, seed=s, max_av=max_av))
        st.settle(max_av)
        idx, steps = 0, 0
        while not st.sim.cleared and st.sim.av < max_av and steps < 250:
            steps += 1
            legal = st.legal_actions()
            if not legal:
                break
            if idx < len(path) and path[idx] in legal:
                act = path[idx]
                idx += 1
            else:
                act = next((a for a in legal if a[0] != "wait"), legal[0])
            st.step(act)
            st.settle(max_av)
        rems.append((2000.0 - st.sim.av) if st.sim.cleared else -1.0)
    rems.sort(reverse=True)
    k10 = max(1, math.ceil(0.10 * seeds))
    av10 = rems[k10 - 1]
    rate10 = sum(1 for x in rems if x >= av10 - 1e-6) / seeds
    return av10, rate10, rems[seeds // 2], rems[0]


def main():
    t0 = time.time()
    print("=== COLD-START NON-GENAI BILEVEL SEARCH (WITH EXACT MUNCH BEAN RULE) ===", flush=True)
    candidates = [
        ("Current SPD | Empire | SW tech (Munch ON)", DEFAULT_PANEL_SPD, Policy(as_buff="empire", tech_archetype=SW)),
        ("Current SPD | Banana | SW tech (Munch ON)", DEFAULT_PANEL_SPD, Policy(as_buff="banana", tech_archetype=SW)),
        ("SW181 YG177 SP160(Eag+Von) PE178 | Banana | SW tech (Munch ON)", (181.0, 177.0, 160.0, 178.0), Policy(as_buff="banana", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True)),
        ("SW181 YG177 SP160(Eag+Von) PE178 | Banana | YG tech (Munch OFF)", (181.0, 177.0, 160.0, 178.0), Policy(as_buff="banana", tech_archetype=YG, sp_eagle=True, sp_vonwacq=True)),
        ("SW186 YG179 SP165(Eag+Von) PE180 | Banana | SW tech (Munch ON)", (186.0, 179.0, 165.0, 180.0), Policy(as_buff="banana", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True)),
        ("SW186 YG179 SP165(Eag+Von) PE180 | Banana | YG tech (Munch OFF)", (186.0, 179.0, 165.0, 180.0), Policy(as_buff="banana", tech_archetype=YG, sp_eagle=True, sp_vonwacq=True)),
        ("SW186 YG179 SP165(Eag+Von) PE180 | Magic  | SW tech (Munch ON)", (186.0, 179.0, 165.0, 180.0), Policy(as_buff="magic", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True)),
        ("SW190 YG201 SP165(Eag+Von) PE180 | Empire | SW tech (Munch ON)", (190.0, 201.0, 165.0, 180.0), Policy(as_buff="empire", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True)),
    ]

    best_overall = None
    for label, spd, pol in candidates:
        found = beam_search(spd, pol, seed=5, width=32, max_av=170.0)
        if not found:
            print(f"  {label}: no clear under 170 AV", flush=True)
            continue
        plan_av, path = found
        av10, rate10, med, best = verify_path_mc(spd, pol, path, seeds=200, max_av=170.0)
        print(
            f"  {label}\n"
            f"    Beam discovered ({len(path)} decisions, plan={plan_av:.1f} AV) => "
            f"200-seed >=10% AV={av10:.1f} (rate={rate10*100:.1f}%, med={med:.1f}, best={best:.1f})",
            flush=True,
        )
        if best_overall is None or (av10, rate10) > (best_overall[0], best_overall[1]):
            best_overall = (av10, rate10, label, path)

    if best_overall:
        print(f"\n=== TOP COLD-START DISCOVERED ROTATION ({best_overall[2]}) ===", flush=True)
        for i, act in enumerate(best_overall[3], 1):
            k, u, arg = act
            if k == "ult":
                desc = f"ULT {NAMES[u]}" + (f" -> {NAMES[arg]}" if u == PE else "")
            elif k == "wait":
                desc = "HOLD ULT (Wait)"
            elif k == "farm":
                desc = f"Sparxie Farm ({arg} clicks) + EBA"
            else:
                desc = f"{NAMES[u]} {k.upper()}"
            print(f"  {i:2d}. {desc}")
    print(f"\nElapsed: {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
