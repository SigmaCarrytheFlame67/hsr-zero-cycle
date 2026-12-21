//! Shared clocks, resources and interactions available to encounter scripts.
use super::*;
pub(crate) const SLOW: usize = 0;
pub(crate) const IMPRISON: usize = 1;
pub(crate) const WEIGHTLESS: usize = 2;
pub(crate) const HOLIDAY: usize = 3;
pub(crate) const DELAYS: usize = 4;

impl Battle<'_> {
    pub fn interrupt(&mut self, label: &str) {
        self.stop = label.into();
        self.note(label);
    }
    pub fn spawn(&mut self, data: EnemyDef) -> usize {
        self.enemies.push(Enemy::new(data));
        self.enemies.len() - 1
    }
    pub fn live_targets(&self) -> Vec<usize> {
        self.stage.formation(self)
    }
    pub fn mem_present(&self) -> bool {
        self.summon_aggro().is_some()
    }
    fn summon_aggro(&self) -> Option<f64> {
        if let Some(host) = &self.bridge.host {
            host.summon_aggro().filter(|w| w.is_finite() && *w >= 0.)
        } else {
            self.mem.present.then_some(100.)
        }
    }
    pub fn summon_owner(&self) -> usize {
        self.bridge
            .host
            .as_ref()
            .map_or(R, |h| h.summon_owner().min(3))
    }
    pub fn base_atk(&self, i: usize) -> f64 {
        if let Some(view) = &self.bridge.view {
            return view.base_atk[i];
        }
        self.config.units[if i == MEM { R } else { i }].base_atk
    }
    pub fn max_energy(&self, i: usize) -> f64 {
        if let Some(view) = &self.bridge.view {
            return view.max_energy[i];
        }
        self.config.units[if i == MEM { R } else { i }].cap
    }
    pub fn party(&self) -> Vec<usize> {
        let mut v = Vec::with_capacity(5);
        for i in ALL {
            if self.ally_hp[i] > 0. {
                v.push(i);
                if i == self.summon_owner() && self.mem_present() {
                    v.push(MEM)
                }
            }
        }
        v
    }
    pub fn roll_target(&mut self) -> usize {
        self.roll_target_in(&[H, W, R, T, MEM])
    }
    /// Draw by aggro after restricting a skill to eligible allies. Callers
    /// can consult b.stop if the filtered pool has no living target.
    pub fn roll_target_in(&mut self, available: &[usize]) -> usize {
        // Weighted rolls append Mem after all four human slots. A blast uses
        // the visual party order instead, where Mem stands beside its owner.
        let mut slots = Vec::with_capacity(5);
        let mut weights = Vec::with_capacity(5);
        for i in ALL {
            if self.ally_hp[i] > 0. && available.contains(&i) {
                slots.push(i);
                weights.push(
                    self.bridge
                        .view
                        .as_ref()
                        .map_or(if i == H { 75. } else { 100. }, |v| v.aggro[i]),
                );
            }
        }
        if let Some(weight) = self.summon_aggro().filter(|_| available.contains(&MEM)) {
            slots.push(MEM);
            weights.push(weight);
        }
        if slots.is_empty() {
            self.interrupt("No eligible ally target");
            return H;
        }
        let roll = if weights.iter().all(|&w| w == weights[0]) {
            self.random_stream().randbelow(slots.len())
        } else {
            self.random_stream().weighted_index(&weights)
        };
        let slot = self
            .config
            .pins
            .targets
            .get(self.hit_seq.len())
            .copied()
            .flatten()
            .unwrap_or(slots[roll]);
        if !slots.contains(&slot) {
            self.stop = format!(
                "Unavailable target {slot} on enemy roll {}",
                self.hit_seq.len() + 1
            );
            return slots[roll];
        }
        self.hit_seq.push(slot);
        slot
    }
    pub fn gain_energy(&mut self, i: usize, base: f64, fixed: f64) -> f64 {
        if self.is_external() {
            self.push_party();
            let before = self.energy[i];
            let bonus = self.stage.ally_err_bonus(self, i);
            self.bridge
                .host
                .as_mut()
                .unwrap()
                .gain_energy(i, base, fixed, bonus);
            self.pull_party();
            return self.energy[i] - before;
        }
        let u = self.config.units[i];
        let before = self.energy[i];
        let change = base * (u.err + self.stage.ally_err_bonus(self, i)) + fixed;
        self.energy[i] = (before + change).min(u.cap);
        let actual = self.energy[i] - before;
        if actual > 0. && self.mem.present {
            self.mem.remainder += actual;
            let whole = ((self.mem.remainder + 1e-8) / 10.).floor();
            self.mem.remainder -= whole * 10.;
            self.charge(whole * 0.01);
        }
        if self.record && change != 0. {
            self.log.gains.push(json!((i, base, fixed, actual)))
        }
        actual
    }
    pub(super) fn charge(&mut self, amount: f64) {
        if self.mem.present && self.mem.charge < 1. {
            self.mem.charge += amount;
            if self.mem.charge >= 1. - 1e-8 {
                self.mem.charge = 1.;
                self.mem.gauge = 0.;
            }
        }
    }
    pub fn adv_gauge(&mut self, i: usize, amount: f64) {
        if self.is_external() {
            self.push_party();
            let host = self.bridge.host.as_mut().unwrap();
            if i == MEM {
                host.advance_summon(amount);
            } else {
                host.advance_ally(i, amount);
            }
            self.pull_party();
            return;
        }
        if i == MEM {
            self.mem.gauge = (self.mem.gauge - amount).max(0.);
            return;
        }
        let before = self.gauge[i];
        self.gauge[i] = (before - amount).max(0.);
        if before > 1e-7 && self.gauge[i] <= 1e-7 {
            self.zero_tick += 1;
            self.zero_at[i] = self.zero_tick;
        }
    }
    pub fn defense_constant(&self) -> f64 {
        200. + 10. * f64::from(self.stage.level())
    }
    pub fn receive_single(&mut self, slot: usize, raw: f64, energy: f64) {
        if self.is_external() {
            self.push_party();
            let hit = IncomingHit {
                slot: if slot == MEM { 4 } else { slot },
                raw,
                energy,
                err_bonus: self.stage.ally_err_bonus(self, slot),
                defense_constant: self.defense_constant(),
                def_ratio: self.stage.ally_def_ratio(self, slot),
                vulnerability: self.stage.ally_vulnerability(self, slot),
            };
            let host = self.bridge.host.as_mut().unwrap();
            if slot == MEM {
                host.receive_summon(hit);
            } else {
                host.receive(hit);
            }
            self.pull_party();
            return;
        }
        let i = if slot == MEM { R } else { slot };
        self.gain_energy(i, energy, 0.);
        let base = self.defense_constant();
        let defense = self.config.units[i].defense
            + [815.85, 840.105, 1027.53, 793.8][i] * self.stage.ally_def_ratio(self, i);
        let damage = raw * base / (base + defense.max(0.))
            * (1. + self.stage.ally_vulnerability(self, slot));
        if slot == MEM {
            if self.mem.present {
                let total = if self.config.e[R] >= 3 {
                    self.ally_max_hp[R] * 0.86 + 688.
                } else {
                    self.ally_max_hp[R] * 0.8 + 640.
                };
                self.mem.fraction = (self.mem.fraction - damage / total).max(0.);
                if self.mem.fraction < 1e-12 {
                    self.mem.present = false;
                    self.mem.charge = 0.;
                    self.mem.remainder = 0.;
                    self.mem.support.fill(0);
                    self.adv_gauge(R, 2500.);
                }
            }
        } else {
            let before = self.ally_hp[i];
            self.ally_hp[i] = (before - damage).max(0.);
            if damage > 0. && before > 0. {
                self.account_damage(i);
            }
        }
    }
    pub fn strike(&mut self, i: usize, key: &str, target: Target, ratio: f64, energy: f64) {
        let party = self.party();
        if party.is_empty() {
            self.stop = "Team defeated".into();
            return;
        }
        let e = self.enemies[i].data;
        let (center, adjacent) = match target {
            Target::SelfOnly => {
                if self.record || self.is_external() {
                    self.note(format!("{} {key}", e.name));
                }
                return;
            }
            Target::All => (None, None),
            Target::Single => (Some(self.roll_target()), None),
            Target::Blast(adj) => (Some(self.roll_target()), Some(adj)),
            Target::Fixed(c) => (Some(c), None),
            Target::FixedBlast(c, adj) => (Some(c), Some(adj)),
        };
        let mut labels = vec![];
        let pos = center.and_then(|c| party.iter().position(|&who| who == c));
        if center.is_some() && pos.is_none() {
            self.stop = format!("{} {key} needs an absent ally", e.name);
            return;
        }
        for (p, who) in party.into_iter().enumerate() {
            let mult = match (pos, adjacent) {
                (Some(c), Some(adj)) if p.abs_diff(c) == 1 => adj,
                (Some(c), _) if p != c => continue,
                _ => ratio,
            };
            self.receive_single(who, e.atk * mult, energy);
            if self.record || self.is_external() {
                labels.push(self.actor_name(who, short(who)));
            }
        }
        self.stage.after_strike(self, i, key);
        if self.record || self.is_external() {
            self.note(format!("{} {key} -> {}", e.name, labels.join(" ")));
        }
        if self.ally_hp.iter().any(|&hp| hp <= 0.) {
            self.stop = "Ally defeated".into();
        }
    }
    pub(super) fn speed_mod(&self, i: usize) -> f64 {
        let db = self.enemies[i].debuffs;
        -0.10 * f64::from(u8::from(db[SLOW] > 0))
            - 0.10 * f64::from(u8::from(db[IMPRISON] > 0))
            - 0.05 * f64::from(u8::from(db[WEIGHTLESS] > 0))
    }
    pub fn enemy_speed(&self, i: usize) -> f64 {
        let e = &self.enemies[i];
        (e.data.spd
            * (1.
                + e.speed_bonus
                + e.party_speed
                + self.stage.rage_spd(self, i)
                + self.speed_mod(i)))
        .max(1.)
    }
    pub fn direct_damage(&mut self, i: usize, damage: f64, actor: i32) {
        let t = &mut self.enemies[i];
        if t.dead() || damage <= 0. {
            return;
        }
        self.dealt += damage;
        t.hp = (t.hp - damage).max(0.);
        if t.dead() {
            t.killer = actor;
            self.deaths.push_back(i);
        }
    }
    pub(super) fn subtract(&mut self, i: usize, damage: f64, actor: i32) {
        if self.enemies[i].dead() {
            return;
        }
        let amount = self.stage.on_damage(self, i, actor, damage);
        self.direct_damage(i, amount, actor);
    }
    pub fn settle_kills(&mut self) {
        while let Some(i) = self.deaths.pop_front() {
            let e = &self.enemies[i];
            if i == 0 && e.phase < e.data.phases {
                self.change_bar = true;
                continue;
            }
            let actor = e.killer;
            if actor >= 0 {
                let reward = if e.data.elite {
                    self.config.elite_energy
                } else {
                    e.data.kill_energy
                };
                let j = actor as usize;
                self.gain_energy(j, reward, 0.);
                if self.is_external() {
                    let bonus = self.stage.ally_err_bonus(self, j);
                    self.bridge
                        .host
                        .as_mut()
                        .unwrap()
                        .enemy_defeated(j, i, bonus);
                    self.pull_party();
                } else if self.config.e[T] >= 2 && self.ting.bene == Some(j) && !self.ting.e2[j] {
                    self.ting.e2[j] = true;
                    self.gain_energy(j, 5., 0.);
                }
            }
            self.stage.on_enemy_death(self, i, actor);
        }
    }
    pub fn note(&mut self, label: impl Into<String>) {
        if let Some(host) = &mut self.bridge.host {
            host.stage_note(&label.into());
            return;
        }
        if !self.record {
            return;
        }
        let enemies: Vec<_> = self
            .enemies
            .iter()
            .enumerate()
            .map(|(i, e)| {
                (
                    e.data.name,
                    e.hp,
                    e.toughness,
                    e.gauge / self.enemy_speed(i),
                )
            })
            .collect();
        let clocks = ALL.map(|i| self.gauge[i] / self.spd[i]);
        self.log.trace.push(json!({
            "wave":self.wave, "phase":self.phase, "av":self.av,"label":label.into(),
            "barrier":self.stage.barrier(self),"remaining":self.stage.remaining(self),
            "enemy_hp":self.stage.enemy_hp(self),
            "bloodlust":self.bloodlust,"irate":self.irate,
            "moon":self.stage.id()==Hoolay.id() && self.event_clocks[1].is_some(),
            "energy":self.energy,"hp":self.ally_hp,"sp":self.sp,"points":self.points,
            "mem":self.mem.charge*100.,"remainder":self.mem.remainder,"uses":self.nova.uses,
            "protocol":self.nova.protocol.label(),"dec":self.nova.dec,"verdict":self.nova.verdict,
            "dmg":self.dealt-self.log.last_damage,"enemies":enemies,"clocks":clocks,
            "packets":self.log.packets,"gains":self.log.gains,"rolls":self.log.draws,
        }));
        if self.config.globals.active() {
            let row = self.log.trace.last_mut().unwrap();
            row["instant"] = json!([self.instant_gauge, self.config.globals.instant_speed()]);
            row["moon_cocoon"] = json!(self.account.cocoon);
            row["firewall"] = json!(ALL.map(|i| self.account.firewall.protected(i)));
        }
        self.log.last_damage = self.dealt;
        self.log.packets.clear();
        self.log.gains.clear();
        self.log.draws.clear();
    }
}
