//! Input priority. A positive hit charge can open an animation buffer.
//! Committed actions, high-priority abilities and player prompts stay distinct.
use super::*;
use stage::{KING_SPD, RANGER_SPD};

#[derive(Clone, Copy)]
enum Next {
    Ally(usize),
    Summon(SummonId),
    King,
    Ranger(usize),
}

impl State {
    pub(super) fn ult_ready(&self, i: usize) -> bool {
        !self.wiped
            && !self.cleared
            && self.board().is_none_or(|b| b.can_act(i))
            && self.energy[i] + 1e-6 >= self.u(i).energy_cap
            && self.u(i).energy_cap > 0.
    }
    fn can_ult(&self, i: usize) -> bool {
        if self.active.is_some_and(|t| t.extra) {
            return false;
        }
        if !self.q.after.is_empty() {
            return self.q.can_buffer(i) && self.ult_ready(i);
        }
        self.q.actions.is_empty()
            && self.q.abilities.is_empty()
            && self.declined & (1 << i) == 0
            && self.ult_ready(i)
    }
    pub(super) fn legal(&self) -> Vec<Act> {
        let mut choices = Vec::new();
        if self.done() {
            return choices;
        }
        for i in SLOTS {
            if self.can_ult(i) {
                choices.extend(
                    self.role(i)
                        .ult_targets(self, i)
                        .into_iter()
                        .map(|t| Act::new("ult", i, t)),
                );
            }
        }
        if !choices.is_empty() {
            choices.push(WAIT);
            return choices;
        }
        if let Some(turn) = self.active {
            self.role(turn.i).actions(self, turn.i, &mut choices);
        }
        choices
    }
    pub(super) fn start_turn(&mut self, turn: Turn) {
        let i = turn.i;
        self.active = Some(turn);
        if self.moc.is_some() && !self.moc_turn_start(turn) {
            return;
        }
        if !turn.extra {
            self.normal_owner = i;
            if self.cfg.castorice {
                self.check_moon(i, true);
                if self.wiped {
                    return;
                }
            }
            if self.u(i).cone.turn_energy > 0. {
                self.energy(i, self.u(i).cone.turn_energy, 0.);
            }
            self.gauge[i] = 0.;
            self.zero_at[i] = 0;
        }
        self.emit(Event::TurnStart {
            actor: i,
            extra: turn.extra,
        });
        // Huohuo's OnPhase1 dispel precedes Imprisonment's Phase1End tick.
        if !turn.extra && self.board().is_some_and(|b| !b.can_act(i)) {
            self.on_board(|b| b.expire_turn_control(i));
        }
        self.refresh();
        if !turn.extra && self.board().is_some_and(|b| !b.can_act(i)) {
            self.active = None;
            self.gauge[i] = 10000.;
            self.emit(Event::TurnEnd {
                actor: i,
                extra: false,
            });
            self.moc_turn_end(turn);
            self.normal_owner = NO_ACTOR;
            if self.events.is_some() {
                self.actor_event(i, "Turn skipped", -1, false);
                self.window = format!("After {}’s skipped turn", self.u(i).name);
            }
            self.finish_action();
            return;
        }
        if self.events.is_some() {
            self.window = if turn.extra {
                format!("{}’s extra turn", self.u(i).name)
            } else {
                format!("Before {} acts", self.u(i).name)
            };
        }
    }
    fn cast_ult(&mut self, a: Act, buffered: bool) {
        let i = a.slot();
        self.acting = i;
        self.emit(Event::BeforeAction(a));
        self.emit(Event::BeforeUltimate(a));
        self.declined = 0;
        if let Some(board) = self.board() {
            let bonus = board.pl_per_ult();
            self.on_board(|b| b.on_ultimate(i));
            self.pl(bonus);
        } else if self.cfg.buff == Buff::Banana {
            self.pl(10);
        }
        if self.u(i).cavern == 110 {
            self.adv(i, 2500.);
        }
        let cone = self.u(i).cone;
        if cone.ult_aa_team > 0. {
            for j in SLOTS {
                self.adv(j, 10000. * cone.ult_aa_team);
            }
        }
        if cone.ult_sp > 0. {
            self.spend(i, cone.ult_sp as i32, false);
        }
        self.role(i).ult(self, i, a.2);
        if cone.ult_energy > 0. {
            self.energy(i, cone.ult_energy, 0.);
        }
        self.emit(Event::AfterAction(a));
        self.acting = NO_ACTOR;
        if self.events.is_some() {
            let target = if a.2 == a.1 && self.role(i).ult_targets(self, i).len() == 1 {
                -1
            } else {
                a.2
            };
            self.actor_event(
                i,
                if buffered {
                    "Buffered Ultimate"
                } else {
                    "Ultimate"
                },
                target,
                !buffered,
            );
            if self.role(i) == Role::Acheron {
                self.record_rain(i);
            }
            self.window = format!("After {} Ultimate", self.u(i).name);
        }
    }
    pub(super) fn step(&mut self, a: Act) {
        if self.events.is_some() && self.moc.is_some() && (-41..=-10).contains(&a.2) {
            self.moc_select((-10 - a.2) as usize);
        }
        if a == WAIT {
            self.event("Party", "Hold Ultimates", "", false);
            if !self.q.after.is_empty() {
                self.q.close();
            } else {
                for i in SLOTS {
                    if self.can_ult(i) {
                        self.declined |= 1 << i;
                    }
                }
            }
            return;
        }
        if a.0 == "ult" {
            if !self.q.after.is_empty() {
                self.q.actions.push_back(a);
                self.q.eligible &= !(1 << a.slot());
                let target =
                    if a.2 == a.1 && self.role(a.slot()).ult_targets(self, a.slot()).len() == 1 {
                        -1
                    } else {
                        a.2
                    };
                self.actor_event(a.slot(), "Queue Ultimate", target, true);
            } else {
                self.cast_ult(a, false);
                self.finish_action();
            }
            return;
        }
        let turn = self
            .active
            .take()
            .expect("validated command needs an active actor");
        let i = turn.i;
        if !turn.extra && turn.kind.is_empty() {
            self.gauge[i] = 10000.;
            self.zero_at[i] = 0;
        }
        self.declined = 0;
        self.acting = i;
        self.emit(Event::BeforeAction(a));
        // Coup de Main may have removed the whole wave in BeforeAction.
        // The original Skill then has no valid combat and pays no costs.
        if self.target(-10).is_some() {
            if self.moc.is_some() && a.0 == "skill" {
                self.on_board(|b| b.on_skill(i));
            }
            self.role(i).act(self, i, a);
        }
        self.emit(Event::AfterAction(a));
        self.acting = NO_ACTOR;
        if self.bliss[i] {
            if a.0 == "skill" {
                self.bliss[i] = false;
                self.spend(i, 1, false);
            } else if matches!(a.0, "basic" | "eba" | "farm") {
                self.bliss[i] = false;
                self.pl(5);
                if self.boss.hp > 0. {
                    self.apply(KING, 0.02 * self.boss.max, 0., false, i, false);
                }
            }
        }
        if let Some(kind) = self.next_segment.take() {
            self.active = Some(Turn { kind, ..turn });
        } else {
            self.emit(Event::TurnEnd {
                actor: i,
                extra: turn.extra,
            });
            if self.moc.is_some() {
                self.moc_turn_end(turn);
            }
            if !turn.extra {
                self.normal_owner = NO_ACTOR;
            }
        }
        if self.events.is_some() {
            self.actor_event(i, self.role(i).label(a), a.2, true);
            self.window = if self.active.is_some() {
                format!("Between {}’s attacks", self.u(i).name)
            } else {
                format!("After {} acts", self.u(i).name)
            };
        }
        self.finish_action();
    }
    fn resolve(&mut self, a: Act) {
        self.declined = 0;
        if a.slot() < 4 && self.board().is_some_and(|b| !b.can_act(a.slot())) {
            self.stop_moc("Control blocks a queued follow-up or extra turn");
            return;
        }
        match a.0 {
            "extra" | "resurgence" => {
                if let Some(saved) = self.active.take() {
                    self.suspended.push(saved);
                }
                self.start_turn(Turn {
                    i: a.slot(),
                    extra: true,
                    kind: a.0,
                });
                return;
            }
            "field" => self.collapse(a.2 as usize),
            "pommy" => self.pommy_fire(),
            "ult" => self.cast_ult(a, true),
            _ => self.role(a.slot()).resolve(self, a.slot(), a.0, a.2),
        }
        if self.events.is_some() && a.0 != "ult" {
            self.window = match a.0 {
                "pommy" => "After Alloy Pommy".into(),
                "field" => "After a Ranger’s force field breaks".into(),
                _ => format!("After {}’s follow-up", self.u(a.slot()).name),
            };
        }
        self.finish_action();
    }
    fn enemy_speeds(&self) -> [f64; 5] {
        let mut speeds = [RANGER_SPD; 5];
        speeds[KING] = KING_SPD;
        for (t, base) in speeds.iter_mut().enumerate().take(1 + self.adds.len()) {
            *base = (*base * (1. + self.enemy_modifier(t))).max(1.);
        }
        speeds
    }
    fn next_clock(&self, speeds: &[f64; 5]) -> (f64, Next) {
        let mut dt = f64::INFINITY;
        let mut priority = 0;
        let mut next = Next::King;
        let mut check = |time: f64, p: u32, m: Next| {
            if time < dt || time == dt && p > priority {
                dt = time;
                priority = p;
                next = m;
            }
        };
        for i in SLOTS {
            let z = if self.gauge[i] <= EPS {
                self.zero_at[i]
            } else {
                0
            };
            check(self.gauge[i] / self.spd[i], z, Next::Ally(i));
        }
        for x in &self.summons {
            check(x.gauge / x.spd, 0, Next::Summon(x.id));
        }
        check(self.boss.gauge / speeds[KING], 0, Next::King);
        for (j, a) in self.adds.iter().enumerate() {
            if !a.dead {
                check(a.gauge / speeds[j + 1], 0, Next::Ranger(j + 1));
            }
        }
        (dt, next)
    }
    pub(super) fn settle(&mut self) {
        for _ in 0..2048 {
            if self.done() || self.active.is_some_and(|t| t.extra) {
                return;
            }
            if !self.q.after.is_empty() {
                if self.opening == 0 && (0..4).any(|i| self.can_ult(i)) {
                    if self.events.is_some() {
                        self.window = "Queue before Alloy Pommy fires".into();
                    }
                    return;
                }
                self.q.close();
            }
            if !self.q.abilities.is_empty() {
                let a = self.q.abilities.remove(0);
                self.resolve(a);
                continue;
            }
            if let Some(a) = self.q.actions.pop_front() {
                self.resolve(a);
                continue;
            }
            if self.opening > 0 {
                self.open_boss();
                self.finish_action();
                self.declined = 0;
                if self.events.is_some() {
                    self.window = "After King Pom-Pom’s opening".into();
                }
                continue;
            }
            if self.active.is_none() {
                if let Some(turn) = self.suspended.pop() {
                    self.active = Some(turn);
                    if self.events.is_some() {
                        self.window = format!("Resume {}’s turn", self.u(turn.i).name);
                    }
                }
            }
            if self.active.is_some() || (0..4).any(|i| self.can_ult(i)) {
                return;
            }
            if self.moc.is_some() {
                self.moc_clock();
                continue;
            }
            let speeds = self.enemy_speeds();
            let (dt, next) = self.next_clock(&speeds);
            if self.av + dt > self.cfg.max_av {
                self.av = self.cfg.max_av;
                self.timed_out = true;
                return;
            }
            self.av += dt;
            for i in SLOTS {
                self.gauge[i] = (self.gauge[i] - dt * self.spd[i]).max(0.);
            }
            self.elapse_summons(dt);
            self.boss.gauge = (self.boss.gauge - dt * speeds[KING]).max(0.);
            for (j, a) in self.adds.iter_mut().enumerate() {
                if !a.dead {
                    a.gauge = (a.gauge - dt * speeds[j + 1]).max(0.);
                }
            }
            if dt > 0. {
                self.emit(Event::Elapsed(dt));
            }
            self.declined = 0;
            match next {
                Next::Ally(i) => {
                    self.start_turn(Turn {
                        i,
                        extra: false,
                        kind: "",
                    });
                    continue;
                }
                Next::Summon(id) => self.summon_turn(id),
                Next::King => {
                    self.king_turn();
                    if self.events.is_some() {
                        self.window = "After King Pom-Pom attacks".into();
                    }
                }
                Next::Ranger(t) => {
                    self.ranger_turn(t);
                    if self.events.is_some() {
                        self.window = format!("After {} attacks", self.label(code(t)));
                    }
                }
            }
            self.finish_action();
        }
        self.halted = true;
    }
}
