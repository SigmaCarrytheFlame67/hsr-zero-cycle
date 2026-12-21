//! Light Cone passives for the three fixed teams. IDs, base stats and S1–S5
//! parameters come from tools/teams_cones.py. Manual and generated panels
//! already include static sheet stats. Never add those properties again.
use super::*;
use std::sync::OnceLock;

#[cfg(test)]
mod tests;

pub(super) fn catalog() -> &'static Value {
    static DATA: OnceLock<Value> = OnceLock::new();
    DATA.get_or_init(|| {
        serde_json::from_str(include_str!("../cones.json")).expect("checked Light Cone catalog")
    })
}

#[derive(Clone, Default)]
pub(super) struct Effects {
    pub instant: bool,
    pub active: Option<usize>,
    luck: [u8; 4],
    // Tomorrow, Together and Brimming With Blessings use ReplaceByCaster.
    elation: [[u8; 4]; 4],
    due: u16,
    pub ink: [u8; 5],
    pub charged: u8,
    pub spent: u8,
    layers: u8,
    promo: bool,
    pub arrows: u8,
    pub birds: bool,
}

impl Effects {
    fn buff(&mut self, source: usize, target: usize, turns: u8, normal: usize) {
        self.elation[source][target] = turns + u8::from(target == normal);
        self.due &= !(1 << (source * 4 + target));
    }
    pub(super) fn extend(&mut self, i: usize) {
        for row in &mut self.elation {
            if row[i] > 0 {
                row[i] = row[i].saturating_add(1);
            }
        }
    }
    pub(super) fn end_turn(&mut self, i: usize) {
        if i == MARCH {
            self.arrows = self.arrows.saturating_sub(1);
        }
        for (source, row) in self.elation.iter_mut().enumerate() {
            if row[i] == 1 {
                self.due |= 1 << (source * 4 + i);
            } else {
                row[i] = row[i].saturating_sub(1);
            }
        }
    }
    pub(super) fn expire(&mut self) {
        while self.due != 0 {
            let k = self.due.trailing_zeros() as usize;
            self.due &= self.due - 1;
            let t = &mut self.elation[k / 4][k % 4];
            *t = t.saturating_sub(1);
        }
    }
}

impl State {
    pub(super) fn fortune_energy(&mut self) {
        if self.u(YG).lc == 23054 {
            self.energy(YG, 0., self.u(YG).cone[5]);
        }
    }

    pub(super) fn nova_cone_entry(&mut self) {
        if self.u(HIME).lc == 21013 {
            self.energy(HIME, self.u(HIME).cone[1], 0.);
        }
        if self.u(MARCH).lc == 20000 {
            self.gear.arrows = self.u(MARCH).cone[1] as u8;
        }
    }

    // Meshing Cogs and Memories share an attack trigger. Cogs also listens
    // to incoming attacks. Each wearer has an independent once-per-turn lock.
    pub(super) fn cone_energy(&mut self, i: usize, incoming: Option<f64>) {
        if self.gear.charged & (1 << i) != 0 {
            return;
        }
        let u = self.u(i);
        let base = match u.lc {
            20012 => u.cone[0],
            21004 if incoming.is_none() => u.cone[1],
            _ => return,
        };
        self.gear.charged |= 1 << i;
        // During an enemy action the host lends its board to the stage.
        // Use the same temporary ERR modifier carried on incoming packets.
        self.energy(i, base, base * incoming.unwrap_or_default());
    }

    // A point consumed via Thrill emits BP consumption as well. Refunds do
    // not unwind spent stacks or the once-unlocked Stream Promo aura.
    pub(super) fn flowery_sp(&mut self, i: usize, delta: i32) {
        if i != SPARX || delta >= 0 || self.u(i).lc != 23053 {
            return;
        }
        let p = &self.cfg.actors[i].cone;
        self.gear.spent = self.gear.spent.saturating_add((-delta) as u8);
        self.gear.layers = self
            .gear
            .layers
            .saturating_add((-delta) as u8)
            .min(p[4] as u8);
        self.gear.promo |= self.gear.spent >= p[6] as u8;
    }

