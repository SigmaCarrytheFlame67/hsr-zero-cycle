//! Robin • Summeretto. A single memosprite HP fraction survives Max HP
//! changes. Summer Songbirds and Fever countdown have independent gauges.
use super::*;

#[derive(Clone, Copy, Default, Debug)]
pub(super) struct Chord {
    pub turns: u8,
    atk: f64,
    cd: f64,
}

#[derive(Clone, Default, Debug)]
pub(crate) struct Robin {
    pub vibes: f64,
    pub members: u8,
    pub tally: f64,
    pub fever: bool,
    pub present: bool,
    pub fraction: f64,
    pub gauge: f64,
    pub timer: f64,
    pub speed: f64,
    native: f64,
    pub guests: [u8; 4],
    pub melody: u8,
    pub intro: [u8; 4],
    pub(super) chord: [Chord; 5],
    pub spent: bool,
    pub sustained: u8,
    pub e2_used: u8,
    groove: i32,
    cap: f64,
    attacks: u8,
    paid: bool,
    queued: bool,
    deliverer: bool,
}

impl State {
    pub(super) fn setup_robin(&mut self) {
        self.summer.robin.cap = self.p(ROBIN, 4, 4)
            + if self.eid(ROBIN) >= 2 {
                self.u(ROBIN).rank(2, 0)
            } else {
                0.
            };
    }
    pub(super) fn robin_entry(&mut self) {
        if self.u(ROBIN).lc == 23063 {
            self.summer.robin.melody = self.u(ROBIN).cone[3] as u8;
        }
        if self.cfg.tech[ROBIN] {
            self.summer.robin.intro = [2; 4];
            self.grant(ROBIN, self.p(ROBIN, 7, 0), false);
        }
    }
    fn bird_max(&self) -> f64 {
        self.max_hp[ROBIN] * self.p(ROBIN, 4, 0)
    }
    fn chord(&mut self, source: usize) {
        self.summer.robin.chord[source] = Chord::default();
        let atk = if source == BIRD {
            self.live_atk(ROBIN) - self.summer.robin.chord[ROBIN].atk
        } else {
            self.live_atk(source)
        };
        let mut c = Chord::default();
        let u = self.u(ROBIN);
        let vibes = self.summer.robin.vibes;
        if atk > self.live_atk(ROBIN) {
            c.atk = (u.t(101, 0) + u.t(101, 1) * vibes) * self.max_hp[ROBIN];
        } else {
            c.cd = u.t(101, 2) + u.t(101, 3) * vibes;
        }
        c.turns = u.t(101, 4) as u8 + u8::from(source == self.normal_owner);
        self.summer.robin.chord[source] = c;
    }
    fn groove(&mut self) {
        let r = &mut self.summer.robin;
        if r.groove > 0 && !r.spent {
            r.groove -= 1;
            r.spent = true;
            self.energy(ROBIN, 0., self.u(ROBIN).t(102, 1));
        }
    }
    fn grant(&mut self, source: usize, mut amount: f64, ability: bool) {
        self.groove();
        if self.eid(ROBIN) >= 2 && ability && self.summer.robin.e2_used & (1 << source) == 0 {
            self.summer.robin.e2_used |= 1 << source;
            amount += self.u(ROBIN).rank(2, 1);
        }
        self.summer.robin.vibes = (self.summer.robin.vibes + amount).min(self.summer.robin.cap);
        self.chord(source);
        self.audition();
    }
    pub(super) fn robin_wave(&mut self) {
        self.summer.robin.queued = false;
        if !self.summer.robin.fever {
            self.audition();
        }
    }
    fn audition(&mut self) {
        if !self.summer.robin.present {
            return;
        }
        if self.summer.robin.vibes >= self.p(ROBIN, 4, 5) {
            self.summer.robin.members = self.summer.robin.members.max(2);
        }
        if self.summer.robin.vibes >= self.p(ROBIN, 4, 6) && self.summer.robin.members < 3 {
            self.summer.robin.members = 3;
            self.summer.robin.queued = true;
            self.q.request(Act::new("fever", ROBIN, -1));
        }
        if self.summer.robin.fever && self.eid(ROBIN) >= 4 {
            let bonus =
                self.u(ROBIN).rank(4, 1) + self.summer.robin.vibes * self.u(ROBIN).rank(4, 2);
            self.summer.robin.speed = self.summer.robin.native * (1. + bonus);
        }
    }
    fn begin(&mut self, i: usize, memo: bool) {
        if self.summer.robin.attacks & (1 << i) != 0 {
            return;
        }
        self.summer.robin.attacks |= 1 << i;
        let source = if memo { BIRD } else { i };
        let n = 1.
            + if self.summer.robin.guests[i] > 0 {
                self.p(ROBIN, 3, 1)
            } else {
                0.
            };
        self.grant(source, n, true);
    }
    pub(crate) fn bird_attack_start(&mut self, i: usize, memo: bool) {
        if self.summer.robin.attacks == 0 {
            self.begin(i, memo);
        }
    }
    pub(super) fn bird_attack_end(&mut self, i: usize, memo: bool) {
        self.begin(i, memo);
        self.summer.robin.attacks &= !(1 << i);
    }
    pub(super) fn robin_fever(&mut self) {
        if !self.summer.robin.queued || self.summer.robin.members != 3 {
            return;
        }
        self.summer.robin.queued = false;
        self.summer.robin.fever = true;
        if let Some(turn) = self.active.filter(|t| t.i == ROBIN) {
            self.end_turn(turn);
            self.active = None;
        }
        self.summer.robin.speed = self.summer.robin.native;
        self.summer.robin.gauge = 10000.;
        self.summer.robin.timer = 10000.;
        if self.eid(ROBIN) >= 4 {
            self.grant(ROBIN, self.u(ROBIN).rank(4, 0), false);
        }
        if self.eid(ROBIN) >= 6 && !self.summer.robin.paid {
            self.summer.robin.paid = true;
            self.energy(ROBIN, 0., self.u(ROBIN).rank(6, 1));
        }
        self.actor_event(ROBIN, "Fever starts", -1, false);
    }
    fn retire_birds(&mut self) {
        let r = &mut self.summer.robin;
        if !r.present {
            return;
        }
        r.fever = false;
        r.queued = false;
        r.tally = 0.;
        r.members = 0;
        r.present = false;
        r.fraction = 0.;
        self.summer_tick(BIRD, true);
        self.energy[ROBIN] = self.energy[ROBIN].min(self.u(ROBIN).max_energy);
        self.adv(ROBIN, 10000. * self.p(ROBIN, 46, 0));
    }
    pub(crate) fn hit_birds(&mut self, raw: f64) {
        if !self.summer.robin.present {
            return;
        }
        self.energy(ROBIN, 10., 0.);
        let damage = raw * 1100. / (1100. + self.live_def(ROBIN));
        self.bird_damage(damage);
    }
    pub(crate) fn bird_damage(&mut self, damage: f64) {
        let total = self.bird_max();
        let loss = damage.min(self.summer.robin.fraction * total);
        self.summer.robin.fraction = (self.summer.robin.fraction - loss / total).max(0.);
        if self.summer.robin.fraction < 1e-12 {
            self.retire_birds();
        }
    }
    pub(crate) fn bird_turn(&mut self, countdown: bool) {
        self.summer_new_turn();
        if countdown {
            self.summer.robin.timer = 10000.;
            if self.eid(ROBIN) >= 6 {
                self.energy(ROBIN, 0., self.u(ROBIN).rank(6, 1));
            }
            let loss = self
                .p(ROBIN, 43, 5)
                .max(self.summer.robin.vibes * self.p(ROBIN, 43, 9));
            self.summer.robin.vibes = (self.summer.robin.vibes - loss).max(0.);
            if self.summer.robin.vibes == 0. {
                self.retire_birds();
            } else {
                self.audition();
            }
            self.event("Summer Songbirds", "Fever countdown", "", false);
            return;
        }
        self.summer.robin.gauge = 10000.;
        let live = self.live();
        if live.is_empty() {
            return;
        }
        self.begin(ROBIN, true);
        let coef = self.p(ROBIN, 41, 1)
            * (1.
                + if self.eid(ROBIN) >= 6 {
                    self.u(ROBIN).rank(6, 0)
                } else {
                    0.
                });
        self.energy(ROBIN, 20., 0.);
        for &t in &live {
            let flat = self.bird_max() * coef;
            self.hit(
                ROBIN,
                t,
                Hit {
                    flat: Some(flat),
                    memo: true,
                    ..Hit::new("summon", 0., 10.)
                },
            );
        }
        if self.eid(ROBIN) >= 1 && self.summer.robin.tally > 0. {
            let hp = |t: usize| self.enemy_hp(t);
            if let Some(t) = self
                .live()
                .into_iter()
                .reduce(|a, b| if hp(b) > hp(a) { b } else { a })
            {
                let amount = self.summer.robin.tally
                    * (self.u(ROBIN).rank(1, 0)
                        + self.u(ROBIN).rank(1, 1) * self.summer.robin.vibes);
                self.hit(
                    ROBIN,
                    t,
                    Hit {
                        flat_true: Some(amount),
                        memo: true,
                        ..Hit::new("summon", 0., 0.)
                    },
                );
                self.summer.robin.tally *= 1. - self.u(ROBIN).rank(1, 3);
            }
        }
        self.finish(ROBIN, &live, "summon", false, false);
        self.summer_tick(BIRD, false);
        self.event("Summer Songbirds", "Chirrup Quartet", "", false);
    }
    pub(super) fn robin_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.basic(ROBIN, a.2);
        } else {
            self.spend(ROBIN, -1, false);
            self.energy(ROBIN, 30., 0.);
            if !self.summer.robin.present {
                self.summer.robin.members = 1;
                self.summer.robin.present = true;
                if self.u(ROBIN).lc == 20021 && !self.gear.birds {
                    self.gear.birds = true;
                    self.spend(ROBIN, self.u(ROBIN).cone[0] as i32, false);
                    self.energy(ROBIN, self.u(ROBIN).cone[1], 0.);
                }
                self.summer.robin.fraction = 1.;
                self.summer.robin.native = self.p(ROBIN, 4, 1) * self.spd[ROBIN];
                self.energy(ROBIN, self.p(ROBIN, 45, 0), 0.);
                self.audition();
            } else {
                self.grant(ROBIN, self.p(ROBIN, 2, 1), true);
                let heal = self.bird_max() * self.p(ROBIN, 2, 0) * (1. + self.u(ROBIN).healing);
                self.summer.robin.fraction =
                    (self.summer.robin.fraction + heal / self.bird_max()).min(1.);
                if self.summer.robin.sustained & (1 << ROBIN) == 0 {
                    self.summer.robin.sustained |= 1 << ROBIN;
                    self.grant(ROBIN, 1., true);
                }
            }
        }
        if self.u(ROBIN).cavern == 127 {
            self.summer.robin.deliverer = self.summer.robin.present;
        }
    }
    pub(super) fn robin_ult(&mut self, j: usize) {
        self.energy[ROBIN] = (self.energy[ROBIN] - self.u(ROBIN).max_energy).max(0.);
        self.adv(j, 10000. * self.p(ROBIN, 3, 0));
        self.summer.robin.guests[j] = 2;
        self.energy(j, 0., self.p(ROBIN, 3, 2) * self.u(j).max_energy);
        self.energy(ROBIN, 5., 0.);
        if self.u(ROBIN).lc == 23063 {
            self.spend(ROBIN, 1, false);
        }
    }
    pub(crate) fn bird_delta(&self, m: &mut Mods) {
        let r = &self.summer.robin;
        let (memo, unit) = (self.avent_buffs(BIRD), self.avent_buffs(ROBIN));
        if self.u(ROBIN).lc == 21057 {
            m.cd += self.u(ROBIN).cone[1];
        }
        m.cd += self.dream.crit_damage(BIRD) - self.dream.crit_damage(ROBIN);
        m.cd += (memo.0 - unit.0) + (r.chord[BIRD].cd - r.chord[ROBIN].cd);
        m.ignore += memo.1 - unit.1;
        m.flat_atk += r.chord[BIRD].atk - r.chord[ROBIN].atk;
    }
    pub(super) fn robin_mods(&self, m: &mut Mods, i: usize) {
        let r = &self.summer.robin;
        let u = self.u(ROBIN);
        m.cd += r.chord[i].cd;
        m.flat_atk += r.chord[i].atk;
        if r.melody > 0 {
            m.spd += u.cone[2];
        }
        if r.intro[i] > 0 {
            m.dmg += u.p(7, 1);
        }
        if r.deliverer {
            m.dmg += 0.15;
            if i == ROBIN {
                m.hp = 0.24;
            }
        }
        if u.eid >= 2 {
            m.pen += u.rank(2, 2);
        }
        if r.members > 0 {
            m.vuln += u.p(43, r.members as usize + 1);
        }
        if r.fever {
            m.ignore += u.p(4, 7) + u.p(4, 8) * r.vibes;
            if i == ROBIN {
                m.dmg += u.p(43, 0) + u.p(43, 1) * r.vibes;
            }
        }
        if i == ROBIN {
            m.crit += u.t(103, 0);
        }
    }
}
