//! Services shared by kits. Roll once per eligible damage packet, commit
//! the attack once per target, then give kill Energy at the attack boundary.
use super::*;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(usize)]
pub(crate) enum Debuff {
    Figment,
    Preemptive,
    Exposed,
    Analysis,
    Horror,
    Quantum,
    Rin,
}
impl Debuff {
    pub const COUNT: usize = 7;
}

#[derive(Default)]
pub(crate) struct Mods {
    pub crit: f64,
    pub cd: f64,
    pub dmg: f64,
    pub atk: f64,
    pub flat_atk: f64,
    pub def: f64,
    pub flat_def: f64,
    pub hp: f64,
    pub flat_hp: f64,
    pub spd: f64,
    pub flat_spd: f64,
    pub pen: f64,
    pub vuln: f64,
    pub ignore: f64,
    pub healing: f64,
    pub heal_taken: f64,
    pub dr: f64,
    pub aggro: f64,
    pub ehr: f64,
    pub energy_regen: f64,
    pub wbe: f64,
    pub ignore_weakness: bool,
    pub mult: f64,
    pub flat: f64,
    pub force_crit: bool,
    pub final_mult: f64,
}
#[derive(Clone, Copy)]
pub(crate) struct Query {
    pub actor: usize,
    pub target: Option<usize>,
    pub tag: &'static str,
    // Propagate this mask on recursive live-stat reads to avoid buff cycles.
    pub reading: u8,
}
impl Query {
    pub fn panel(actor: usize) -> Self {
        Self {
            actor,
            target: None,
            tag: "panel",
            reading: 0,
        }
    }
}

#[derive(Clone, Copy, Default)]
pub(crate) struct Hit {
    pub tag: &'static str,
    pub coef: f64,
    pub tough: f64,
    pub hp: bool,
    pub pen: f64,
    pub elem: Option<Elem>,
    pub true_damage: Option<f64>,
}
impl Hit {
    pub fn new(tag: &'static str, coef: f64, tough: f64) -> Self {
        Self {
            tag,
            coef,
            tough,
            ..Self::default()
        }
    }
}

