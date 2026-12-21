//! Himeko Nova E0. Separate player inputs, companion damage, automatic
//! inserts and the extra turn returned to an eligible caller.
use super::*;

impl Insert {
    pub(super) fn key(self) -> &'static str {
        match self {
            Self::Entry => "nova_entry",
            Self::Manual(_) => "nova_manual",
            Self::Extra(_) => "himeko_assist",
            Self::Decimation => "nova_decimation",
            Self::Verdict => "nova_verdict",
            Self::Restart => "nova_restart",
        }
    }
}
impl Battle<'_> {
    pub(super) fn press_assist(&mut self, a: usize) {
        if a != H {
            self.nova.uses -= 1;
        }
        self.inserts.push_back(Insert::Manual(a));
        if a != H && (matches!(a, W | R) || self.config.e[H] >= 2) && !self.extra {
            self.inserts.push_back(Insert::Extra(a));
        }
    }
    pub(super) fn nova_skill(&mut self, entry: bool) {
        self.nova.sees = (self.nova.sees + 1).min(3);
        if !entry {
            self.sp -= 1;
        }
        self.nova.uses = self.config.nova_cap();
        self.nova.semaphore = 3;
        self.gain_energy(H, 30., 0.);
    }
    pub(super) fn trigger_nova(&mut self) {
        let n = &self.nova;
        if n.pending
            || !self.stage.can_act(self, H)
            || n.remaining <= 0
            || n.driving
            || n.continuation > 0
            || self.enemies.iter().all(Enemy::dead)
        {
            return;
        }
        let key = match n.protocol {
            Protocol::Decimation if n.dec >= self.config.dec_cost() => Insert::Decimation,
            Protocol::Verdict if n.verdict >= self.config.verdict_cost() => Insert::Verdict,
            _ => return,
        };
        self.nova.pending = true;
        self.inserts.push_back(key);
    }
    pub(super) fn resolve(&mut self, insert: Insert) {
        match insert {
            Insert::Restart => {
                let left = std::mem::take(&mut self.nova.continuation);
                if left > 0 {
                    self.starblazer(left);
                }
                return;
            }
            Insert::Entry => {
                self.nova_skill(true);
                return;
            }
            Insert::Decimation | Insert::Verdict => {
                self.nova.pending = false;
                if self.nova.remaining <= 0 || self.enemies.iter().all(Enemy::dead) {
                    return;
                }
                self.nova.remaining -= 1;
                if insert == Insert::Verdict {
                    self.nova.verdict = (self.nova.verdict - self.config.verdict_cost()).max(0);
                } else {
                    self.nova.dec = (self.nova.dec - self.config.dec_cost()).max(0);
                }
            }
            Insert::Manual(_) => {
                if self.enemies.iter().all(Enemy::dead) {
                    return;
                }
            }
            Insert::Extra(_) => unreachable!(),
        }
        let caller = match insert {
            Insert::Manual(a) => a,
            _ => H,
        };
        match caller {
            W => self.nova.protocol = Protocol::Decimation,
            R => self.nova.protocol = Protocol::Verdict,
            _ => {}
        }
        self.nova.co_drive = true;
        self.nova.auto_dec = insert == Insert::Decimation;
        self.nova.sees = (self.nova.sees + 1).min(3);
        let e = self.config.e[H];
        if e >= 6 {
            self.nova.source = (self.nova.source + 1).min(self.config.nova_source());
        }
        let (area, count, coef) = if caller == H {
            let count = 4 + i32::from(e >= 1);
            if e >= 5 {
                (2.2, count, 0.348)
            } else {
                (2., count, 0.32)
            }
        } else {
            self.gain_energy(caller, 4., 0.);
            if e >= 5 {
                (1.76, 3, 0.264)
            } else {
                (1.6, 3, 0.24)
            }
        };
        let targets = self.live_targets();
        for &i in &targets {
            self.hit(H, i, area, "skill", 10.);
        }
        self.gain_energy(H, 18., 0.);
        for _ in 0..count {
            let i = self.bounce("Starblazer Assist", &targets);
            self.hit(H, i, coef, "skill", 5.);
        }
        self.finish(H, &targets, "skill");
        self.nova.auto_dec = false;
        self.trigger_nova();
    }
    fn pulse(&mut self) {
        let targets = self.live_targets();
        let pool = std::mem::take(&mut self.nova.source);
        let e = self.config.e[H];
        if pool > 1 {
            let coef = if e >= 3 { 0.33 } else { 0.3 } + if pool >= 3 { 0.3 } else { 0. };
            for _ in 0..pool {
                let i = self.bounce("Orbital Annihilation Pulse", &targets);
                self.hit(H, i, coef, "ult", 2.);
            }
        }
        if e >= 6 && pool >= 6 {
            for &i in &targets {
                self.hit(H, i, 1.6, "ult", 0.);
            }
        }
        for i in targets {
            self.hit(H, i, if e >= 3 { 0.22 } else { 0.2 }, "ult", 2.);
        }
    }
    pub(super) fn starblazer(&mut self, mut left: i32) {
        let targets = self.live_targets();
        if targets.is_empty() {
            return;
        }
        self.nova.driving = true;
        let e = self.config.e[H];
        let cap = self.config.nova_source();
        let mut first = true;
        while left > 0 {
            if self.nova.source >= if first { 3 } else { cap } {
                self.pulse();
                if self.enemies.iter().all(Enemy::dead) {
                    break;
                }
            }
            first = false;
            self.nova.source = (self.nova.source + 1 + i32::from(e >= 6)).min(cap);
            for i in self.live_targets() {
                self.hit(H, i, if e >= 3 { 0.352 } else { 0.32 }, "ult", 2.);
            }
            left -= 1;
            if self.enemies.iter().all(Enemy::dead) {
                break;
            }
        }
        let empty = self.enemies.iter().all(Enemy::dead);
        if left == 0 && self.nova.source > 0 && !empty {
            self.pulse();
        }
        // Continue any beams lost to a bar or a wave transition without
        // opening a fresh Ultimate or paying a second Energy cost.
        if left > 0 && self.phase == 1 && empty {
            self.nova.continuation = left;
        }
        for _ in 0..3 {
            let i = self.bounce("Starblazer final", &targets);
            self.hit(H, i, if e >= 3 { 0.88 } else { 0.8 }, "ult", 4.);
        }
        self.finish(H, &targets, "ult");
        self.nova.driving = false;
        self.trigger_nova();
    }
}
