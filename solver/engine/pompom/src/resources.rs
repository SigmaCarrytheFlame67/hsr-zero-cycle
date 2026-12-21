use super::*;

impl Sim<'_> {
    pub(super) fn speed(&self, i: usize) -> f64 {
        let x = self.unit(i);
        let haste = if self.zone > 0 && self.unit(Y).e >= 2 {
            self.unit(Y).rank[2][1] * x.base_spd
        } else {
            0.
        };
        let stage = self
            .board()
            .map_or(0., |b| x.base_spd * b.ally_speed_ratio(i));
        (x.panel_spd + self.c.king(12.) + haste + stage).max(1.)
    }

    pub(super) fn instant_speed(&self) -> f64 {
        let mut s = ALL.map(|i| self.speed(i));
        s.sort_by(|a, b| b.total_cmp(a));
        self.unit(A).base_spd.max(80.)
            + sum(s
                .into_iter()
                .zip([0.2, 0.1, 0.05, 0.025])
                .map(|(x, w)| x * w))
    }

    pub(super) fn advance(&mut self, i: usize, amount: f64) {
        let old = self.gauge[i];
        self.gauge[i] = (old - amount).max(0.);
        if old > 1e-9 && self.gauge[i] <= 1e-9 {
            self.zero_tick += 1;
            self.zero_at[i] = self.zero_tick;
        }
    }

    pub(super) fn cb(&self, i: usize) -> f64 {
        let base = if i == P {
            self.pearl_cb
        } else {
            sum(self.layers[i].iter().map(|&(a, _)| a))
        };
        base + if i == self.temp_unit {
            self.temp_cb
        } else {
            0.
        }
    }
    pub(super) fn pearl_limit(&self) -> f64 {
        let p = self.unit(P);
        if self.ascend > 0 {
            p.faces[0]
        } else {
            p.skills.talent[2]
        }
    }
    fn layer(&mut self, i: usize, n: f64) {
        let turns = if i == Y || i == E && self.unit(E).e >= 6 {
            3
        } else {
            2
        };
        self.layers[i].push((n, turns + i32::from(i == self.normal)));
    }

    // Evanescia's trace intercepts a share from all three other participants,
    // including Aeon ★ Aha. Conversion of Energy back to CB is one-way here.
    pub(super) fn credit(&mut self, i: usize, mut n: f64, temp: bool, couple: bool) {
        if n <= 0. {
            return;
        }
        if i != E && couple {
            let share = n * 0.5;
            n -= share;
            if self.tracing() {
                self.detail("transfers", json!({"from":i,"share":share,"extra":if self.unit(E).e>=2 {share*0.5} else {0.}}));
            }
            self.gain_cb(E, share);
            if self.unit(E).e >= 2 {
                self.gain_cb(E, share * 0.5)
            }
        }
        if temp {
            self.temp_unit = i;
            self.temp_cb += n
        } else if i == P {
            self.pearl_cb = (self.pearl_cb + n).min(self.pearl_limit())
        } else {
            self.layer(i, n)
        }
        if i == E {
            if self.ascend > 0 {
                self.party += n;
                if self.party >= 480. {
                    if self.tracing() {
                        self.detail("enhancements", json!({"before":self.party-n,"gain":n,"after":self.party%480.,"already_ready":self.boost}));
                    }
                    self.party %= 480.;
                    self.boost = true
                }
            }
            if couple {
                self.energy_gain(E, n.min(100.), 0., false)
            }
        }
    }
    pub(super) fn gain_cb(&mut self, i: usize, n: f64) {
        self.credit(i, n, false, true)
    }
    pub(super) fn recycle(&mut self, i: usize, loss: f64) {
        if i != E && loss > 0. {
            self.gain_cb(E, loss * 0.5);
            if self.unit(E).e >= 2 {
                self.gain_cb(E, loss * 0.5)
            }
        }
    }
    pub(super) fn expire_echo(&mut self) {
        let i = self.echo;
        self.echo = NONE;
        if i == NONE {
            return;
        }
        let old = std::mem::take(&mut self.layers[i]);
        for (amt, d) in old {
            if d > 0 {
                self.layers[i].push((amt, d))
            } else {
                self.recycle(i, amt)
            }
        }
        self.resolve();
    }

    pub(super) fn energy_gain(&mut self, i: usize, base: f64, fixed: f64, couple: bool) {
        if i == A {
            return;
        }
        let u = self.unit(i);
        let err = u.err
            + if i == self.c.fortune && self.fortune > 0 {
                u.cone.values[4]
            } else {
                0.
            }
            + self.board().map_or(0., |b| b.ally_err_bonus(i));
        let gain = base * err + fixed;
        let (previous, fox, bank) = (self.energy[i], self.fox, self.overflow);
        if i == E && gain > 0. {
            let actual = (u.max_en - self.energy[i]).max(0.).min(gain);
            self.energy[i] += actual;
            if self.ascend > 0 {
                self.overflow = (self.overflow + gain - actual).min(u.faces[2])
            }
            self.fox += actual.min(240.);
            self.resolve();
            if couple {
                self.credit(i, actual, false, false)
            }
        } else {
            self.energy[i] = (self.energy[i] + gain).clamp(0., u.max_en)
        }
        if self.tracing() && gain != 0. {
            let source = if !couple && base > 0. {
                "CB conversion"
            } else if !couple {
                "Overflow refund"
            } else if base > 0. {
                "Base"
            } else {
                "Fixed"
            };
            self.detail(
                "energy",
                json!({"actor":i,"source":source,"base":base,"err":err,"fixed":fixed,
                "before":previous,"after":self.energy[i],"gained":self.energy[i]-previous,
                "fox":self.fox-fox,"stored":self.overflow-bank}),
            );
        }
    }
    pub(super) fn gain(&mut self, i: usize, base: f64) {
        self.energy_gain(i, base, 0., true)
    }
    pub(super) fn fixed(&mut self, i: usize, n: f64) {
        self.energy_gain(i, 0., n, true)
    }

    pub(super) fn charge(&mut self, n: i32, at_end: bool) {
        if self.moc.is_some() {
            return;
        }
        self.pommy += n;
        if self.pommy >= 80 && !self.pommy_pending {
            self.pommy_pending = true;
            if at_end {
                self.follow_on(Insert::Pommy)
            } else {
                self.q.enqueue(Insert::Pommy)
            }
        }
    }
    pub(super) fn points(&mut self, n: i32, charge: bool) {
        if n <= 0 {
            return;
        }
        self.pl += n;
        self.total_pl += n;
        if charge {
            self.charge(n, false)
        }
        if self.pl >= 40 && !self.threshold && !self.q.abilities.contains(&Ability::Crit) {
            if self.can_act(A) {
                self.q.request(Ability::Crit)
            } else if let Some(m) = &mut self.moc {
                m.crit_retry = true
            }
        }
    }
    pub(super) fn punchline(&mut self, n: i32) {
        self.points(n, true)
    }
    pub(super) fn skill_point(&mut self, n: i32) {
        self.sp = (self.sp + n).clamp(0, 5)
    }
    pub(super) fn wish(&mut self, n: i32) {
        self.wish = (self.wish + n).min(10)
    }

    pub(super) fn heal(&mut self, i: usize, source: usize, mut amount: f64) {
        if source != NONE {
            let u = self.unit(source);
            let heal = u.heal
                + if source == P {
                    u.trace[0][5] * self.elation(P)
                } else {
                    0.
                };
            amount *= 1. + heal;
        }
        let cap = self.unit(i).hp * self.board().map_or(1., |b| b.ally_hp_limit(i));
        self.health[i] = (self.health[i] + amount).min(cap);
        if self.health[i] > 1. {
            self.revive[i] = -1
        }
        if source != NONE && source != A && i == A && !self.heal_used {
            self.heal_used = true;
            self.wish(1)
        }
    }
    pub(super) fn pearl_heal(&mut self, ratio: f64, flat: f64, cleanse: bool) {
        if cleanse && self.moc.is_some() {
            self.on_board(|t| {
                for i in ALL {
                    t.cleanse(i);
                }
            });
        }
        let amount = self.defense(P) * ratio + flat;
        for i in ALL {
            if self.health[i] > 0. {
                self.heal(i, P, amount)
            }
        }
        if cleanse {
            let low = ALL
                .into_iter()
                .min_by(|&i, &j| {
                    (self.health[i] / self.unit(i).hp)
                        .total_cmp(&(self.health[j] / self.unit(j).hp))
                })
                .unwrap();
            self.heal(low, P, amount);
        }
    }
    pub(super) fn enemy_hit(&mut self, i: usize, raw: f64) {
        self.receive_damage(i, raw * (1100. / (1100. + self.unit(i).def)))
    }
    pub(super) fn receive_damage(&mut self, i: usize, mut dmg: f64) {
        if self.wiped || self.cleared {
            return;
        }
        let p = self.unit(P);
        let b = &p.skills.talent;
        if self.health[i] / self.unit(i).hp <= b[0] {
            dmg *= 1. - b[3]
        }
        if self.pearl_cb > 0. {
            let pool = self.pearl_cb * b[4];
            let block = pool.min(dmg * b[1]);
            let loss = if block >= pool {
                self.pearl_cb
            } else {
                block / b[4]
            };
            self.pearl_cb -= loss;
            self.recycle(P, loss);
            dmg -= block;
        }
        self.health[i] = (self.health[i] - dmg).max(0.);
        if self.health[i] <= 0. && self.saves > 0 {
            self.saves -= 1;
            self.heal(i, i, p.rank[1][3] * self.unit(i).hp)
        }
        if self.health[i] <= 0. && self.c.castorice && (!self.revive_used || self.revive_group) {
            self.revive_used = true;
            self.revive_group = true;
            self.revive[i] = 1;
            self.health[i] = 1.;
        }
        if self.health[i] <= 0. {
            self.wiped = true
        }
    }
    pub(super) fn dream_grant(&mut self, k: usize, i: usize) {
        self.dream[k][i] = 3;
        let bit = 1 << (k * 4 + i);
        if self.normal == i {
            self.fresh |= bit
        }
        self.due &= !bit;
    }
    pub(super) fn expire_dream(&mut self) {
        if self.due == 0 {
            return;
        }
        for j in 0..8 {
            if self.due & (1 << j) != 0 {
                self.dream[j / 4][j % 4] = 0
            }
        }
        self.due = 0;
    }

    pub(super) fn start_turn(&mut self, i: usize, extra: bool) {
        if self.moc.is_some() {
            self.on_board(|t| t.on_player_turn_start(i, extra));
            self.resolve();
        }
        if extra {
            let p = self.unit(P);
            self.retained = if self.ascend > 0 {
                (p.faces[1], p.faces[2])
            } else {
                (0., 0.)
            };
            let mult = if p.e >= 2 { 1. + p.rank[2][1] } else { 1. };
            let n = (p.skills.ult[6] * mult) as i32;
            self.punchline(n);
            self.temp_pl += n;
            self.credit(i, p.skills.ult[7] * mult, true, true);
            return;
        }
        self.normal = i;
        if self.revive[i] == 0 {
            self.wiped = true;
            self.health[i] = 0.;
            return;
        }
        if self.revive[i] > 0 {
            self.revive[i] -= 1
        }
        if i == Y {
            self.zone = (self.zone - 1).max(0)
        }
        if i == A {
            if self.ascend > 0 {
                self.ascend -= 1;
                if self.ascend == 0 && self.pearl_cb > self.pearl_limit() {
                    let loss = self.pearl_cb - self.pearl_limit();
                    self.pearl_cb -= loss;
                    self.recycle(P, loss);
                }
            }
            self.echo_cd = (self.echo_cd - 1).max(0);
        } else if i == self.emanator {
            self.wish(1)
        }
        self.gauge[i] = 0.;
        self.zero_at[i] = 0;
        if i == P {
            self.turn_cb = 0.
        }
        let grant = (50. - self.turn_cb).min(5.);
        if grant > 0. {
            self.turn_cb += grant;
            self.gain_cb(P, grant)
        }
    }

    pub(super) fn end_turn(&mut self, i: usize, extra: bool) {
        if self.moc.is_some() {
            self.on_board(|t| t.on_player_turn_end(i, extra));
        }
        if extra {
            if i == self.temp_unit {
                let (cb, pl) = self.retained;
                self.pl =
                    (self.pl - (self.temp_pl as f64 * (1. - pl)).round_ties_even() as i32).max(0);
                let amount = self.temp_cb;
                self.temp_unit = NONE;
                self.temp_cb = 0.;
                self.temp_pl = 0;
                self.retained = (0., 0.);
                if amount * cb > 0. {
                    self.layer(i, amount * cb)
                }
                self.recycle(i, amount * (1. - cb));
                self.resolve();
            }
            return;
        }
        self.normal = NONE;
        for (_, d) in &mut self.layers[i] {
            *d -= 1;
            if *d <= 0 {
                self.echo = i
            }
        }
        for k in 0..2 {
            let bit = 1 << (k * 4 + i);
            let t = &mut self.dream[k][i];
            if *t > 0 && self.fresh & bit == 0 {
                if *t == 1 {
                    self.due |= bit
                } else {
                    *t -= 1
                }
            }
        }
        self.fresh = 0;
        self.aha_cd[i] = (self.aha_cd[i] - 1).max(0);
        self.respen[i] = (self.respen[i] - 1).max(0);
        if i == self.c.fortune {
            self.fortune = (self.fortune - 1).max(0)
        }
    }
}
