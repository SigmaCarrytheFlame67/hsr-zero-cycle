//! Playable Aeon ★ Aha. Shared Instant speed is separate from her gauge.
use super::*;

#[derive(Clone, Default, Debug)]
pub(crate) struct Aeon {
    pub wish: i32,
    pub ascend: u8,
    pub threshold: bool,
    pub cd: [u8; 4],
    pub emanator: Option<usize>,
    pub aura: f64,
    pub instant: Option<f64>,
    pub debt: f64,
    pub floor: f64,
    first: bool,
    cooldown: u8,
}

impl State {
    pub(super) fn setup_aeon(&mut self) {
        self.summer.aha.first = true;
        if self.eid(AHA) >= 1 {
            self.summer.aha.wish = self.u(AHA).rank(1, 0) as i32;
        }
        if self.eid(AHA) >= 6 {
            self.summer.aha.floor = self.u(AHA).rank(6, 0);
        }
        self.aha_apply_debt();
    }
    pub(crate) fn faces(&self, i: usize, param: usize) -> f64 {
        self.p(i, 29 + usize::from(self.eid(AHA) >= 2), param)
    }
    pub(crate) fn aha_apply_debt(&mut self) {
        // A new phase preserves a capped fraction rather than a raw HP loss.
        let limit = self.p(AHA, 31, 2).max(self.summer.aha.floor);
        self.summer.aha.debt = self.summer.aha.debt.clamp(self.summer.aha.floor, limit);
        self.boss.hp = self.boss.max * (1. - self.summer.aha.debt);
    }
    fn wish(&mut self, amount: f64) {
        self.summer.aha.wish =
            (self.summer.aha.wish + amount as i32).min(self.p(AHA, 4, 10) as i32);
    }
    pub(crate) fn aha_turn_start(&mut self, i: usize) {
        let a = &mut self.summer.aha;
        if i == AHA {
            a.ascend = a.ascend.saturating_sub(1);
            a.cooldown = a.cooldown.saturating_sub(1);
        } else if a.emanator == Some(i) {
            self.wish(self.p(AHA, 2, 5));
        }
    }
    fn aha_request(&mut self, key: &'static str) {
        if !self.q.abilities.iter().any(|a| a.0 == key) {
            self.q.request(Act::new(key, AHA, -1));
        }
    }
    pub(crate) fn aha_check(&mut self) {
        if self.points >= self.p(AHA, 4, 1) as i32 && !self.summer.aha.threshold {
            self.aha_request("aha_crit");
        }
    }
    pub(super) fn aha_crit(&mut self) {
        self.summer.aha.threshold = true;
        self.wish(self.p(AHA, 4, 2));
        self.summer.aha.cd = [self.p(AHA, 4, 9) as u8; 4];
        self.actor_event(AHA, "Work Wonders with THEM", -1, false);
    }
    pub(super) fn aha_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.spend(AHA, 1, false);
            if let Some(t) = self.target(a.2) {
                self.hit(
                    AHA,
                    t,
                    Hit::joy("basic", self.p(AHA, 1, 0), 10., self.cb(AHA)),
                );
                self.finish(AHA, &[t], "basic", false, true);
            }
        } else {
            if self.u(AHA).lc == 23065 && self.summer.aha.cooldown == 0 {
                self.summer.aha.cooldown = self.u(AHA).cone[2] as u8 + 1;
                self.pl(self.u(AHA).cone[1] as i32);
                self.summer.aha.aura = self.u(AHA).cone[3];
            }
            self.spend(AHA, -1, false);
            self.summer.aha.emanator = Some(a.2 as usize);
            self.aha_request("emanator");
        }
        self.wish(self.p(AHA, 4, 6));
    }
    pub(super) fn aha_emanator(&mut self) {
        self.city_followup(AHA);
        let live = self.live();
        let cb = self.cb(AHA);
        for &t in &live {
            self.hit(AHA, t, Hit::joy("fua", self.p(AHA, 2, 1), 10., cb));
        }
        if let Some(ally) = self.summer.aha.emanator.filter(|&i| self.hp[i] > 0.) {
            for &t in &live {
                self.hit(
                    ally,
                    t,
                    Hit::joy("fua", self.u(AHA).t(101, 0), 0., self.cb(ally)),
                );
            }
        }
        self.spend(AHA, self.u(AHA).t(101, 2) as i32, false);
        self.finish(AHA, &live, "fua", false, true);
        self.actor_event(AHA, "Emanator follow-up", -1, false);
    }
    pub(super) fn aha_elation(&mut self, n: i32) {
        let live = self.live();
        for &t in &live {
            self.hit(
                AHA,
                t,
                Hit::joy("elation", self.p(AHA, 20, 0), 10., n as f64),
            );
        }
        // Include the preceding Elation Skills and direct hit, then close
        // the accumulator before the per-attack callback runs.
        if let Some(total) = self.summer.aha.instant {
            if total > 0. && !live.is_empty() {
                let mut ratio = self.p(AHA, 20, 1);
                if self.eid(AHA) >= 4 {
                    ratio *= 1. + self.u(AHA).rank(4, 1);
                }
                let remaining = self.live();
                let targets = if remaining.is_empty() {
                    &live
                } else {
                    &remaining
                };
                let per_target = ratio * total / targets.len() as f64;
                self.summer.aha.instant = Some(0.);
                for &t in targets {
                    self.apply(t, per_target, 0., false, AHA, false);
                }
            }
        }
        self.finish(AHA, &live, "elation", false, true);
        self.wish(self.p(AHA, 4, 6));
        self.actor_event(AHA, "Elation Skill", -1, false);
    }
    pub(super) fn aha_ult(&mut self) {
        let cost = self.p(AHA, 3, 0) as i32;
        let overflow = (self.summer.aha.wish - cost).max(0);
        self.summer.aha.wish = 0;
        self.summer.aha.ascend = self.p(AHA, 3, 5) as u8;
        self.aha_gauge = (self.aha_gauge - 10000. * self.p(AHA, 3, 4)).max(0.);
        let live = self.live();
        let cb = self.cb(AHA);
        if !live.is_empty() {
            for &t in &live {
                self.hit(AHA, t, Hit::joy("ult", self.p(AHA, 3, 1), 20., cb));
            }
            for _ in 0..self.p(AHA, 3, 2) as i32 {
                let t = self.bounce(&live);
                self.hit(
                    AHA,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy("ult", self.p(AHA, 3, 3), 5., cb)
                    },
                );
            }
            self.finish(AHA, &live, "ult", false, true);
        }
        let wish = self.summer.aha.wish;
        self.summer.aha.wish = wish.max(cost.min(wish + overflow));
        if self.eid(AHA) >= 6 && self.summer.aha.first {
            self.summer.aha.first = false;
            self.pl(self.u(AHA).rank(6, 1) as i32);
            self.aha_gauge = (self.aha_gauge - 10000. * self.u(AHA).rank(6, 2)).max(0.);
        }
    }
}
