"""Interactive experimental zero-cycle engine for Himeko's 4.7 Hoolay side.

This module has no route or HUD checkpoints. The separate moc_replay driver
specifies player inputs. A waiting decision advances exactly one action or
opens the next prompt. It never guesses a Basic or spends an Ultimate.
"""
from __future__ import annotations

from copy import copy, deepcopy
from random import Random

from action_priority import InsertQueue
from kits.nova import NovaEngine
from light_cones import get_lc_effect
from moc_builds import H, R, T, W, IDS, LOADOUTS, team
from moc_data import PUNCHLINE_PER_ULT
from moc_stage import ALLY_NAMES, NAMES, Stage

WAIT = ("wait", -1, -1)


class MocSim(NovaEngine, Stage):
    def __init__(self, units=None, *, seed=1, pins=(), wolves=(), record=True,
                 card_traces=True, entry_instant=False, all_targets=False, instant_pins=(),
                 carry_break=False, limbo_stance=False, elite_energy=15):
        self.units = list(units) if units is not None else team()
        if tuple(u.char_id for u in self.units) != IDS or any(
                u.cone_id != LOADOUTS[i][0] for i, u in enumerate(self.units)):
            raise ValueError("This encounter study covers the four showcase characters and cones")
        if elite_energy not in (10, 15):
            raise ValueError("Choose 10 or 15 base Energy per elite kill")
        self.elite_energy = elite_energy
        self.record, self.all_targets = record, all_targets
        self.carry_break, self.limbo_stance = carry_break, limbo_stance
        self.rng = Random(seed)
        self.display_rng = Random(f"limbo-{seed}")
        self.pins, self.wolf_pins = tuple(pins), tuple(wolves)
        self.instant_pins = tuple(instant_pins)
        self.instants = []
        self.hit_seq, self.wolves, self.first_odds = [], [], ()
        self.trace, self.details, self.draws, self.gains, self.packets = [], [], [], [], []
        self.dealt = self.last_damage = 0.
        self.active, self.active_kind = -1, ""
        self.closing_turn = False
        self.stop = ""
        self.victory = self.change_bar = False
        self.kills = []
        self.mem_attacks = 0
        self.inserts = InsertQueue()
        self.sp = 3
        self.points = 0
        self.ally_hp = [u.hp for u in self.units]
        self.ally_max_hp = self.ally_hp.copy()
        self.ally_shield = [0.] * 4
        self.spd = [u.panel_spd for u in self.units]
        self.energy = [.5 * u.max_energy for u in self.units]
        self.lc_effs = [get_lc_effect(u.cone_id, u.superimposition) for u in self.units]
        self.use_tech, self.active_dim_slot = (True, False, True, True), R
        self._prepare_equipment()
        self._init_kits()
        if card_traces:
            self.kits[W].trace_levels = {3: 9}
        self._start_wave(1)
        for k in self.kits:
            k.entry(self)
        for k in self.kits:
            k.after_entry(self)
        self._note("Team techniques")
        if entry_instant:
            self._instant(extra=True)
        self.inserts.enqueue(("kit_auto:nova_entry", H, -1))

    def clone(self):
        # Recorded traces contain nested packet history. Keep that history
        # independent for interactive editing. Search clones at input
        # boundaries can share read-only build and Light Cone data.
        if self.record or self.event_depth or self.kills:
            return deepcopy(self)
        cp = object.__new__(type(self))
        cp.__dict__ = self.__dict__.copy()
        for attr in ("rng", "display_rng"):
            r = Random(0)
            r.setstate(getattr(self, attr).getstate())
            setattr(cp, attr, r)
        for attr, value in vars(self).items():
            if isinstance(value, (list, dict)):
                setattr(cp, attr, value.copy())
        cp._packet_mods = {}
        cp.enemies = [copy(t) for t in self.enemies]
        cp.inserts = self.inserts.clone()
        cp.summons = {key: copy(m) for key, m in self.summons.items()}
        cp.kits = cp.listeners = tuple(copy(k) for k in self.kits)
        for k in cp.kits:
            for attr, value in vars(k).items():
                if isinstance(value, (list, dict, set)):
                    setattr(k, attr, value.copy())
        cp.kits[W].attacked = [codes.copy() for codes in self.kits[W].attacked]
        return cp

    def _log(self, msg):
        if self.record:
            self.details.append(msg)

    def _note(self, label):
        if not self.record:
            return
        mem, nova = self.kits[R], self.kits[H]
        self.trace.append(dict(wave=self.wave, phase=self.phase, av=self.av, label=label,
            bloodlust=self.bloodlust, irate=self.irate, moon=self.rage_gauge is not None,
            energy=tuple(self.energy), hp=tuple(self.ally_hp), sp=self.sp, points=self.points,
            mem=mem.charge * 100, remainder=mem.energy_remainder, uses=nova.uses,
            protocol=nova.protocol, dec=nova.decimation, verdict=nova.verdict,
            dmg=self.dealt - self.last_damage, enemies=tuple(
                (NAMES[t.mid], t.hp, t.toughness, t.gauge / self.enemy_speed(t, t.data.spd))
                for t in self.enemies), clocks=tuple(g / s for g, s in zip(self.gauge, self.spd)),
            packets=tuple(self.packets), gains=tuple(self.gains), rolls=tuple(self.draws)))
        self.last_damage = self.dealt
        self.packets.clear()
        self.gains.clear()
        self.draws.clear()

    def _begin(self, actor, extra=False):
        self.active = actor
        self.active_kind = "himeko_assist" if extra else ""
        if not extra:
            self.gauge[actor] = 0.
            self.zero_at[actor] = 0
        self.emit("turn_start", actor=actor, extra=extra, kind=self.active_kind)
        self.refresh_stats()
        self._note(ALLY_NAMES[actor] + (" extra" if extra else " turn"))

    def _turn(self, action):
        kind, actor, arg = action
        extra = bool(self.active_kind)
        if not extra:
            self.gauge[actor] = 10000.
        if kind == "assist":
            self._press_himeko_assist(actor, self.active_kind)
        else:
            self.joint = actor == R and kind == "basic" and arg == -1
            self.emit("before_action", actor=actor, kind=kind, actual_kind=kind, arg=arg)
            self.kits[actor].act(self, kind, arg)
            self.emit("after_action", actor=actor, kind=kind, actual_kind=kind, arg=arg)
            self.joint = False
        if kind == "assist" and actor == H:
            # Settle Himeko's own attack chain before aging her timed buffs.
            self.closing_turn = True
        else:
            self.emit("turn_end", actor=actor, extra=extra, kind=self.active_kind)
        self.active, self.active_kind = -1, ""
        self.refresh_stats()
        self._note(f"{ALLY_NAMES[actor]} {kind}")

    def _ult(self, actor, arg):
        self.emit("before_ultimate", actor=actor, arg=arg)
        self.points += PUNCHLINE_PER_ULT
        self.emit("before_action", actor=actor, kind="ult", actual_kind="ult", arg=arg)
        self.kits[actor].ult(self, arg)
        self.emit("after_action", actor=actor, kind="ult", actual_kind="ult", arg=arg)
        if self.units[actor].cavern_id == "110":
            self._adv_gauge(actor, 2500.)
        if actor == T:
            dist = 10000. * self.cones[T][0]
            for j in range(4):
                self._adv_gauge(j, dist)
            for summon in self.summons.values():
                summon.gauge = max(0., summon.gauge - dist)
        self.refresh_stats()
        self._note(f"{ALLY_NAMES[actor]} ult")

    def _ult_actions(self):
        for i, k in enumerate(self.kits):
            if self.ally_hp[i] > 0 and k.ult_ready(self):
                for arg in k.ult_targets(self):
                    yield ("ult", i, arg)

    def legal_actions(self):
        if self.stop:
            return []
        if self.change_bar or self._foes_finished():
            return [WAIT]
        if self.summon_input:
            i, key = self.summon_input
            return self.kits[i].choices(self, key)
        out = list(self._ult_actions())
        # An Ultimate can trigger an automatic Assist while an ordinary
        # actor is waiting. Settle that insert before the actor can spend
        # its action. An Ultimate can still be buffered during the gap.
        if self.active >= 0 and not self.inserts.actions:
            i = self.active
            out.extend(self.kits[i].actions(self))
            if self._can_himeko_assist(i):
                out.append(("assist", i, -1))
        else:
            out.append(WAIT)
        return out

    def _advance(self):
        if self.change_bar:
            self._next_phase()
        elif self._foes_finished():
            if self.wave == 2:
                self.victory, self.stop = True, "Victory"
                self._note(self.stop)
            else:
                self.inserts = InsertQueue()
                self.active, self.active_kind = -1, ""
                self._start_wave(2)
                self.inserts.enqueue(("kit_auto:nova_entry", H, -1))
        elif self.inserts.actions:
            name, i, arg = self.inserts.actions.pop(0)
            if name == "himeko_assist":
                self._begin(i, extra=True)
            else:
                key = name.removeprefix("kit_auto:")
                self.kits[i].resolve(self, key, arg)
                # Companion attack -> newly triggered automatic -> caller.
                # Preserve any pre-existing Ultimate ahead of the Assist.
                queue = self.inserts.actions
                if (key == "nova_manual" and len(queue) >= 2 and
                        queue[0][0] == "himeko_assist" and queue[1][0].startswith("kit_auto:nova_")):
                    queue[0], queue[1] = queue[1], queue[0]
                self.refresh_stats()
                self._note(key + (f" via {ALLY_NAMES[arg]}" if key == "nova_manual" else ""))
        else:
            self._advance_clock()
            self.refresh_stats()
        if self.closing_turn and not (self.inserts.actions or self.change_bar):
            self.closing_turn = False
            self.emit("turn_end", actor=H, extra=False, kind="")
            self.refresh_stats()

    def step(self, action):
        if action not in self.legal_actions():
            raise ValueError(f"Illegal action {action} on wave {self.wave} at {self.av:.3f} AV")
        self._packet_mods.clear()
        kind, actor, arg = action
        if self.record and action != WAIT:
            prior = self.trace[-1]["label"]
            reserved = self.active
            extra = self.active_kind
            pending = self.inserts.actions[0][0] if self.inserts.actions else ""
        if action == WAIT:
            self._advance()
        elif kind == "ult":
            self._ult(actor, arg)
        elif kind == "support":
            _, key = self.summon_input
            self.summon_input = None
            self.kits[actor].choose_action(self, key, kind, arg)
            self.refresh_stats()
            self._note(f"Mem support {ALLY_NAMES[arg]}")
        else:
            self._turn(action)
        if self.record and action != WAIT:
            self.trace[-1].update(command=action, prior=prior, reserved=reserved,
                                  extra=extra, pending=pending)
