use super::*;
use hsr_stages::BoardClock;

#[derive(Clone, Copy)]
enum Next {
    Player(usize),
    Summon(SummonId),
    Stage(BoardClock),
    Instant,
}

impl State {
    pub(crate) fn moc_turn_start(&mut self, turn: Turn) -> bool {
        self.on_board(|b| b.begin_player_turn(turn.i, turn.extra));
        self.sync_board();
        !self.done()
    }
    pub(crate) fn moc_turn_end(&mut self, turn: Turn) {
        self.on_board(|b| b.on_player_turn_end(turn.i, turn.extra));
        self.moc
            .as_mut()
            .unwrap()
            .guard
            .end_turn(turn.i, turn.extra);
    }
    pub(crate) fn moc_clock(&mut self) {
        let mut best = (f64::INFINITY, u32::MAX, Next::Instant);
        let mut check = |dt: f64, rank: u32, next: Next| {
            if (dt, rank) < (best.0, best.1) {
                best = (dt, rank, next);
            }
        };
        // Preserve the first advance at zero, then party slot order.
        for i in SLOTS {
            let rank = if self.gauge[i] <= EPS && self.zero_at[i] != 0 {
                self.zero_at[i]
            } else {
                100 + i as u32
            };
            check(self.gauge[i] / self.spd[i], rank, Next::Player(i));
        }
        for x in &self.summons {
            check(x.gauge / x.spd, 150, Next::Summon(x.id));
        }
        if let Some(e) = self.board().unwrap().next_event() {
            check(e.dt, 200, Next::Stage(e));
        }
        // StageAbility_Elation creates a neutral Instant only after the
        // party gains Punchline. 1037 supplies none on its own.
        let speed = self.cfg.moc.unwrap().aha_speed;
        if self.points > 0 {
            check(
                self.moc.as_ref().unwrap().instant_gauge / speed,
                300,
                Next::Instant,
            );
        }
        let (dt, _, next) = best;
        let m = self.moc.as_mut().unwrap();
        let b = m.board.as_mut().unwrap();
        b.advance(dt);
        self.av = b.av();
        if self.av >= 150. - 1e-8 {
            self.stop_moc("Cycle expired");
            self.event("Stage", "Cycle expired", "", false);
            return;
        }
        if self.points > 0 {
            m.instant_gauge = (m.instant_gauge - speed * dt).max(0.);
        }
        for i in SLOTS {
            self.gauge[i] = (self.gauge[i] - self.spd[i] * dt).max(0.);
        }
        self.elapse_summons(dt);
        if dt > 0. {
            self.emit(Event::Elapsed(dt));
        }
        self.declined = 0;
        match next {
            Next::Player(i) => {
                self.start_turn(Turn {
                    i,
                    extra: false,
                    kind: "",
                });
                return;
            }
            Next::Summon(id) => self.summon_turn(id),
            Next::Stage(e) => self.moc_enemy_turn(e),
            Next::Instant => self.neutral_instant(),
        }
        self.finish_action();
    }
    fn moc_enemy_turn(&mut self, event: BoardClock) {
        let name = event
            .enemy
            .map_or("Stage", |t| self.board().unwrap().enemies()[t].data.name);
        if let Some(t) = event.enemy {
            if self.board().unwrap().enemies()[t].broken() {
                let mut delay = 0.;
                self.emit(Event::BeforeRecovery {
                    target: t,
                    delay: &mut delay,
                });
                if !self.alive(t) {
                    return;
                }
                if delay > 0. {
                    self.moc
                        .as_mut()
                        .unwrap()
                        .board
                        .as_mut()
                        .unwrap()
                        .delay(t, delay);
                    self.event(name, "Weakness Break recovery delayed", "", false);
                    return;
                }
            }
        }
        self.moc.as_mut().unwrap().active_foe = event.enemy.unwrap_or(NO_ACTOR);
        self.on_board(|b| b.resolve(event));
        self.moc.as_mut().unwrap().active_foe = NO_ACTOR;
        self.sync_board();
        if let Some(t) = event.enemy {
            if self.alive(t) {
                self.enemy_end(t);
            }
        }
        if self.events.is_some() {
            let notes = std::mem::take(&mut self.moc.as_mut().unwrap().notes);
            let label = if notes.is_empty() {
                "Turn".into()
            } else {
                notes
                    .iter()
                    .map(|line| {
                        line.strip_prefix(name)
                            .unwrap_or(line)
                            .trim_start_matches([' ', '·'])
                            .replace(" -> ", " → ")
                    })
                    .collect::<Vec<_>>()
                    .join(" · ")
            };
            self.event(name, &label, "", false);
            self.window = format!("After {name}");
        }
    }

    fn neutral_instant(&mut self) {
        self.moc.as_mut().unwrap().instant_gauge = 10000.;
        let p = std::mem::take(&mut self.points);
        self.on_board(|t| t.on_aha());
        let mult = 1. + 5. * p as f64 / (p as f64 + 240.);
        for _ in 0..10 {
            let live = self.live();
            if self.done() || live.is_empty() {
                break;
            }
            let c = 200. + 10. * f64::from(self.board().unwrap().level());
            if self.rng.random() < 0.5 {
                let i = self.rng.randbelow(4);
                let b = self.board().unwrap();
                self.receive(IncomingHit {
                    slot: i,
                    raw: 1.,
                    energy: 2.,
                    err_bonus: b.ally_err_bonus(i),
                    defense_constant: c,
                    def_ratio: b.ally_def_ratio(i),
                    vulnerability: 0.,
                });
                continue;
            }
            let t = if live.len() == 1 {
                live[0]
            } else {
                self.rng.choice(&live)
            };
            let b = self.board().unwrap();
            let e = &b.enemies()[t];
            // The neutral event uses enemy effects only, excluding every
            // character's personal attack, crit, cone and damage stats.
            let mut effects = Mods::default();
            for i in SLOTS {
                let q = Query {
                    actor: i,
                    target: Some(t),
                    tag: "neutral",
                    reading: 0,
                };
                let mut m = Mods::default();
                self.role(i).stats(self, i, q, &mut m);
                match self.role(i) {
                    Role::Pela => effects.ignore += m.ignore,
                    Role::Welt => {
                        effects.ignore += m.ignore;
                        effects.pen += m.pen;
                    }
                    Role::Sparkle | Role::Rin | Role::Tribbie | Role::Permansor => {
                        effects.vuln += m.vuln
                    }
                    _ => {}
                }
            }
            let defense = e.data.defense * (1. - effects.ignore).max(0.);
            let damage = b.instant_base()
                * 3.
                * mult
                * (1. - e.data.res[Element::Quantum as usize] + effects.pen)
                * e.stance_factor()
                * c
                / (c + defense)
                * (1. + e.vulnerability + effects.vuln)
                * e.damage_scale;
            let shield = b.barrier();
            self.on_board(|b| b.neutral_aha_damage(t, damage));
            let absorbed = (shield - self.board().unwrap().barrier()).max(0.);
            self.damage += if absorbed > 0. { absorbed } else { damage };
            self.moc.as_mut().unwrap().absorbed += absorbed;
            if self.tracing() {
                self.moc.as_mut().unwrap().hits.push(json!({"actor":-1,"target":t,"kind":"aha","damage":damage,"barrier_loss":absorbed}));
            }
        }
        self.on_board(|t| {
            t.settle_kills();
            t.after_aha();
        });
        if self.events.is_some() {
            self.event(
                "Aha",
                &format!("Neutral Instant ({p} Punchline)"),
                "",
                false,
            );
            self.window = "After Aha".into();
        }
    }
}
