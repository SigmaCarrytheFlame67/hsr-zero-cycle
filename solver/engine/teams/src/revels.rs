//! Instant clock, Elation damage stats, Certified Banger layers and Yao Guang.
use super::*;

#[derive(Clone, Default, Debug)]
pub(super) struct Revels {
    pub fortune: u8,
    pub zone: u8,
    pub diviner: bool,
    pub woe: u8,
    pub respen: [u8; 4],
    pub yao_instant: bool,
    pub mushy: [u8; 4],
    pub layers: [Vec<(f64, u8)>; 4],
    pub echo: Option<usize>,
    pub temp_cb: f64,
    pub temp_unit: Option<usize>,
    pub temp_pl: i32,
}
impl State {
    pub(super) fn setup_revels(&mut self) {
        self.revel.fortune = self.u(YG).cone[3] as u8;
    }
    pub(super) fn cb(&self, i: usize) -> f64 {
        let base = if self.sw() && i == PE {
            self.pearl.cb
        } else {
            self.revel.layers[i].iter().map(|v| v.0).sum()
        };
        base + if self.revel.temp_unit == Some(i) {
            self.revel.temp_cb
        } else {
            0.
        }
    }
    pub(super) fn add_cb(&mut self, i: usize, n: f64, temp: bool) {
        if n <= 0. {
            return;
        }
        if temp {
            self.revel.temp_unit = Some(i);
            self.revel.temp_cb += n;
        } else if self.sw() && i == PE {
            self.pearl.cb = (self.pearl.cb + n).min(self.p(PE, 4, 2));
        } else {
            let turns = if self.sw() && i == YG || self.wave() && i == WAVE {
                3
            } else {
                2
            };
            self.revel.layers[i].push((n, turns + u8::from(self.normal_owner == i)));
        }
    }
    pub(super) fn end_revels(&mut self, i: usize) {
        for (_, d) in &mut self.revel.layers[i] {
            *d = d.saturating_sub(1);
            if *d == 0 {
                self.revel.echo = Some(i);
            }
        }
        self.pearl_end_turn(i);
        self.revel.respen[i] = self.revel.respen[i].saturating_sub(1);
        if i == YG {
            self.revel.fortune = self.revel.fortune.saturating_sub(1);
        }
    }
    pub(super) fn expire_echo(&mut self) {
        self.expire_dream();
        if let Some(i) = self.revel.echo.take() {
            self.revel.layers[i].retain(|v| v.1 > 0);
        }
    }
    pub(super) fn mushy_bonus(&self) -> f64 {
        [SPARX, PE]
            .into_iter()
            .filter(|&i| self.revel.mushy[i] > 0)
            .map(|i| self.u(i).cone[1])
            .sum()
    }
    fn own_elation(&self, i: usize) -> f64 {
        let u = self.u(i);
        let mut value = u.elation;
        if self.revel.zone > 0 && self.eid(YG) >= 2 {
            value += self.u(YG).rank(2, 0);
        }
        if u.planar == 325 {
            value += 0.08;
        }
        value += match i {
            SW => self.sw_bonus(),
            SPARX => self.sparx_bonus(),
            YG if self.spd[YG] >= 120. => 0.30 + (self.spd[YG] - 120.).floor().min(200.) * 0.01,
            PE => self.pearl_bonus(),
            _ => 0.,
        };
        value += self.pearl.elation;
        if self.revel.diviner && self.cfg.diviner {
            value += 0.10;
        }
        if self.cfg.buff == Buff::Magic {
            value += 0.60;
        }
        if self.pearl.dream[0][i] > 0 {
            value += 0.16;
        }
        value
    }
    pub(super) fn elation(&self, i: usize) -> f64 {
        if self.wave() {
            return self.summer_elation(i);
        }
        self.own_elation(i)
            + if self.revel.zone > 0 {
                self.p(YG, 2, 1) * self.own_elation(YG)
            } else {
                0.
            }
    }
    pub(super) fn zone(&mut self, turns: u8) {
        self.revel.zone = turns;
        if self.eid(YG) >= 2 {
            self.refresh();
        }
    }
    pub(super) fn yao_ult(&mut self) {
        self.pay_ult(YG);
        self.revel.respen = [self.p(YG, 3, 2) as u8; 4];
        self.pl(5);
        self.follow_on(Act::new(
            "instant",
            YG,
            if self.eid(YG) >= 1 { 40 } else { 20 },
        ));
    }
    pub(super) fn yao_act(&mut self, a: Act) {
        if a.0 == "skill" {
            self.spend(YG, -1, false);
            self.zone(self.p(YG, 2, 0) as u8);
            self.energy(YG, 30., 0.);
            self.pl(3);
        } else {
            self.spend(YG, 1, false);
            self.energy(YG, 30., 0.);
            self.pl(3);
            let group = self.blast(a.2);
            for _ in 0..4 {
                for (k, &t) in group.iter().enumerate() {
                    let side = usize::from(k > 0);
                    self.hit(
                        YG,
                        t,
                        Hit::new(
                            "basic",
                            self.p(YG, 1, side) / 4.,
                            if k == 0 { 2.5 } else { 1.25 },
                        ),
                    );
                }
            }
            self.finish(YG, &group, "basic", false, false);
        }
    }
    fn yao_elation(&mut self, n: f64) {
        self.revel.woe = self.p(YG, 20, 3) as u8;
        self.moc_debuff(YG, self.revel.woe);
        let group = self.live();
        if !group.is_empty() {
            let mult = if self.eid(YG) >= 6 {
                1. + self.u(YG).rank(6, 1)
            } else {
                1.
            };
            for &t in &group {
                self.hit(YG, t, Hit::joy("elation", self.p(YG, 20, 1) * mult, 20., n));
            }
            for _ in 0..self.p(YG, 20, 4) as usize {
                let t = self.bounce(&group);
                self.hit(
                    YG,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy("elation", self.p(YG, 20, 5) * mult, 5., n)
                    },
                );
            }
            self.finish(YG, &group, "elation", false, true);
        }
        self.spend(YG, 1, false);
        self.energy(YG, 5., 0.);
    }
    pub(super) fn instant(&mut self, fixed: i32) {
        if self.is_nova() {
            self.neutral_instant();
            return;
        }
        if self.wave() {
            self.summer_instant(fixed);
            return;
        }
        let n = if fixed == 0 {
            self.aha_gauge = 10000.;
            std::mem::take(&mut self.points)
        } else {
            fixed
        };
        self.moc_instant_start();
        self.revel.yao_instant = fixed > 0 && self.eid(YG) >= 4;
        if self.events.is_some() {
            let source = if fixed > 0 { "Yao Guang" } else { "Natural" };
            self.event("Aha", &format!("{source} Instant ({n} PL)"), "", false);
        }
        for i in [PE, YG, SPARX, SW] {
            self.revel.diviner |= self.u(i).cavern == 130;
            if i == PE || i == SPARX {
                self.revel.mushy[i] = self.u(i).cone[2] as u8;
                self.moc_debuff(i, self.revel.mushy[i]);
            }
            let merry = if self.cfg.buff == Buff::Empire && i == 0 {
                self.pl(10);
                0.20
            } else {
                0.
            };
            match i {
                PE => self.pearl_elation(),
                YG => self.yao_elation(n as f64),
                SPARX => self.sparx_elation(n as f64, merry),
                SW => self.sw_elation(n as f64, merry),
                _ => unreachable!(),
            }
            self.actor_event(i, "Elation Skill", -1, false);
            if i != SW {
                self.continue_instant();
            }
        }
        self.revel.yao_instant = false;
        for i in SLOTS {
            self.add_cb(i, n as f64, false);
        }
        self.pl(4);
        self.sparx_payout();
        self.moc_instant_end();
        self.event("Aha", "Instant payout", "", false);
    }
}
