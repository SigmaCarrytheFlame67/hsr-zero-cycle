//! Pearl with Mushy Shroomy's Adventures in the four-Elation party.
use super::*;

#[derive(Clone, Default, Debug)]
pub(super) struct Pearl {
    pub cb: f64,
    turn_cb: f64,
    proc: [bool; 4],
    pub learn: u8,
    pub archetype: Option<usize>,
    pub firewall: Option<usize>,
    saves: u8,
    pub pen: f64,
    pub merry: f64,
    pub elation: f64,
    pub dream: [[u8; 4]; 2],
    fresh: u8,
    due: u8,
}
impl State {
    pub(super) fn setup_pearl(&mut self) {
        if self.eid(PE) >= 1 {
            self.pearl.elation = self.u(PE).rank(1, 2);
            self.pearl.saves = self.u(PE).rank(1, 4) as u8;
        }
        if self.eid(PE) >= 2 {
            self.pearl.merry = self.u(PE).rank(2, 0);
        }
        if self.eid(PE) >= 6 {
            self.pearl.pen = self.u(PE).rank(6, 0);
        }
    }
    fn learn(&mut self, target: usize, charges: f64) {
        self.pearl.learn = charges as u8;
        self.pearl.archetype = Some(target);
        self.pearl.firewall = Some(target);
    }
    pub(super) fn pearl_enter(&mut self) {
        if self.cfg.starter != PE {
            self.learn(self.cfg.starter, self.p(PE, 7, 0));
        }
        self.add_cb(PE, self.p(PE, 7, 1), false);
    }
    pub(super) fn pearl_actions(&self, actions: &mut Vec<Act>) {
        if self.pearl.learn > 0 {
            actions.push(Act::new("eba", PE, -1));
        } else {
            actions.extend(self.t_codes().iter().map(|&t| Act::new("basic", PE, t)));
        }
        if self.sp > 0 {
            actions.push(Act::new("skill", PE, -1));
        }
    }
    pub(super) fn pearl_ult(&mut self, target: usize) {
        if self.u(PE).cavern == 133 {
            self.dream(0, target);
            if self.cb(PE) >= 10. {
                for i in SLOTS {
                    if self.hp[i] > 0. {
                        self.dream(1, i);
                    }
                }
            }
        }
        self.energy[PE] = 0.;
        let adv = 10000. * self.p(PE, 3, 5);
        if self.eid(PE) >= 2 {
            for i in SLOTS {
                if i != PE && i != target && self.hp[i] > 0. {
                    self.adv(i, adv);
                }
            }
        }
        self.adv(target, adv);
        self.add_cb(PE, self.p(PE, 3, 2), false);
        self.learn(target, self.p(PE, 3, 0));
        self.energy(PE, 5., 0.);
        self.follow_on(Act::new("pearl", target, -1));
    }
    pub(super) fn pearl_refund(&mut self, i: usize) {
        if self.pearl.firewall == Some(i) {
            self.pearl.firewall = None;
            self.energy(PE, 0., self.u(PE).t(103, 0));
        }
    }
    fn dream(&mut self, effect: usize, i: usize) {
        self.pearl.dream[effect][i] = 3;
        let bit = 1 << (4 * effect + i);
        if i == self.normal_owner {
            self.pearl.fresh |= bit;
        }
        self.pearl.due &= !bit;
    }
    pub(super) fn pearl_end_turn(&mut self, i: usize) {
        for effect in 0..2 {
            let timer = &mut self.pearl.dream[effect][i];
            let bit = 1 << (4 * effect + i);
            if *timer > 0 && self.pearl.fresh & bit == 0 {
                if *timer == 1 {
                    self.pearl.due |= bit;
                } else {
                    *timer -= 1;
                }
            }
        }
        self.pearl.fresh = 0;
    }
    pub(super) fn expire_dream(&mut self) {
        while self.pearl.due != 0 {
            let k = self.pearl.due.trailing_zeros() as usize;
            self.pearl.due &= !(1 << k);
            let turns = &mut self.pearl.dream[k / 4][k % 4];
            *turns = turns.saturating_sub(1);
        }
    }
    pub(super) fn pearl_turn(&mut self, i: usize) {
        if i == PE {
            self.pearl.turn_cb = 0.;
        }
        let credit = self
            .u(PE)
            .t(102, 0)
            .min(self.u(PE).t(102, 1) - self.pearl.turn_cb);
        if credit > 0. {
            self.pearl.turn_cb += credit;
            self.add_cb(PE, credit, false);
        }
    }
    pub(super) fn pearl_begin_extra(&mut self, i: usize) {
        let mult = if self.eid(PE) >= 2 {
            1. + self.u(PE).rank(2, 1)
        } else {
            1.
        };
        self.add_pl((self.p(PE, 3, 6) * mult) as i32, true, true);
        self.add_cb(i, self.p(PE, 3, 7) * mult, true);
    }
    pub(super) fn pearl_end_extra(&mut self) {
        self.points = (self.points - self.revel.temp_pl).max(0);
        self.revel.temp_unit = None;
        self.revel.temp_cb = 0.;
        self.revel.temp_pl = 0;
    }
    pub(super) fn pearl_bonus(&self) -> f64 {
        let u = self.u(PE);
        let excess = self.live_def(PE) - u.t(101, 0);
        if excess < 0. {
            return 0.;
        }
        u.t(101, 1) + (excess.min(u.t(101, 4)) / u.t(101, 2)).floor() * u.t(101, 3)
    }
    pub(super) fn pearl_protect(&mut self, mut damage: f64, fraction: f64) -> f64 {
        if fraction <= self.p(PE, 4, 0) {
            damage *= 1. - self.p(PE, 4, 3);
        }
        if self.pearl.cb > 0. && damage > 0. {
            let capacity = self.p(PE, 4, 4);
            let pool = self.pearl.cb * capacity;
            let absorbed = pool.min(self.p(PE, 4, 1) * damage);
            self.pearl.cb -= if absorbed >= pool {
                self.pearl.cb
            } else {
                absorbed / capacity
            };
            damage -= absorbed;
        }
        damage
    }
    fn pearl_heal_mult(&self) -> f64 {
        1. + (self.u(PE).healing + self.u(PE).t(101, 5) * self.elation(PE))
    }
    pub(super) fn pearl_revive(&mut self, i: usize) {
        if self.pearl.saves == 0 {
            return;
        }
        self.pearl.saves -= 1;
        let mult = if i == PE {
            self.pearl_heal_mult()
        } else {
            1. + self.u(i).healing
        };
        self.heal(i, self.u(PE).rank(1, 3) * self.max_hp[i] * mult);
    }
    fn pearl_heal(&mut self, ratio: f64, flat: f64) {
        let amount = (self.live_def(PE) * ratio + flat) * self.pearl_heal_mult();
        for i in SLOTS {
            if self.hp[i] > 0. {
                self.heal(i, amount);
            }
        }
        let lowest = SLOTS.filter(|&i| self.hp[i] > 0.).min_by(|&a, &b| {
            (self.hp[a] / self.max_hp[a]).total_cmp(&(self.hp[b] / self.max_hp[b]))
        });
        if let Some(i) = lowest {
            self.heal(i, amount);
        }
    }
    pub(super) fn pearl_elation(&mut self) {
        self.pearl.proc = self.hp.map(|hp| hp > 0.);
        self.energy(PE, 5., 0.);
    }
    pub(super) fn pearl_rider(&mut self, i: usize, targets: &[usize]) -> bool {
        if !self.pearl.proc[i] {
            return false;
        }
        self.pearl.proc[i] = false;
        let mut coef = self.p(PE, 20, 3);
        if self.eid(PE) >= 4 {
            coef *= 1. + self.u(PE).rank(4, 0);
        }
        let mut hit = false;
        for (pos, &t) in targets.iter().enumerate() {
            if targets[..pos].contains(&t) || !self.alive(t) {
                continue;
            }
            hit = true;
            self.hit(i, t, Hit::joy("elation", coef, 0., self.cb(i)));
        }
        hit
    }
    pub(super) fn pearl_act(&mut self, a: Act) {
        if self.moc.is_some() && matches!(a.0, "skill" | "eba") {
            self.on_board(|turn| {
                for j in SLOTS {
                    turn.cleanse(j);
                }
            });
        }
        if a.0 == "skill" {
            self.spend(PE, -1, false);
            self.add_cb(PE, self.p(PE, 2, 0), false);
            self.pearl_heal(self.p(PE, 2, 1), self.p(PE, 2, 2));
            self.energy(PE, 30., 0.);
        } else if a.0 == "basic" {
            self.basic(PE, a.2);
        } else {
            self.spend(PE, 1, false);
            self.energy(PE, 30., 0.);
            let targets = self.live();
            for &t in &targets {
                self.hit(PE, t, Hit::new("basic", self.p(PE, 8, 0), 30.));
            }
            if self.cb(PE) > 0. {
                for &t in &targets {
                    self.hit(PE, t, Hit::joy("basic", self.p(PE, 8, 4), 0., self.cb(PE)));
                }
            }
            let owner = self.pearl.archetype;
            if self.eid(PE) >= 6 {
                for &t in &targets {
                    self.hit(
                        PE,
                        t,
                        Hit {
                            owner,
                            joy: true,
                            ..Hit::new("basic", self.u(PE).rank(6, 1), 0.)
                        },
                    );
                }
            }
            self.pearl_heal(self.p(PE, 8, 1), self.p(PE, 8, 3));
            for &t in &targets {
                self.hit(
                    PE,
                    t,
                    Hit {
                        owner,
                        joy: true,
                        ..Hit::new("basic", self.p(PE, 3, 1), 0.)
                    },
                );
            }
            self.finish(PE, &targets, "basic", false, true);
            self.pearl.learn -= 1;
            if self.pearl.learn == 0 {
                self.pearl.archetype = None;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn generated_keel_and_outgoing_healing_use_the_new_panel() {
        let simulate = |generated, res, healing| {
            let cfg = Config::new(&json!({"team":"silver-wolf","units":[{},{},{},
                {"generated":generated,"healing":healing,"planar_id":"310","res":res}]}))
            .unwrap();
            let mut s = State::new(cfg, 1, false);
            s.hp = [1.; 4];
            s.pearl_heal(0., 100.);
            (s.cfg.keel, s.hp[SW])
        };
        let below = simulate(true, 29.99, 0.);
        let active = simulate(true, 30., 34.56);
        assert!((active.0 - below.0 - 0.1).abs() < 1e-9);
        assert_eq!(active.0, simulate(false, 0., 0.).0);
        assert!(active.1 > below.1);
    }
}
