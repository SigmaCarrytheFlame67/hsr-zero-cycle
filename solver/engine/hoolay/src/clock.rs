//! Gauge advancement and player input windows. A Wait consumes exactly one
//! system event. No player action is implicitly committed by advancing.
use super::*;
use services::{DELAYS, HOLIDAY, WEIGHTLESS};

#[derive(Clone, Copy)]
enum Clock {
    Ally(usize),
    Mem,
    Enemy(usize),
    Stage(usize),
    Instant,
}

impl Battle<'_> {
    /// Standalone stage fixture for encounter tests. Wave two skips the
    /// preceding fight and does not represent a legal route to that wave.
    pub fn for_stage(stage: &'static dyn Stage, seed: u64, wave: u8) -> Self {
        let mut b = Self::new(stage, Config::default(), seed, true);
        if wave == 2 {
            b.inserts.clear();
            b.start_wave(2);
            b.inserts.push_back(Insert::Entry);
        }
        b
    }
    pub(super) fn new(stage: &'static dyn Stage, config: Config, seed: u64, record: bool) -> Self {
        let mut b = Self::fresh(stage, config, seed, record);
        b.start_wave(1);
        b.gain_energy(W, 30., 0.);
        b.adv_gauge(R, 3000.);
        b.gain_energy(T, 50., 0.);
        b.gain_energy(T, 50., 0.);
        b.dimension();
        b.note("Team techniques");
        if config.entry_instant {
            b.instant(true);
        }
        b.inserts.push_back(Insert::Entry);
        b
    }
    pub(super) fn fresh(
        stage: &'static dyn Stage,
        config: Config,
        seed: u64,
        record: bool,
    ) -> Self {
        let hp = config.units.map(|u| u.hp);
        Self {
            bridge: bridge::Binding::default(),
            stage,
            config,
            account: globals::Account::new(config.globals.castorice),
            seed,
            record,
            rng: PyRng::new(seed),
            display: None,
            log: Log::default(),
            custom: [0.; 24],
            enemies: vec![],
            wave: 1,
            phase: 1,
            change_bar: false,
            sp: 3,
            ally_hp: hp,
            ally_max_hp: hp,
            energy: config.units.map(|u| 0.5 * u.cap),
            gauge: [10000.; 4],
            spd: config.units.map(|u| u.spd),
            stop: String::new(),
            av: 0.,
            event_clocks: [None; 4],
            points: 0,
            victory: false,
            active: None,
            extra: false,
            closing: false,
            inserts: VecDeque::new(),
            zero_tick: 0,
            zero_at: [0; 4],
            first_av: None,
            instant_gauge: 10000.,
            bloodlust: 0,
            irate: 0,
            moon_entries: 0,
            mem_attacks: 0,
            nova: Nova {
                uses: 1,
                sees: 1,
                remaining: config.nova_quota(),
                ..Nova::default()
            },
            welt: Welt::default(),
            mem: Mem {
                first: true,
                ..Mem::default()
            },
            ting: Ting::default(),
            deaths: VecDeque::new(),
            dealt: 0.,
            hit_seq: vec![],
            wolves: vec![],
            instants: vec![],
        }
    }
    pub(super) fn start_wave(&mut self, wave: u8) {
        if wave == 2 {
            self.first_av = Some(self.av);
        }
        self.wave = wave;
        self.account_wave();
        self.av = 0.;
        self.phase = 1;
        self.moon_entries = 0;
        self.gauge.fill(10000.);
        self.zero_tick = 0;
        self.zero_at.fill(0);
        self.event_clocks.fill(None);
        self.instant_gauge = 10000.;
        if self.mem.present {
            self.mem.gauge = 10000.;
        }
        self.enemies = self
            .stage
            .wave(wave)
            .iter()
            .copied()
            .map(Enemy::new)
            .collect();
        self.stage.wave_start(self);
        if wave > 1 && !self.is_external() {
            self.phase_change();
            self.dimension();
        }
        if self.record {
            self.note(format!("Enter wave {wave}"));
        }
    }
    fn phase_change(&mut self) {
        if self.nova.continuation > 0 {
            self.inserts.push_back(Insert::Restart);
        } else {
            self.trigger_nova();
        }
        for e in &mut self.enemies {
            e.debuffs[DELAYS] = 0;
        }
        for t in &mut self.welt.attacked {
            t.clear();
        }
    }
    pub(super) fn next_bar(&mut self) {
        self.phase += 1;
        self.change_bar = false;
        let t = &mut self.enemies[0];
        t.phase = self.phase;
        t.inherited_break = self.config.carry_break && t.broken();
        t.hp = t.data.hp;
        t.toughness = t.data.toughness;
        t.gauge = 0.;
        t.killer = -1;
        t.turns = 0;
        t.flag = 1;
        t.burned = 0.;
        t.burn_left = 0;
        let weightless = t.debuffs[WEIGHTLESS];
        t.debuffs.fill(0);
        t.debuffs[WEIGHTLESS] = weightless;
        self.stage.phase_start(self);
        if !self.is_external() {
            self.phase_change();
        }
        if self.record {
            self.note(format!(
                "{} phase {}",
                self.enemies[0].data.name, self.phase
            ));
        }
    }
    fn next_clock(&mut self) {
        let mut items = Vec::with_capacity(self.enemies.len() + 10);
        for i in ALL {
            if self.ally_hp[i] > 0. {
                let priority = if self.zero_at[i] == 0 {
                    100 + i as u32
                } else {
                    self.zero_at[i]
                };
                items.push((Clock::Ally(i), self.gauge[i], self.spd[i], priority));
            }
        }
        if self.mem.present {
            items.push((Clock::Mem, self.mem.gauge, 130. * (1. + 0.08), 120));
        }
        for i in self.live_targets() {
            items.push((
                Clock::Enemy(i),
                self.enemies[i].gauge,
                self.enemy_speed(i),
                200 + i as u32,
            ));
        }
        for (i, event) in self.event_clocks.iter().enumerate() {
            if let Some((dist, speed)) = *event {
                if speed > 0. {
                    items.push((
                        Clock::Stage(i),
                        dist,
                        speed,
                        if i == 1 { 240 } else { 250 + i as u32 },
                    ));
                }
            }
        }
        // StageAbility_Elation only creates the neutral event on a positive
        // Punchline change. ActionStateFalse suspends it while PL is zero.
        // Fixed, no-consume Instants are separately requested by the stage.
        if self.points > 0 {
            items.push((
                Clock::Instant,
                self.instant_gauge,
                self.config.globals.instant_speed(),
                300,
            ));
        }
        let &(kind, distance, speed, _) = items
            .iter()
            .min_by(|a, b| (a.1 / a.2).total_cmp(&(b.1 / b.2)).then(a.3.cmp(&b.3)))
            .unwrap();
        let dt = (distance / speed).max(0.);
        if self.av + dt >= 150. - 1e-8 {
            self.av = 150.;
            self.interrupt("Cycle expired");
            return;
        }
        self.av += dt;
        for (clock, distance, rate, _) in items {
            let left = (distance - dt * rate).max(0.);
            match clock {
                Clock::Ally(i) => self.gauge[i] = left,
                Clock::Mem => self.mem.gauge = left,
                Clock::Enemy(i) => self.enemies[i].gauge = left,
                Clock::Stage(i) => self.event_clocks[i] = Some((left, rate)),
                Clock::Instant => self.instant_gauge = left,
            }
        }
        match kind {
            Clock::Ally(i) => self.begin(i, false),
            Clock::Mem => self.mem_turn(),
            Clock::Enemy(i) => self.enemy_turn(i),
            Clock::Stage(i) => {
                self.event_clocks[i] = Some((10000., speed));
                self.stage.clock_event(self, i);
            }
            Clock::Instant => {
                self.instant_gauge = 10000.;
                self.instant(false);
            }
        }
    }
    pub(super) fn enemy_turn(&mut self, i: usize) {
        let t = &mut self.enemies[i];
        t.gauge = 10000.;
        let enemy = t.data.name;
        if t.burn_left > 0 {
            t.burn_left -= 1;
            let burn = t.burned;
            self.subtract(i, burn, H as i32);
            self.settle_kills();
            if self.enemies[i].dead() {
                if self.record {
                    self.note(format!("{enemy} Burn"));
                }
                return;
            }
        }
        let t = &mut self.enemies[i];
        if t.broken() {
            t.toughness = t.data.toughness;
            t.inherited_break = false;
            if self.record {
                self.note(format!("{enemy} recovers"));
            }
        }
        self.enemies[i].turns += 1;
        self.stage.enemy_turn(self, i);
        let t = &mut self.enemies[i];
        t.debuffs[DELAYS] = 0;
        for n in &mut t.debuffs {
            *n = n.saturating_sub(1);
        }
    }
    fn instant(&mut self, extra: bool) {
        let points = if extra { 20 } else { self.points };
        self.stage.on_aha(self);
        let p = f64::from(points);
        let mult = 1. + 5. * p / (p + 240.);
        let mut hits = Vec::with_capacity(10);
        let pins = self
            .config
            .pins
            .instants
            .get(self.instants.len())
            .copied()
            .unwrap_or_default();
        for j in 0..10 {
            let live = self.live_targets();
            if live.is_empty() {
                break;
            }
            let pin = pins.get(j).copied();
            let ally = self.rng.random() < 0.5;
            if pin.map_or(ally, |x| x >= 0) {
                let party = self.party();
                if party.is_empty() {
                    self.interrupt("Team defeated");
                    return;
                }
                let slot = pin.unwrap_or(self.rng.choice(&party) as i32) as usize;
                if !party.contains(&slot) {
                    self.interrupt("Aha ally target unavailable");
                    return;
                }
                self.receive_single(slot, 1., 2.);
                hits.push(slot as i32);
            } else {
                let mut i = self.draw("Aha", &live);
                if let Some(force) = pin {
                    i = index(force);
                    if !live.contains(&i) {
                        self.interrupt("Aha enemy target unavailable");
                        return;
                    }
                    if self.record {
                        *self.log.draws.last_mut().unwrap() = json!(("Aha", i));
                    }
                }
                let t = &self.enemies[i];
                let weightless = t.debuffs[WEIGHTLESS] > 0;
                let defense = t.data.defense * if weightless { 1. - 0.4 } else { 1. };
                let elem = 1. - t.data.res[Quantum as usize]
                    + if weightless && self.config.e[W] >= 4 {
                        0.3
                    } else {
                        0.
                    };
                let vuln = t.vulnerability
                    + if t.debuffs[HOLIDAY] > 0 {
                        self.config.thermae()
                    } else {
                        0.
                    };
                let c = self.defense_constant();
                let damage = self.stage.instant_base() * 3. * mult * elem * t.stance_factor() * c
                    / (c + defense)
                    * (1. + vuln)
                    * t.damage_scale;
                hits.push(code(i));
                if self.record {
                    self.log
                        .packets
                        .push(json!((-1, i, "Aha", false, damage, t.toughness)));
                }
                self.subtract(i, damage, -1);
            }
        }
        if !extra {
            self.points -= points;
        }
        self.settle_kills();
        self.stage.after_aha(self);
        if self.record {
            let names: Vec<_> = hits
                .iter()
                .filter(|&&i| i >= 0)
                .map(|&i| short(i as usize))
                .collect();
            self.note(format!("Aha {points} PL  {}", names.join(" ")));
        }
        self.instants.push(hits);
    }
    pub(super) fn legal(&self) -> Vec<Action> {
        if !self.stop.is_empty() {
            return vec![];
        }
        if self.change_bar || self.stage.foes_finished(self) {
            return vec![WAIT];
        }
        let mut moves = Vec::with_capacity(12);
        if self.mem.prompt {
            for i in ALL {
                if self.ally_hp[i] > 0. {
                    moves.push(Action(Support, R as i32, i as i32));
                }
            }
            if self.mem.present {
                moves.push(Action(Support, R as i32, MEM as i32));
            }
            return moves;
        }
        for i in ALL {
            if self.ally_hp[i] > 0.
                && self.energy[i] + 1e-6 >= self.config.units[i].cap
                && self.stage.can_act(self, i)
            {
                if i == T {
                    for j in ALL {
                        if self.ally_hp[j] > 0. {
                            moves.push(Action(Ult, T as i32, j as i32));
                        }
                    }
                } else {
                    moves.push(Action(Ult, i as i32, i as i32));
                }
            }
        }
        if let Some(a) = self.active.filter(|_| self.inserts.is_empty()) {
            let actor = a as i32;
            let live = self.live_targets();
            if a == R && self.mem.epic > 0 && self.mem.present {
                moves.push(Action(Basic, actor, -1));
            } else {
                for &i in &live {
                    moves.push(Action(Basic, actor, code(i)));
                }
            }
            if self.sp > 0 {
                match a {
                    W => {
                        for &i in &live {
                            moves.push(Action(Skill, actor, code(i)));
                        }
                    }
                    T => {
                        for j in ALL {
                            if self.ally_hp[j] > 0. {
                                moves.push(Action(Skill, actor, j as i32));
                            }
                        }
                    }
                    H if self.nova.semaphore > 0 => {}
                    _ => moves.push(Action(Skill, actor, -1)),
                }
            }
            if self.ally_hp[H] > 0. && (a == H || self.nova.uses > 0) && self.stage.can_act(self, H)
            {
                moves.push(Action(Assist, actor, -1));
            }
        } else {
            moves.push(WAIT);
        }
        moves
    }
    fn wait(&mut self) {
        if self.change_bar {
            self.next_bar();
        } else if self.stage.foes_finished(self) {
            if self.wave == 2 {
                self.victory = true;
                self.interrupt("Victory");
            } else {
                self.inserts.clear();
                self.active = None;
                self.extra = false;
                self.start_wave(2);
                self.inserts.push_back(Insert::Entry);
            }
        } else if let Some(insert) = self.inserts.pop_front() {
            if let Insert::Extra(i) = insert {
                self.begin(i, true);
            } else {
                self.resolve(insert);
                if matches!(insert, Insert::Manual(_))
                    && self.inserts.len() >= 2
                    && matches!(self.inserts[0], Insert::Extra(_))
                    && !matches!(self.inserts[1], Insert::Extra(_))
                {
                    self.inserts.swap(0, 1);
                }
                self.refresh();
                if self.record {
                    if let Insert::Manual(a) = insert {
                        self.note(format!("nova_manual via {}", short(a)));
                    } else {
                        self.note(insert.key());
                    }
                }
            }
        } else {
            self.next_clock();
            self.refresh();
        }
        if self.closing && self.inserts.is_empty() && !self.change_bar {
            self.closing = false;
            self.end_turn(H, false);
            self.refresh();
        }
    }
    /// Callers must check legal() for every supplied command, including waits.
    pub(super) fn step(&mut self, action: Action) {
        if action == WAIT {
            self.wait();
            self.account_boundary();
            return;
        }
        let Action(kind, a, arg) = action;
        let a = a as usize;
        let details = if self.record {
            let prior = self
                .log
                .trace
                .last()
                .map(|row| row["label"].clone())
                .unwrap_or_default();
            let reserved = self.active.map(|i| i as i32).unwrap_or(-1);
            let extra = if self.extra { "himeko_assist" } else { "" };
            let pending = match self.inserts.front() {
                None => String::new(),
                Some(Insert::Extra(_)) => "himeko_assist".into(),
                Some(key) => format!("kit_auto:{}", key.key()),
            };
            Some((prior, reserved, extra, pending))
        } else {
            None
        };
        match kind {
            Ult => self.ultimate(a, arg as usize),
            Support => self.support(arg as usize),
            _ => self.turn(kind, a, arg),
        }
        if let Some((prior, reserved, extra, pending)) = details {
            let row = self.log.trace.last_mut().unwrap();
            row["command"] = json!(action);
            row["prior"] = prior;
            row["reserved"] = json!(reserved);
            row["extra"] = json!(extra);
            row["pending"] = json!(pending);
        }
        self.account_boundary();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn first_punchline_starts_the_neutral_instant_clock() {
        let mut b = Battle::fresh(&Hoolay, Config::default(), 1, false);
        b.wave = 2;
        b.spawn(Hoolay.wave(2)[0]);
        b.enemies[0].gauge = 1e8;
        b.gauge.fill(1e8);
        b.gauge[H] = 10. * b.spd[H];
        b.next_clock();
        assert_eq!(b.av, 10.);
        assert_eq!(b.instant_gauge, 10000.);
        assert!(b.instants.is_empty());
        b.active = None;
        b.gauge[H] = 1e8;
        b.points = 5;
        b.next_clock();
        assert_eq!(b.av, 135.);
        assert_eq!(b.instants.len(), 1);
        assert_eq!(b.points, 0);
        b.next_clock();
        assert_eq!(b.stop, "Cycle expired");
    }
}
