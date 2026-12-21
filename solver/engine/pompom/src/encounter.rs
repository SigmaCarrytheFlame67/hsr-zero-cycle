use super::*;

impl Sim<'_> {
    // MEquip_23054_Sub2 grants fixed Energy on creation. Its later
    // OnEnterBattle callback requires wave count > 1. HP phases do neither.
    pub(super) fn wave_energy(&mut self) {
        if self.c.fortune != NONE {
            for i in ALL {
                let u = self.unit(i);
                if u.lc == 23054 {
                    self.fixed(i, u.cone.values[5]);
                }
            }
        }
    }
    pub(super) fn enter(&mut self) {
        self.advance(A, 3000.);
        if self.c.tech[Y] {
            self.q.enqueue(Insert::Technique)
        }
        if self.c.tech[A] {
            self.q.enqueue(Insert::Instant(A, 20))
        }
        self.fox = self.energy[E];
        self.credit(E, self.energy[E], false, false);
        self.wave_energy();
        // StageAbility_Elation, OnEnterBattle -90. Applies on the first
        // wave in both modes, separately from the two technique grants.
        for i in ALL {
            self.credit(i, 20., false, i == E)
        }
        self.points(4, false);
        self.log("Team", "Enter battle", "", false);
        if self.c.tech[P] {
            let p = self.unit(P);
            let starter = self.c.starter;
            if starter != P {
                self.learn = p.skills.tech[0] as i32;
                self.archetype = starter;
                self.firewall = starter
            }
            self.gain_cb(P, p.skills.tech[1]);
            self.log(
                NAMES[P],
                "Technique",
                if starter != P { NAMES[starter] } else { "" },
                false,
            );
        }
        if self.c.starter == E && self.c.tech[E] {
            if self.moc.is_some() {
                let targets = self.live();
                let tech = &self.unit(E).skills.tech;
                for &t in &targets {
                    self.hit(E, t, combat::Hit::ordinary(tech[0], 20.))
                }
                self.gain_cb(E, tech[1]);
                self.post(E, &targets, false, false);
                self.log(NAMES[E], "Technique", "All enemies", false);
            } else {
                self.gain_cb(E, 20.);
                self.tough -= 20.;
                self.hit(E, 0, combat::Hit::ordinary(1., 0.));
                self.post(E, &[0], false, false);
                self.log(NAMES[E], "Technique", BOSS, false);
            }
        }
        if self.moc.is_none() {
            self.spawn()
        }
        self.resolve();
    }
    fn spawn(&mut self) {
        let debt = self.c.floor;
        let elements: &[usize] = if self.phase == 1 {
            &[0, 3]
        } else {
            &[0, 1, 2, 3]
        };
        self.adds = elements
            .iter()
            .map(|&element| {
                let max = self.c.data.adds[element];
                let corrupted = match self.phase {
                    1 => element == 3,
                    _ => element == 0 || element == 2,
                };
                Add {
                    element,
                    max,
                    hp: max * (1. - debt),
                    field: true,
                    gauge: 10000.,
                    corrupted,
                    debt,
                    ..Default::default()
                }
            })
            .collect();
        self.log(BOSS, "Summon Daybreaks", "", false)
    }
    fn phase_two(&mut self) {
        self.inherited = self.broken;
        self.phase = 2;
        self.debt = self
            .debt
            .clamp(self.c.floor, self.c.data.debt[2].max(self.c.floor));
        self.hp = self.max_hp() * (1. - self.debt);
        self.tough = self.max_tough();
        self.stacks = 4;
        self.steam = true;
        self.broken = false;
        self.duty_used = false;
        self.duty = false;
        self.boss_gauge = 10000.;
        self.woe = 0;
        self.fox_vuln = 0;
        self.flowers = 0;
        self.mushy = Default::default();
        self.ink = [0; 5];
        self.opening = 2;
        self.spawn();
    }
    fn incoming_target(&mut self) -> hsr_common::targeting::TargetRoll {
        let pin = self.c.forced.get(self.hit_seq.len()).copied().flatten();
        let roll = hsr_common::targeting::TargetRoll::draw(&mut self.rng, [100.; 4], false, pin);
        self.hit_seq.push(roll.slot);
        roll
    }
    pub(super) fn opening(&mut self) {
        if self.phase == 1 {
            self.opening = 0;
            let roll = self.incoming_target();
            let t = roll.slot;
            self.gain(t, 10.);
            self.enemy_hit(t, 3. * BOSS_ATK);
            self.stacks = 2;
            self.steam = true;
            self.log(BOSS, "Soulmend Shears", NAMES[t], false);
            if let Some(rec) = &mut self.rec {
                roll.annotate(&mut rec.events)
            }
            self.resolve();
        } else {
            let first = self.opening == 2;
            self.opening = if first { 3 } else { 0 };
            let raw = if first { 1.5 } else { 3.0 };
            for i in ALL {
                self.gain(i, 10.);
                self.enemy_hit(i, raw * 1.3 * BOSS_ATK);
                if first {
                    self.bliss[i] = true
                }
            }
            self.punchline(if first { 2 } else { 3 });
            self.log(
                BOSS,
                if first {
                    "Potent Foam Soap"
                } else {
                    "Zero-Blind-Spot Cleanse"
                },
                "Team",
                false,
            )
        }
    }
    pub(super) fn enemy_action(&mut self, id: usize) {
        if id == 0 {
            self.boss_gauge = 10000.;
            if self.broken {
                self.broken = false;
                self.tough = self.max_tough()
            }
            self.duty = false;
            self.woe = (self.woe - 1).max(0);
            self.fox_vuln = (self.fox_vuln - 1).max(0);
            self.flowers = (self.flowers - 1).max(0);
            for i in ALL {
                self.gain(i, 10.);
                self.enemy_hit(i, 2400.)
            }
            if self.phase == 2 {
                self.punchline(2)
            }
            self.log(BOSS, "Attack", "Team", false);
            self.resolve();
        } else {
            self.adds[id - 1].gauge = 10000.;
            let roll = self.incoming_target();
            let t = roll.slot;
            self.gain(t, 10.);
            self.enemy_hit(t, 1500.);
            self.log(self.add_name(id), "Attack", NAMES[t], false);
            if let Some(rec) = &mut self.rec {
                roll.annotate(&mut rec.events)
            }
        }
        self.mushy.end_turn(id);
        self.ink[id] = (self.ink[id] - 1).max(0);
    }
    pub(super) fn immune(&self, el: usize) -> bool {
        self.adds
            .iter()
            .any(|a| a.field && !a.dead && a.element == el)
    }
    pub(super) fn guard(&self) -> f64 {
        1. - (if self.phase == 1 { 0.44 } else { 0.22 }) * self.stacks as f64
    }
    pub(super) fn tough_mult(&self) -> f64 {
        if self.broken || self.inherited {
            1.
        } else {
            0.9
        }
    }

    fn break_boss(&mut self) {
        self.broken = true;
        self.duty = false;
        self.boss_gauge = 150. * BOSS_SPD;
        for i in ALL {
            self.heal(i, NONE, self.unit(i).hp * 0.5)
        }
        for i in ALL {
            if i == A {
                self.wish = self.wish.max(8)
            } else {
                self.fixed(i, (self.unit(i).max_en - self.energy[i]).max(0.))
            }
        }
        if let Some(r) = self.rec.as_mut() {
            r.extra["break"] = json!(true)
        }
    }

    pub(super) fn apply(
        &mut self,
        t: usize,
        dmg: f64,
        tough: f64,
        killer: usize,
        elation: bool,
        bypass: bool,
    ) {
        self.damage += dmg;
        let ratio = if killer == NONE {
            0.
        } else {
            self.c.data.debt[0]
        };
        if t == 0 {
            if self.hp <= 0. {
                return;
            }
            let actual = dmg.clamp(0., self.hp);
            self.hp -= actual;
            self.debt += ratio * actual / self.max_hp();
            if self.hp == 0. && self.phase == 2 && killer != NONE {
                self.kill.push(killer)
            }
            if tough > 0.
                && !self.broken
                && (bypass || !self.duty && !self.adds.iter().any(|a| a.field && !a.dead))
            {
                self.tough = (self.tough - tough).max(0.);
                if self.tough <= 1e-6 {
                    self.break_boss()
                }
            }
            if self.phase == 2
                && !self.steam
                && !self.broken
                && !self.duty_used
                && self.hp > 0.
                && self.hp <= 0.5 * self.max_hp()
            {
                self.duty_used = true;
                self.duty = true;
            }
        } else {
            let a = &mut self.adds[t - 1];
            if a.dead || a.refill || dmg <= 0. {
                return;
            }
            let factor = if !a.second {
                0.
            } else if elation {
                3.
            } else {
                1.
            };
            let actual = dmg.min(a.hp / (1. + factor));
            a.debt += actual * ratio / a.max;
            a.suppressed += actual * factor / a.max;
            a.hp -= actual * (1. + factor);
            if a.hp > 1e-7 {
                return;
            }
            a.hp = 0.;
            if a.corrupted && (!a.second || a.debt + a.suppressed < 0.60) {
                a.refill = true;
                return;
            }
            a.dead = true;
            a.field = false;
            self.converging = true;
            if killer != NONE {
                self.kill.push(killer)
            }
            self.charge(80, true);
        }
    }
    pub(super) fn settle_kills(&mut self) {
        for a in &mut self.adds {
            if !a.refill {
                continue;
            }
            a.refill = false;
            if !a.second {
                a.max *= 0.8;
                a.second = true
            }
            a.hp = a.max * (1. - a.debt - a.suppressed).max(0.);
        }
        // Defeat rewards settle after the final packet, before the next attack.
        if let Some(r) = self.rec.as_mut() {
            if !self.kill.is_empty() {
                let rewards = r.extra.get_mut("defeats").and_then(Value::as_array_mut);
                if let Some(v) = rewards {
                    v.extend(self.kill.iter().map(|i| json!(i)))
                } else {
                    r.extra["defeats"] = json!(self.kill)
                }
            }
        }
        for i in std::mem::take(&mut self.kill) {
            self.gain(i, 10.)
        }
    }
    pub(super) fn finish(&mut self) {
        self.revive_group = false;
        if self.moc.is_some() {
            self.finish_board();
            return;
        }
        self.settle_kills();
        if self.hp <= 0. {
            self.hp = 0.;
            self.q.abilities.retain(|a| !matches!(a, Ability::Field(_)));
            if self.phase == 1 {
                self.phase_two()
            } else {
                self.cleared = true;
                return;
            }
        }
        self.resolve();
    }
    pub(super) fn field(&mut self, id: usize) {
        let a = &mut self.adds[id - 1];
        if a.field && !a.dead && a.tally >= 16 {
            a.field = false;
            a.exposed = true;
            a.hp = (a.hp - 0.30 * a.max).max(1.);
            self.log(self.add_name(id), "Field removed", "", false)
        }
    }
    pub(super) fn pommy(&mut self) {
        let quantum = if self.immune(2) {
            0.
        } else {
            0.5 * self.guard()
        };
        let vuln = self.vulnerability();
        let base = self.max_hp() * 0.015;
        let burst = 6020.884 * 0.5 * (0.5 + self.max_tough() / 40.);
        // The pair of damage packets precedes each Toughness deduction. The
        // stack is held throughout. A break affects only the remaining groups.
        let mut tough = self.tough;
        for share in [0.2, 0.1, 0.1, 0.1, 0.5] {
            let broken = tough == 0.;
            let mult = quantum
                * if broken { 1. } else { 0.5 }
                * (1. + vuln + if broken { 1. } else { 0. })
                * if broken || self.inherited { 1. } else { 0.9 };
            let amount = 100. * share;
            tough -= amount;
            if tough <= 1e-6 {
                tough = 0.
            }
            let broken_now = !broken && tough == 0.;
            let dmg = base * share
                + 90. * 236.53471 * 3. * share * mult
                + if broken_now { burst * mult } else { 0. };
            let before = self.before_hit_detail(0);
            self.apply(0, dmg, amount, NONE, false, true);
            if let Some(before) = before {
                self.finish_hit_detail(
                    0,
                    before,
                    json!({"actor":NONE,"kind":"Pommy","damage":dmg,
                    "share":share,"break_damage":if broken_now { burst * mult } else {0.}}),
                );
            }
        }
        let exit = self.stacks == 1;
        self.stacks = (self.stacks - 1).max(0);
        if exit && self.hp > 0. {
            self.steam = false;
            let before = self.before_hit_detail(0);
            let damage = self.max_hp() * 0.10;
            self.apply(0, damage, 0., NONE, false, false);
            if let Some(before) = before {
                self.finish_hit_detail(
                    0,
                    before,
                    json!({"actor":NONE,"kind":"Antibac","damage":damage}),
                );
            }
        }
        self.pommy_pending = false;
        self.charge(-80, false);
        self.log("Alloy Pommy", "Enhanced Basic", BOSS, false)
    }
}

#[cfg(test)]
mod mushy_tests {
    use super::*;

    #[test]
    fn king_and_daybreaks_keep_separate_mushy_debuffs() {
        let c = Config::new(&json!({"stage":"pompom"})).unwrap();
        let mut s = Sim::new(&c, 1, false, false);
        assert_eq!(s.unit(P).lc, 21064);
        s.mushy = Default::default();
        s.cones(P);
        let value = s.unit(P).cone.values[1];
        assert_eq!(s.mushy_bonus(0), value);
        s.enemy_action(2);
        assert_eq!(s.mushy_bonus(2), value);
        s.enemy_action(2);
        assert_eq!(s.mushy_bonus(2), 0.);
        assert_eq!(s.mushy_bonus(1), value);
        assert_eq!(s.mushy_bonus(0), value);
        s.phase_two();
        assert!(s.live().into_iter().all(|t| s.mushy_bonus(t) == 0.));
    }
}
