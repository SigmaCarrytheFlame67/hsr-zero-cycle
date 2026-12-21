//! Fervor-triggered Cheers! is an inserted ability. A normal Instant can
//! consume a completed Cheers! upgrade and all currently stored Fervor.
use super::*;

#[derive(Clone, Default, Debug)]
pub(crate) struct Aventurine {
    pub fervor: i32,
    pub casts: i32,
    pub a6: i32,
    pub upgraded: bool,
    pub aha_bonus: f64,
    pub speed: u8,
    pub gilded: [u8; 5],
    pub sunlight: [u8; 5],
    cap: i32,
    next: i32,
    last: Option<usize>,
    uptrend: bool,
}
impl State {
    pub(super) fn setup_aventurine(&mut self) {
        self.summer.avent.cap = if self.eid(WAVE) >= 2 {
            self.u(WAVE).rank(2, 0)
        } else {
            self.p(WAVE, 4, 3)
        } as i32;
        self.summer.avent.next = self.p(WAVE, 4, 0) as i32;
    }
    pub(super) fn avent_opening(&mut self) {
        let live = self.live();
        for &t in &live {
            self.hit(WAVE, t, Hit::new("tech", self.p(WAVE, 7, 0), 20.));
        }
        self.finish(WAVE, &live, "tech", false, false);
        self.add_cb(WAVE, self.p(WAVE, 7, 2), false);
        self.fervor(self.p(WAVE, 7, 1));
        self.actor_event(WAVE, "Technique", -10, false);
    }
    fn fervor(&mut self, amount: f64) {
        let step = self.p(WAVE, 4, 0) as i32;
        let end = if self.eid(WAVE) >= 1 {
            self.summer.avent.cap
        } else {
            step
        };
        let a = &mut self.summer.avent;
        a.fervor = (a.fervor + amount as i32).min(a.cap);
        while a.next <= end.min(a.fervor) {
            self.q.request(Act::new("cheers", WAVE, a.next));
            a.next += step;
        }
    }
    pub(super) fn avent_resolve(&mut self) {
        if self.live().is_empty() {
            return;
        }
        self.avent_elation(self.p(WAVE, 4, 4) as i32);
        self.summer.avent.upgraded = true;
    }
    fn avent_party(&mut self, sunlight: bool, turns: u8) {
        for i in 0..=BIRD {
            if i == BIRD && !self.summer.robin.present || i != BIRD && self.hp[i] <= 0. {
                continue;
            }
            let ttl = turns + u8::from(self.normal_owner == i);
            if sunlight {
                self.summer.avent.sunlight[i] = ttl;
            } else {
                self.summer.avent.gilded[i] = ttl;
            }
        }
    }
    pub(super) fn avent_a6(&mut self) {
        if self.summer.avent.a6 >= self.u(WAVE).t(103, 4) as i32 {
            return;
        }
        self.summer.avent.a6 += 1;
        self.avent_party(false, self.u(WAVE).t(103, 2) as u8);
        self.fervor(self.u(WAVE).t(103, 3));
    }
    pub(super) fn avent_ally_attack(&mut self, tag: &str) {
        self.fervor(self.p(WAVE, 4, 6));
        self.pl(self.p(WAVE, 4, 5) as i32);
        if self.summer.aha.ascend > 0 {
            self.fervor(self.faces(WAVE, 2));
            self.pl(self.faces(WAVE, 3) as i32);
            self.add_cb(WAVE, self.u(WAVE).t(102, 1), false);
            self.pl(self.u(WAVE).t(102, 3) as i32);
            let gain = self.u(WAVE).t(102, 2);
            self.summer.avent.aha_bonus += gain;
            self.aha_speed += gain;
        }
        if tag == "fua" {
            self.avent_a6();
        }
    }
    fn avent_attack(&mut self, sid: usize, tag: &'static str, tough: f64) {
        let live = self.live();
        for &t in &live {
            self.hit(WAVE, t, Hit::new(tag, self.p(WAVE, sid, 0), tough));
        }
        let n = self.cb(WAVE);
        if n > 0. {
            for &t in &live {
                self.hit(
                    WAVE,
                    t,
                    Hit::joy("elation", self.p(WAVE, 4, sid - 1), 0., n),
                );
            }
        }
        self.finish(WAVE, &live, tag, sid == 2, n > 0.);
    }
    pub(super) fn avent_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.spend(WAVE, 1, false);
            self.energy(WAVE, 20., 0.);
            if let Some(t) = self.target(a.2) {
                for _ in 0..4 {
                    self.hit(WAVE, t, Hit::new("basic", self.p(WAVE, 1, 0) * 0.25, 2.5));
                }
                self.finish(WAVE, &[t], "basic", false, false);
            }
        } else {
            self.spend(WAVE, -1, false);
            self.energy(WAVE, 30., 0.);
            self.summer.avent.a6 = 0;
            if self.eid(WAVE) >= 4 {
                self.avent_party(true, self.u(WAVE).rank(4, 1) as u8);
            }
            self.avent_attack(2, "skill", 10.);
            self.pl(self.p(WAVE, 2, 1) as i32);
            self.fervor(self.p(WAVE, 2, 2));
        }
    }
    pub(super) fn avent_ult(&mut self) {
        self.pay_ult(WAVE);
        self.avent_attack(3, "ult", 20.);
        self.summer.avent.speed = self.p(WAVE, 3, 4) as u8 + u8::from(self.normal_owner == WAVE);
        self.pl(self.p(WAVE, 3, 2) as i32);
        self.fervor(self.p(WAVE, 3, 1));
    }
    pub(super) fn avent_elation(&mut self, n: i32) {
        // Fervor thresholds can trigger this before the first full Instant.
        self.revel.diviner |= self.u(WAVE).cavern == 130;
        self.elation_cone(WAVE);
        let merry = if self.cfg.buff == Buff::Empire {
            self.pl(10);
            0.20
        } else {
            0.
        };
        let in_instant = self.summer.aha.instant.is_some();
        let a = &self.summer.avent;
        let enhanced = in_instant && a.upgraded
            || self.eid(WAVE) >= 6 && a.casts >= self.u(WAVE).rank(6, 0) as i32;
        let sid = if enhanced { 21 } else { 20 };
        let spent = if enhanced { a.fervor } else { 0 };
        if enhanced && in_instant {
            self.summer.avent.upgraded = false;
            self.summer.avent.fervor = 0;
            self.summer.avent.next = self.p(WAVE, 4, 0) as i32;
        }
        if self.u(WAVE).lc == 23064 && self.summer.avent.last.is_some_and(|old| old != sid) {
            self.summer.avent.uptrend = true;
        }
        self.summer.avent.last = Some(sid);
        self.refresh();
        let live = self.live();
        if !live.is_empty() {
            let tag = if self.summer.aha.ascend > 0 {
                self.city_followup(WAVE);
                "fua"
            } else {
                "elation"
            };
            let shot = |coef, tough| Hit {
                merry,
                limbo: true,
                ..Hit::joy(tag, coef, tough, n as f64)
            };
            let frames = if enhanced { 5 } else { 2 };
            let aoe = shot(
                self.p(WAVE, sid, 0) / frames as f64,
                if enhanced { 20. } else { 10. } / frames as f64,
            );
            self.energy(WAVE, 5., 0.);
            for &t in &live {
                self.hit(WAVE, t, aoe);
            }
            let k = if enhanced { 2 } else { 1 };
            for _ in 0..self.p(WAVE, sid, k) as usize {
                let t = self.bounce(&live);
                self.hit(
                    WAVE,
                    t,
                    shot(
                        self.p(WAVE, sid, k + 1),
                        if enhanced { 5. } else { 10. / 3. },
                    ),
                );
            }
            for _ in 0..spent {
                let t = self.bounce(&live);
                self.hit(WAVE, t, shot(self.p(WAVE, 21, 1), 0.));
            }
            for _ in 1..frames {
                for &t in &live {
                    self.hit(WAVE, t, aoe);
                }
            }
            self.finish(WAVE, &live, tag, false, true);
        }
        self.summer.avent.casts += 1;
        if self.eid(WAVE) >= 2 {
            self.fervor(self.u(WAVE).rank(2, 1));
        }
        self.gear.active = None;
        if self.u(WAVE).lc == 23064 && self.summer.avent.casts % self.u(WAVE).cone[3] as i32 == 0 {
            self.spend(WAVE, 1, false);
        }
        if self.events.is_some() {
            let skill = if enhanced { "All In!" } else { "Cheers!" };
            self.actor_event(
                WAVE,
                &format!("{skill} ({n} PL, {spent} bonus bounces)"),
                -1,
                false,
            );
        }
    }
    pub(super) fn avent_bonus(&self, i: usize) -> f64 {
        let u = self.u(WAVE);
        let mut bonus = u.t(102, 4);
        if i == WAVE {
            bonus += u.t(102, 0);
            let excess = self.spd[WAVE] - u.t(101, 0);
            if excess >= -1e-8 {
                let steps = ((excess.min(u.t(101, 4)) + 1e-8) / u.t(101, 2)).floor();
                bonus += u.t(101, 1) + steps * u.t(101, 3);
            }
            if u.lc == 23064 && self.summer.avent.uptrend {
                bonus += u.cone[2];
            }
        }
        bonus
    }
    pub(super) fn avent_buffs(&self, i: usize) -> (f64, f64) {
        let u = self.u(WAVE);
        let cd = if self.summer.avent.gilded[i] > 0 {
            u.t(103, 1)
        } else {
            0.
        };
        let ignore = if self.summer.avent.sunlight[i] > 0 {
            u.rank(4, 0)
        } else {
            0.
        };
        (cd, ignore)
    }
    pub(super) fn avent_mods(&self, m: &mut Mods, i: usize) {
        let u = self.u(WAVE);
        (m.cd, m.ignore) = self.avent_buffs(i);
        if self.summer.aha.ascend > 0 {
            m.spd = self.faces(WAVE, 1);
        }
        if i == WAVE {
            m.cd += u.t(103, 0);
            if self.summer.avent.speed > 0 {
                m.spd += u.p(3, 3);
            }
            if u.lc == 23064 && self.summer.avent.last.is_some() {
                m.spd += u.cone[1];
            }
            if u.eid >= 1 {
                m.pen += u.rank(1, 0);
            }
            if u.eid >= 6 {
                m.merry = u.rank(6, 1);
            }
        }
    }
}