fn def_mult(ignore: f64) -> f64 {
    1000. / (1000. + 1100. * (1. - ignore).max(0.))
}
impl State {
    pub(super) fn has(&self, t: usize, debuff: Debuff) -> bool {
        self.debuffs[t][debuff as usize] != 0
    }
    pub(super) fn debuff(
        &mut self,
        i: usize,
        t: usize,
        key: Debuff,
        turns: u16,
        chance: f64,
    ) -> bool {
        if t != KING && !self.alive(t) {
            return false;
        }
        let ehr = self.u(i).ehr + self.mods(Query::panel(i)).ehr;
        let resist = if t == KING { 0.4 } else { 0.3 };
        let p = chance * (1. + ehr) * (1. - resist);
        if p < 1. && self.rng.random() >= p {
            return false;
        }
        let ttl = &mut self.debuffs[t][key as usize];
        *ttl = turns.max(*ttl);
        self.emit(Event::Debuff {
            actor: i,
            target: t,
            key,
        });
        true
    }
    pub(super) fn aura(&mut self, i: usize, key: Debuff, active: bool) {
        for t in self.live() {
            if !active {
                self.debuffs[t][key as usize] = 0;
            } else if !self.has(t, key) {
                self.debuff(i, t, key, u16::MAX, f64::INFINITY);
            }
        }
    }
    pub(super) fn weak(&self, t: usize, e: Elem) -> bool {
        (t == KING && e.weak())
            || (t != KING && self.adds[t - 1].disheartened && self.adds[t - 1].elem == e)
            || (e == Elem::Quantum && self.has(t, Debuff::Quantum))
    }
    pub(super) fn enemy_end(&mut self, t: usize) {
        self.emit(Event::EnemyTurn { target: t });
        for ttl in &mut self.debuffs[t] {
            if *ttl != u16::MAX {
                *ttl = ttl.saturating_sub(1);
            }
        }
    }
    pub(super) fn mods(&self, q: Query) -> Mods {
        let mut mods = Mods::default();
        for slot in SLOTS {
            let bit = 1u8 << slot;
            if q.reading & bit == 0 {
                self.role(slot).stats(
                    self,
                    slot,
                    Query {
                        reading: q.reading | bit,
                        ..q
                    },
                    &mut mods,
                );
            }
        }
        mods
    }
    pub(super) fn heal(&mut self, source: usize, j: usize, mut amount: f64) {
        if amount <= 0. {
            return;
        }
        if source != NO_ACTOR {
            amount *=
                (1. + (self.u(source).healing + self.mods(Query::panel(source)).healing)).max(0.);
        }
        amount *= (1. + self.mods(Query::panel(j)).heal_taken).max(0.);
        let old = self.hp[j];
        self.hp[j] = self.max_hp[j].min(self.hp[j] + amount);
        let actual = self.hp[j] - old;
        if actual != 0. {
            if self.cfg.castorice {
                self.check_moon(j, false);
            }
            self.emit(Event::Hp {
                actor: j,
                source,
                delta: actual,
            });
        }
        self.emit(Event::Heal {
            actor: j,
            source,
            amount,
            actual,
        });
    }
    pub(super) fn crit_stats(&self, i: usize) -> (f64, f64) {
        let u = self.u(i);
        let mut cr = u.cr + u.cone.cr_bonus + self.cfg.lc_cr;
        if u.cavern == 130 {
            cr += if u.spd >= 160. {
                0.18
            } else if u.spd >= 120. {
                0.10
            } else {
                0.
            };
        }
        let mut cd = u.cd + 0.3 + u.cone.cd_bonus + self.cfg.lc_cd;
        cd += self.cfg.keel;
        if self.converging && self.cfg.city {
            cd += 0.12;
        }
        if u.planar == 325 {
            cd += 0.32;
        }
        (cr.min(1.), cd)
    }
    pub(super) fn hit(&mut self, i: usize, t: usize, h: Hit) {
        if !self.alive(t) {
            return;
        }
        let elem = h.elem.unwrap_or(self.u(i).elem);
        let (res, dr, mut vuln, tough_mult) = if t == KING {
            if self.immune(elem) && h.true_damage.is_none() {
                return;
            }
            let broken = self.boss.broken;
            let dr = 1. - (if broken { 1. } else { 0.5 }) * self.boss.antibac();
            (
                if elem.weak() { 0. } else { 0.6 },
                dr,
                if broken { 1. } else { 0. },
                self.boss.multiplier(),
            )
        } else {
            let a = &self.adds[t - 1];
            if a.field && a.elem == elem && h.true_damage.is_none() {
                return;
            }
            let res = if a.elem != elem {
                0.
            } else if a.disheartened {
                0.80 - 0.60
            } else {
                0.80
            };
            (
                res,
                if a.field { 0.75 } else { 0. },
                if a.disheartened { 0.30 } else { 0. },
                0.9,
            )
        };
        let mut m = self.mods(Query {
            actor: i,
            target: Some(t),
            tag: h.tag,
            reading: 0,
        });
        m.pen += h.pen;
        self.emit(Event::BeforeHit {
            actor: i,
            target: t,
            tag: h.tag,
            mods: &mut m,
        });
        let (cr, cd) = self.crit_stats(i);
        let rate = cr + m.crit;
        let crit = h.true_damage.is_none()
            && !matches!(h.tag, "break" | "dot")
            && (m.force_crit || rate >= 1. || self.rng.random() < rate);
        let crit_m = if crit { 1. + (cd + m.cd) } else { 1. };
        let u = self.u(i);
        vuln += m.vuln;
        if h.tag == "skill" {
            vuln += 0.25;
        }
        let mut boost = u.bonus
            + u.cone.dmg_bonus
            + self.cfg.lc_dmg
            + if h.tag == "skill" {
                u.cone.skill_dmg
            } else {
                0.
            }
            + if h.tag == "ult" { u.cone.ult_dmg } else { 0. }
            + if self.cfg.buff == Buff::Banana && matches!(h.tag, "ult" | "skill") {
                0.50
            } else {
                0.
            };
        boost += m.dmg;
        let base = if h.hp {
            self.max_hp[i]
        } else {
            u.atk
                + 300.
                + if i == 0 { self.cfg.lushaka } else { 0. }
                + u.base_atk * m.atk
                + m.flat_atk
        };
        let ignore = u.cone.def_ignore + self.cfg.lc_ign + m.ignore;
        let mut damage = (base * (h.coef + m.mult) + m.flat)
            * crit_m
            * (1. + boost)
            * def_mult(ignore)
            * (1. - (res - m.pen))
            * (1. + vuln)
            * (1. - dr)
            * tough_mult;
        if let Some(fixed) = h.true_damage {
            damage = fixed;
        } else if m.final_mult != 0. {
            damage *= (1. + m.final_mult).max(0.);
        }
        let tough = if t == KING && (self.weak(t, elem) || m.ignore_weakness) {
            h.tough * (1. + m.wbe)
        } else {
            0.
        };
        #[cfg(feature = "parity")]
        if self.events.is_some() {
            self.packets.push(json!([
                i,
                t,
                h.coef + m.mult,
                crit_m > 1.,
                damage,
                self.boss.tough
            ]));
        }
        self.apply(t, damage, tough, false, i, false);
        self.emit(Event::Hit {
            actor: i,
            target: t,
            tag: h.tag,
            damage,
            crit,
        });
    }
    pub(super) fn finish(&mut self, i: usize, targets: &[usize], tag: &'static str, spent: bool) {
        if targets.is_empty() {
            return;
        }
        self.tally(targets, false, 0);
        self.emit(Event::Attack {
            actor: i,
            targets,
            tag,
            spent,
        });
        self.settle_kills();
    }
    pub(super) fn basic_resources(&mut self, i: usize, energy: f64, gain: i32) {
        if gain != 0 {
            self.spend(i, gain, false);
        }
        let cone = self.u(i).cone;
        self.energy(i, energy + cone.attack_energy, 0.);
        if cone.basic_aa_self > 0. {
            self.adv(i, 10000. * cone.basic_aa_self);
        }
    }
    pub(super) fn basic(&mut self, i: usize, arg: i32, parts: &[f64], hp: bool, energy: f64) {
        self.basic_resources(i, energy, 1);
        if let Some(t) = self.target(arg) {
            for &p in parts {
                self.hit(
                    i,
                    t,
                    Hit {
                        hp,
                        ..Hit::new("basic", p * self.p(i, 1, 0), 10. * p)
                    },
                );
            }
            self.finish(i, &[t], "basic", false);
        }
    }
    pub(super) fn aoe(&mut self, i: usize, hit: Hit) {
        let live = self.live();
        for &t in &live {
            self.hit(i, t, hit);
        }
        self.finish(i, &live, hit.tag, false);
    }
}