    pub(super) fn cone_ignore(&self, i: usize) -> f64 {
        let u = self.u(i);
        match u.lc {
            23057 => u.cone[1],
            23053 => f64::from(self.gear.layers) * u.cone[5],
            21066 if self.gear.active == Some(i) => u.cone[1],
            _ => 0.,
        }
    }

    pub(super) fn cone_elation(&self, i: usize) -> f64 {
        let u = self.u(i);
        let mut extra = match u.lc {
            20023 if self.gear.instant => u.cone[0],
            21065 => f64::from(self.gear.luck[i]) * u.cone[1],
            _ => 0.,
        };
        if self.gear.promo {
            extra += self.u(SPARX).cone[3];
        }
        for (source, row) in self.gear.elation.iter().enumerate() {
            if row[i] > 0 {
                extra += self.u(source).cone[1];
            }
        }
        extra
    }

    // DDD takes effect on the Ultimate boundary before subsequent queued
    // attacks and their immediate advance callbacks are evaluated.
    pub(super) fn dance_advance(&mut self, i: usize) {
        if self.u(i).lc == 21018 {
            let amount = 10000. * self.u(i).cone[0];
            for k in SLOTS {
                self.adv(k, amount);
            }
        }
    }

    pub(super) fn after_cone_cast(&mut self, a: Act) {
        let i = a.slot();
        let u = &self.cfg.actors[i];
        match u.lc {
            22007 if a.0 == "ult" => {
                for j in SLOTS {
                    if self.hp[j] > 0. {
                        self.gear.buff(i, j, u.cone[2] as u8, self.normal_owner);
                    }
                }
            }
            24006
                if (0..4).contains(&a.2)
                    && (self.wave() && i == AHA && a.0 == "skill"
                        || self.sw() && i == PE && a.0 == "ult") =>
            {
                self.gear
                    .buff(i, a.2 as usize, u.cone[2] as u8, self.normal_owner);
            }
            _ => {}
        }
    }

    /// OnBeforeSkillUse for an actual Elation Skill. Riders and generic
    /// Elation packets do not count as a separate Skill.
    pub(super) fn elation_cone(&mut self, i: usize) {
        self.gear.active = Some(i);
        let u = &self.cfg.actors[i];
        match u.lc {
            21064 => {
                let turns = u.cone[2] as u8;
                if self.moc.is_some() {
                    self.mushy_debuff(i, turns);
                } else {
                    self.revel.mushy.grant(self.live(), i, turns);
                }
            }
            21065 => {
                self.gear.luck[i] = (self.gear.luck[i] + 1).min(u.cone[2] as u8);
            }
            23055 => self.pearl_cone(),
            _ => {}
        }
    }

    pub(super) fn cone_crit(&self, i: usize, cr: &mut f64, cd: &mut f64) {
        let u = self.u(i);
        match u.lc {
            20024 if self.points as f64 >= u.cone[0] => *cd += u.cone[1],
            22009 => {
                *cd += if self.sw() {
                    4. * u.cone[0]
                } else {
                    2. * u.cone[0] + u.cone[1]
                }
            }
            20000 if self.gear.arrows > 0 => *cr += u.cone[0],
            21003 if self.live().len() <= 2 => *cr += u.cone[1],
            _ => {}
        }
    }

    pub(super) fn cone_mods(&self, mods: &mut Mods, i: usize, tag: &str) {
        let u = self.u(i);
        match u.lc {
            21034 => mods.dmg += u.cone[0] * u.max_energy.min(u.cone[1]),
            21013 | 20006 if tag == "ult" => mods.dmg += u.cone[0],
            21052 if self.summer.robin.present => mods.dmg += u.cone[1],
            _ => {}
        }
        if self.is_nova() {
            let mut chorus: f64 = 0.;
            let mut bloom: f64 = 0.;
            for slot in [TRI, TING] {
                let support = self.u(slot);
                match support.lc {
                    20005 => chorus = chorus.max(support.cone[0]),
                    21046 if matches!(i, TRI | TING) => bloom = bloom.max(support.cone[1]),
                    21011 if u.elem == support.elem => mods.dmg += support.cone[0],
                    _ => {}
                }
            }
            mods.atk += chorus;
            mods.cd += bloom;
        }
    }
}
