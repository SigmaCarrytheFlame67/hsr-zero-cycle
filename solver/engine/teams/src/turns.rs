//! Action windows and AV scheduling for all three parties.
//! Advance the clock only after draining committed interrupts, openings,
//! resumed choices and any outstanding opportunity to insert an Ultimate.
use super::*;
use stage::{KING_SPD, RANGER_SPD};

#[derive(Clone, Copy)]
enum Next {
    Ally(usize),
    Instant,
    Songbirds,
    Countdown,
    King,
    Ranger(usize),
    Stage(hsr_stages::BoardClock),
}

impl State {
    pub(super) fn ult_ready(&self, i: usize) -> bool {
        if self.cleared || self.wiped || !self.can_act(i) {
            return false;
        }
        if self.sw() && i == SW {
            return self.sw_ready();
        }
        if self.wave() && i == AHA {
            return self.summer.aha.wish >= self.p(AHA, 4, 7) as i32;
        }
        if self.sw() && i == PE && !(0..4).any(|j| j != PE && self.hp[j] > 0.) {
            return false;
        }
        self.energy[i] + 1e-6 >= self.u(i).max_energy && self.u(i).max_energy > 0.
    }
    fn can_ult(&self, i: usize) -> bool {
        if self
            .active
            .is_some_and(|t| t.extra && t.kind != "himeko_assist")
        {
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
            if !self.can_ult(i) {
                continue;
            }
            if self.wave() {
                choices.extend(
                    self.summer_targets(i)
                        .into_iter()
                        .map(|t| Act::new("ult", i, t)),
                );
            } else if self.is_nova() {
                choices.extend(
                    self.nova_targets(i)
                        .into_iter()
                        .map(|t| Act::new("ult", i, t)),
                );
            } else if i == PE {
                choices.extend(
                    SLOTS
                        .filter(|&j| j != PE && self.hp[j] > 0. && self.can_act(j))
                        .map(|j| Act::new("ult", PE, j as i32)),
                );
            } else {
                choices.push(Act::new("ult", i, i as i32));
            }
        }
        if !choices.is_empty() {
            choices.push(WAIT);
            return choices;
        }
        let Some(turn) = self.active else {
            return choices;
        };
        if self.is_nova() {
            self.nova_actions(turn.i, &mut choices);
        } else if self.wave() {
            self.summer_actions(turn.i, &mut choices);
        } else {
            match turn.i {
                SW => self.sw_actions(&mut choices),
                YG => {
                    if self.sp > 0 {
                        choices.push(Act::new("skill", YG, -1));
                    }
                    choices.extend(self.t_codes().into_iter().map(|t| Act::new("basic", YG, t)));
                }
                SPARX => self.sparx_actions(&mut choices),
                PE => self.pearl_actions(&mut choices),
                _ => unreachable!(),
            }
        }
        choices
    }
    fn start_turn(&mut self, turn: Turn) {
        let i = turn.i;
        self.active = Some(turn);
        if self.moc.is_some() {
            self.on_board(|t| t.on_player_turn_start(i, turn.extra));
            self.refresh_board();
            if self.done() {
                return;
            }
        }
        if !turn.extra {
            self.gear.spent = 0;
            self.normal_owner = i;
            if self.cfg.castorice {
                self.check_moon(i, true);
                if self.wiped {
                    return;
                }
            }
            if self.sw() && i == YG {
                self.zone(self.revel.zone.saturating_sub(1));
            }
            if self.wave() {
                self.aha_turn_start(i);
            }
            self.gauge[i] = 0.;
            self.zero_at[i] = 0;
            if self.sw() {
                self.pearl_turn(i);
            }
        } else if turn.kind == "pearl" {
            self.pearl_begin_extra(i);
        }
        if self.sw() {
            self.arcade_turn_start(turn);
        } else if self.wave() {
            self.summer_turn_start(turn);
        } else {
            self.nova_turn_start(turn);
        }
        self.refresh();
        if !turn.extra && !self.can_act(i) {
            self.active = None;
            self.gauge[i] = 10000.;
            self.end_turn(turn);
            if self.events.is_some() {
                self.actor_event(i, "Turn skipped", -1, false);
                self.window = format!("After {}’s skipped turn", self.u(i).name);
            }
            self.finish_action();
            return;
        }
        if self.events.is_some() {
            self.window = if turn.extra {
                format!("{} · {}", self.u(i).name, extra_label(turn.kind))
            } else {
                format!("Before {} acts", self.u(i).name)
            };
        }
    }
    pub(super) fn end_turn(&mut self, turn: Turn) {
        if !turn.extra {
            self.gear.charged = 0;
        }
        if self.moc.is_some() {
            self.on_board(|t| t.on_player_turn_end(turn.i, turn.extra));
            self.moc
                .as_mut()
                .unwrap()
                .guard
                .end_turn(turn.i, turn.extra);
        }
        if self.sw() {
            self.arcade_turn_end(turn);
        } else if self.wave() {
            self.summer_turn_end(turn);
        } else {
            self.nova_turn_end(turn);
        }
        if turn.extra {
            if turn.kind == "pearl" && self.revel.temp_unit == Some(turn.i) {
                self.pearl_end_extra();
            }
        } else {
            self.normal_owner = NO_ACTOR;
            self.dream.end_turn(turn.i);
            self.gear.end_turn(turn.i);
            self.city.end_turn(turn.i);
            if !self.is_nova() {
                self.end_revels(turn.i);
            }
        }
    }
    // Skill/Ultimate target codes can also represent enemies or kit-specific
    // options. These are the actual single-ally casts in the three lineups.
    fn dreamlit_on_ally(&mut self, a: Act) {
        let i = a.slot();
        if self.u(i).cavern != 133 || a.2 < 0 {
            return;
        }
        if !matches!(
            (self.cfg.team, a.0, i),
            (Team::SilverWolf, "ult", PE)
                | (Team::Waveflair, "ult", ROBIN)
                | (Team::Waveflair, "skill", AHA)
                | (Team::Nova, "skill", MARCH | TING)
                | (Team::Nova, "ult", TING)
        ) {
            return;
        }
        let living = std::array::from_fn(|j| {
            if j == BIRD {
                self.wave() && self.summer.robin.present
            } else {
                self.hp[j] > 0.
            }
        });
        self.dream
            .grant(i, a.2 as usize, self.cb(i), self.normal_owner, living);
    }

    fn cast_ult(&mut self, a: Act, buffered: bool) {
        self.dreamlit_on_ally(a);
        let i = a.slot();
        self.acting = i;
        if self.is_nova() {
            self.nova_before(i, "ult", a.2);
        }
        self.declined = 0;
        if let Some(b) = self.board() {
            let bonus = b.pl_per_ult();
            self.on_board(|t| t.on_ultimate(i));
            self.pl(bonus);
        } else if self.cfg.buff == Buff::Banana {
            self.pl(10);
        }
        if self.sw() && i == YG && self.u(YG).lc == 23054 {
            self.revel.fortune = self.u(YG).cone[3] as u8;
        }
        if self.u(i).cavern == 110 && !(self.sw() && i == SW) {
            self.adv(i, 2500.);
        }
        self.dance_advance(i);
        if self.sw() {
            self.pearl_refund(i);
            match i {
                SW => self.sw_ult(),
                YG => self.yao_ult(),
                SPARX => self.sparx_ult(),
                PE => self.pearl_ult(a.2 as usize),
                _ => unreachable!(),
            }
            self.request_e2();
        } else if self.wave() {
            self.summer_ult(a);
            self.summer_after(i);
        } else {
            self.nova_ult(a);
            self.nova_after(i, "ult");
        }
        self.after_cone_cast(a);
        self.acting = NO_ACTOR;
        if self.events.is_some() {
            let action = if buffered {
                "Buffered Ultimate".into()
            } else {
                self.ult_label(a)
            };
            self.actor_event(i, &action, self.ult_target(a), !buffered);
            self.window = format!("After {} Ultimate", self.u(i).name);
        }
    }
    fn ult_target(&self, a: Act) -> i32 {
        if self.sw() && a.slot() == PE
            || self.is_nova() && matches!(a.slot(), MARCH | TING)
            || self.wave() && a.slot() == ROBIN
        {
            a.2
        } else {
            -1
        }
    }
    fn ult_label(&self, a: Act) -> String {
        if !self.is_nova() || a.slot() != HIME {
            return "Ultimate".into();
        }
        if (-2063..=-2000).contains(&a.2) {
            let mask = -2000 - a.2;
            let beams: Vec<_> = (0..6)
                .filter(|k| mask & (1 << k) != 0)
                .map(|k| (k + 1).to_string())
                .collect();
            if beams.is_empty() {
                return "Ultimate · final Pulse only".into();
            }
            format!("Ultimate · Pulse before beams {}", beams.join(", "))
        } else {
            "Ultimate · automatic Pulse timing".into()
        }
    }
    pub(super) fn step(&mut self, a: Act) {
        if self.events.is_some() && self.moc.is_some() {
            self.capture_target(a);
        }
        if a == WAIT {
            if self.events.is_some() {
                self.event("Party", "Hold Ultimates", "", false);
            }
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
                if self.events.is_some() {
                    let label = format!("Queue {}", self.ult_label(a));
                    self.actor_event(a.slot(), &label, self.ult_target(a), true);
                }
            } else {
                self.cast_ult(a, false);
                self.finish_action();
            }
            return;
        }
        let turn = self.active.take().expect("legal turn has an active actor");
        let i = turn.i;
        if !turn.extra {
            self.gauge[i] = 10000.;
            self.zero_at[i] = 0;
        }
        self.declined = 0;
        self.acting = i;
        let tag = if matches!(a.0, "eba" | "farm") {
            "basic"
        } else {
            a.0
        };
        if tag == "skill" {
            self.dreamlit_on_ally(a);
        }
        if self.moc.is_some() && tag == "skill" {
            self.on_board(|t| t.on_skill(i));
        }
        if self.sw() {
            match i {
                SW => self.sw_act(a),
                YG => self.yao_act(a),
                SPARX => self.sparx_act(a),
                PE => self.pearl_act(a),
                _ => unreachable!(),
            }
            self.request_e2();
        } else if self.wave() {
            self.summer_act(a);
            self.summer_after(i);
        } else {
            self.nova_before(i, tag, a.2);
            self.nova_act(a, turn);
            self.nova_after(i, tag);
        }
        if a.0 == "skill" {
            self.after_cone_cast(a);
        }
        self.acting = NO_ACTOR;
        if self.bliss[i] {
            if a.0 == "skill" {
                self.bliss[i] = false;
                self.spend(i, 1, false);
            } else if tag == "basic" {
                self.bliss[i] = false;
                self.pl(5);
                if self.boss.hp > 0. {
                    self.apply(KING, 0.02 * self.boss.max, 0., false, i, false);
                }
            }
        }
        self.end_turn(turn);
        if self.events.is_some() {
            let target = if a.0 == "farm" { -10 - a.2 / 100 } else { a.2 };
            let mut action = match a.0 {
                "eba" => "Enhanced Basic".to_string(),
                "skill" => "Skill".to_string(),
                "farm" if self.arcade.clicks < a.2 % 100 => format!(
                    "Engagement Farming until empty ({} of {}) + Bloom",
                    self.arcade.clicks,
                    a.2 % 100
                ),
                "farm" => format!("Engagement Farming ×{} + Bloom", self.arcade.clicks),
                "assist" => "Call Starblazer Assist".to_string(),
                _ => "Basic".to_string(),
            };
            if turn.extra {
                action.push_str(" · ");
                action.push_str(extra_label(turn.kind));
            }
            self.actor_event(i, &action, target, turn.kind != "sw_chain");
            if turn.kind == "sw_chain" {
                // A resumed volley uses an EBA decision in the engine, but
                // doesn't ask the player to press another button.
                if let Some(e) = self.events.as_mut().and_then(|events| events.last_mut()) {
                    e["automatic_decision"] = json!(true);
                }
            }
            self.window = format!("After {} acts", self.u(i).name);
        }
        self.finish_action();
    }

    fn resolve(&mut self, a: Act) {
        self.declined = 0;
        match a.0 {
            "field" => self.collapse(a.2 as usize),
            "sw_bean" | "sw_box" | "sw_exit" => self.sw_resolve(a.0),
            "yg_tech" => {
                if self.moc.is_some() {
                    self.on_board(|t| t.on_skill(YG));
                }
                self.zone(self.p(YG, 2, 0) as u8);
                self.pl(3);
                self.energy(YG, 30., 0.);
                self.actor_event(YG, "Technique · Skill", -1, false);
            }
            "instant" => self.instant(a.2),
            "pommy" => self.pommy_fire(),
            "ult" => self.cast_ult(a, true),
            "pearl" | "e2" | "Sparxie E2" | "sw_chain" | "himeko_assist" => {
                if let Some(old) = self.active.take() {
                    self.suspended.push(old);
                }
                self.start_turn(Turn {
                    i: a.slot(),
                    extra: true,
                    kind: a.0,
                });
                return;
            }
            _ if self.wave() => self.summer_resolve(a),
            _ => self.nova_resolve(a),
        }
        if self.events.is_some() && a.0 != "ult" {
            self.window = format!("After {}", auto_label(a.0));
        }
        self.finish_action();
    }

    fn next_clock(&self) -> (f64, Next) {
        let mut dt = f64::INFINITY;
        let mut priority = 0;
        let mut next = Next::King;
        let mut check = |t: f64, p: u32, m: Next| {
            if t < dt || t == dt && p > priority {
                dt = t;
                priority = p;
                next = m;
            }
        };
        for i in SLOTS {
            if self.wave() && i == ROBIN && self.summer.robin.fever {
                continue;
            }
            let z = if self.gauge[i] <= EPS {
                self.zero_at[i]
            } else {
                0
            };
            let z = if self.moc.is_some() && z > 0 {
                u32::MAX - z
            } else {
                z
            };
            check(self.gauge[i] / self.spd[i], z, Next::Ally(i));
        }
        if self.moc.is_none() && !self.is_nova() && self.aha_speed > 0. {
            check(self.aha_gauge / self.aha_speed, 0, Next::Instant);
        }
        let b = &self.summer.robin;
        if self.wave() && b.fever {
            check(b.gauge / b.speed, 0, Next::Songbirds);
            check(b.timer / self.p(ROBIN, 43, 8), 0, Next::Countdown);
        }
        if let Some(board) = self.board() {
            if let Some(clock) = board.next_event() {
                check(clock.dt, 0, Next::Stage(clock));
            }
            // StageAbility_Elation creates the natural event only on positive
            // Punchline. Non-Elation teams cannot act for free in group 1037.
            if self.points > 0 {
                check(self.aha_gauge / self.aha_speed, 0, Next::Instant);
            }
            return (dt, next);
        }
        check(self.boss.gauge / KING_SPD, 0, Next::King);
        for (j, a) in self.adds.iter().enumerate() {
            if !a.dead {
                check(a.gauge / RANGER_SPD, 0, Next::Ranger(j + 1));
            }
        }
        (dt, next)
    }
    pub(super) fn settle(&mut self) {
        // An explicit watchdog also bounds malformed, non-advancing states.
        for _ in 0..2048 {
            self.observe_planars();
            if self.done() || self.active.is_some_and(|t| t.extra) {
                return;
            }
            if !self.q.after.is_empty() {
                if self.opening == 0 && (0..4).any(|i| self.can_ult(i)) {
                    if self.events.is_some() {
                        self.window = format!("Queue before {}", auto_label(self.q.after[0].0));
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
            self.expire_echo();
            self.gear.expire();
            let (dt, next) = self.next_clock();
            if self.av + dt > self.cfg.max_av || self.moc.is_some() && self.av + dt >= 150. - 1e-8 {
                self.av = self.cfg.max_av;
                self.timed_out = true;
                return;
            }
            self.av += dt;
            for i in SLOTS {
                if self.wave() && i == ROBIN && self.summer.robin.fever {
                    continue;
                }
                self.gauge[i] = (self.gauge[i] - dt * self.spd[i]).max(0.);
            }
            if self.wave() && self.summer.robin.fever {
                let countdown = self.p(ROBIN, 43, 8);
                let b = &mut self.summer.robin;
                b.gauge = (b.gauge - dt * b.speed).max(0.);
                b.timer = (b.timer - dt * countdown).max(0.);
            }
            if self.moc.is_some() && self.points > 0 || self.moc.is_none() && !self.is_nova() {
                self.aha_gauge = (self.aha_gauge - dt * self.aha_speed).max(0.);
            }
            if self.moc.is_some() {
                self.board_advance(dt);
            } else {
                self.boss.gauge = (self.boss.gauge - dt * KING_SPD).max(0.);
                for a in &mut self.adds {
                    if !a.dead {
                        a.gauge = (a.gauge - dt * RANGER_SPD).max(0.);
                    }
                }
            }
            self.declined = 0;
            match next {
                Next::Stage(clock) => self.board_clock(clock),
                Next::Ally(i) => {
                    self.start_turn(Turn {
                        i,
                        extra: false,
                        kind: "",
                    });
                    continue;
                }
                Next::Instant => {
                    self.instant(0);
                    if self.events.is_some() {
                        self.window = "After the natural Aha Instant".into();
                    }
                }
                Next::Songbirds | Next::Countdown => {
                    let countdown = matches!(next, Next::Countdown);
                    self.bird_turn(countdown);
                    if self.events.is_some() {
                        self.window = if countdown {
                            "After Fever countdown"
                        } else {
                            "After Summer Songbirds"
                        }
                        .into();
                    }
                }
                Next::King => {
                    self.king_turn();
                    self.gear.charged = 0;
                    self.gear.spent = 0;
                    if self.events.is_some() {
                        self.window = "After King Pom-Pom attacks".into();
                    }
                }
                Next::Ranger(t) => {
                    self.ranger_turn(t);
                    self.gear.charged = 0;
                    self.gear.spent = 0;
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
fn extra_label(kind: &str) -> &str {
    match kind {
        "pearl" => "Pearl extra turn",
        "e2" => "Silver Wolf E2",
        "sw_chain" => "Resumed volley",
        "himeko_assist" => "Assist extra turn",
        _ => kind,
    }
}
fn auto_label(kind: &str) -> &str {
    match kind {
        "instant" => "Yao Guang’s Instant",
        "pommy" => "Alloy Pommy",
        "pearl" => "Pearl’s extra turn",
        "yg_tech" => "Yao Guang’s technique",
        "busy" => "Tribbie’s follow-up",
        "march_shifu" => "March’s follow-up",
        "nova_restart" => "Starblazer resumes",
        "nova_entry" => "Himeko’s technique",
        "nova_manual" => "Starblazer Assist",
        "nova_decimation" => "Decimation",
        "sw_exit" => "Godmode ends",
        "sw_bean" | "sw_box" => "Silver Wolf’s loot box",
        "field" => "a Ranger’s field breaks",
        "dance" => "Dahlia’s follow-up",
        "cheers" => "Fervor",
        "fever" => "Fever starts",
        "emanator" => "Aha’s follow-up",
        "aha_crit" => "Work Wonders with THEM",
        _ => kind,
    }
}

#[cfg(test)]
mod dreamlit_tests {
    use super::*;

    #[test]
    fn waveflair_checks_aha_before_emanator_and_includes_present_songbirds() {
        for stage in ["pompom", "yabuli"] {
            let mut cfg = Config::new(&json!({"team":"waveflair","stage":stage})).unwrap();
            let actors = &mut Rc::get_mut(&mut cfg).unwrap().actors;
            actors[AHA].cavern = 133;
            actors[ROBIN].cavern = 133;
            let mut s = State::new(cfg, 1, false);
            s.summer.robin.present = true;
            s.revel.layers[WAVE].clear();
            s.revel.layers[AHA] = vec![(10., 2)];
            s.start_turn(Turn {
                i: AHA,
                extra: false,
                kind: "",
            });
            s.step(Act::new("skill", AHA, WAVE as i32));
            assert_eq!(s.dream.elation(WAVE), 0.16);
            assert_eq!(s.dream.crit_damage(BIRD), 0.12);
            s.revel.layers[ROBIN].clear();
            s.cast_ult(Act::new("ult", ROBIN, WAVE as i32), false);
            assert_eq!(s.dream.elation(WAVE), 0.32);
            assert_eq!(s.dream.crit_damage(AHA), 0.12);
        }
    }

    #[test]
    fn an_enemy_code_a_self_cast_and_a_team_skill_never_trigger() {
        let mut cfg = Config::new(&json!({"team":"nova"})).unwrap();
        for u in &mut Rc::get_mut(&mut cfg).unwrap().actors {
            u.cavern = 133;
        }
        let mut s = State::new(cfg, 1, false);
        s.dreamlit_on_ally(Act::new("ult", MARCH, -10));
        s.dreamlit_on_ally(Act::new("skill", TING, TING as i32));
        s.dreamlit_on_ally(Act::new("skill", TRI, -1));
        assert!((0..4).all(|i| s.dream.elation(i) == 0.));
        s.dreamlit_on_ally(Act::new("skill", MARCH, HIME as i32));
        s.dreamlit_on_ally(Act::new("ult", TING, HIME as i32));
        assert_eq!(s.dream.elation(HIME), 0.32);
    }
}
