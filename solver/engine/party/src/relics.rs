//! King Pom-Pom relic callbacks from the project's pinned 4.7 relic_sets.json.
//! The planner already includes unconditional entries from the properties
//! arrays (including CR, elemental damage, and Poet and Musketeer speed).
use super::*;

#[derive(Clone, Default)]
pub(super) struct Relics {
    pub(super) city: hsr_common::planars::City,
    umbra: [u8; 4],
    insert: [u8; 4],
    counted: [bool; 4],
    navigator: [u8; 4],
    scholar: [bool; 4],
    messenger: [u8; 4],
    // Each caster maintains its own two-stack grant per recipient.
    sacred: [[(u8, u8); 4]; 4],
}
impl State {
    pub(super) fn gear_entry(&mut self) {
        for i in SLOTS {
            self.gear.umbra[i] = self.u(i).cone.umbra_turns as u8;
            match self.u(i).cavern {
                101 => {
                    self.spend(i, 1, false);
                }
                131 => self.gear.navigator[i] = 1,
                _ => {}
            }
        }
        self.sync_umbra();
    }

    pub(super) fn sync_umbra(&mut self) {
        let active = self.gear.umbra.iter().any(|&n| n > 0);
        for t in 0..self.enemy_count() {
            self.debuffs[t][Debuff::Umbra as usize] = if active { u16::MAX } else { 0 };
        }
    }

    // Equip41 / Ability23056 counts attacks, not individual hits.
    pub(super) fn umbra_attack(&mut self, i: usize) {
        if self.gear.counted[i] {
            return;
        }
        self.gear.counted[i] = true;
        self.gear.insert[i] += 1;
        let lc = self.u(i).cone;
        if self.gear.insert[i] >= lc.umbra_count as u8 {
            self.gear.insert[i] = 0;
            self.gear.umbra[i] = lc.umbra_turns as u8 + u8::from(self.normal_owner == i);
            self.sync_umbra();
        }
    }

    pub(super) fn gear_event(&mut self, e: &Event<'_>) {
        match *e {
            Event::Phase => self.sync_umbra(),
            Event::Attack { actor, .. } => self.gear.counted[actor] = false,
            Event::TurnStart {
                actor: i,
                extra: false,
            } => {
                self.gear.navigator[i] = self.gear.navigator[i].saturating_sub(1);
            }
            Event::TurnEnd {
                actor: i,
                extra: false,
            } => {
                self.gear.city.end_turn(i);
                if self.gear.umbra[i] > 0 {
                    self.gear.umbra[i] -= 1;
                    if self.gear.umbra[i] == 0 {
                        self.sync_umbra();
                    }
                }
                self.gear.messenger[i] = self.gear.messenger[i].saturating_sub(1);
                for (stacks, ttl) in &mut self.gear.sacred[i] {
                    *ttl = ttl.saturating_sub(1);
                    if *ttl == 0 {
                        *stacks = 0;
                    }
                }
            }
            Event::BeforeAction(act) => {
                let i = act.slot();
                let is_ult = act.0 == "ult";
                let is_skill = act.0 == "skill";
                let role = self.role(i);
                match self.u(i).cavern {
                    131 if is_skill => self.gear.navigator[i] = (self.gear.navigator[i] + 1).min(3),
                    114 if is_ult
                        && matches!(role, Role::Tingyun | Role::Huohuo | Role::Sparkle) =>
                    {
                        for j in SLOTS {
                            self.gear.messenger[j] = 1 + u8::from(self.normal_owner == j);
                        }
                    }
                    121 if (0..4).contains(&act.2)
                        && ((is_skill
                            && matches!(
                                role,
                                Role::Tingyun | Role::Sparkle | Role::Cerydra | Role::Permansor
                            ))
                            || (is_ult && role == Role::Tingyun)) =>
                    {
                        let j = act.2 as usize;
                        let (n, ttl) = &mut self.gear.sacred[j][i];
                        *n = (*n + 1).min(2);
                        *ttl = 2 + u8::from(self.normal_owner == j);
                    }
                    _ => {}
                }
            }
            Event::AfterAction(act) => {
                let i = act.slot();
                match self.u(i).cavern {
                    131 if act.0 == "ult" => {
                        self.gear.navigator[i] = self.gear.navigator[i].saturating_sub(1)
                    }
                    122 if matches!(act.0, "skill" | "ult") => {
                        self.gear.scholar[i] = act.0 == "ult"
                    }
                    _ => {}
                }
            }
            _ => {}
        }
    }

    pub(super) fn gear_mods(&self, q: Query, m: &mut Mods) {
        let i = q.actor;
        let u = self.u(i);
        let speed = self.spd[i];
        if self.cfg.timed_gear {
            m.atk += self.gear.city.attack(i);
            if self.gear.umbra[i] > 0 {
                m.atk += u.cone.umbra_atk;
            }
            if q.target.is_some() {
                m.vuln += SLOTS
                    .filter(|&j| self.gear.umbra[j] > 0)
                    .map(|j| self.u(j).cone.umbra_vuln)
                    .fold(0., f64::max);
            }
            if self.gear.messenger[i] > 0 {
                m.spd += 0.12;
            }
            let stacks: u8 = self.gear.sacred[i].iter().map(|v| v.0).sum();
            m.cd += 0.18 * f64::from(stacks);
        }
        if self.cfg.fleet {
            m.atk += 0.08
                * SLOTS
                    .filter(|&j| self.u(j).planar == 302 && self.spd[j] >= 120.)
                    .count() as f64;
        }
        match u.planar {
            301 if speed >= 120. => m.atk += 0.12,
            314 if self.cfg.izumo[i] => m.crit += 0.12,
            319 if self.max_hp[i] >= 5000. => m.cd += 0.28,
            320 if speed >= 135. => m.healing += if speed >= 180. { 0.20 } else { 0.12 },
            _ => {}
        }
        if u.cavern == 124 && u.spd < 110. {
            m.crit += if u.spd < 95. { 0.32 } else { 0.20 };
        }
        let Some(t) = q.target else { return };
        // Ability51081 checks the defender at each hit, so an implanted
        // weakness or a collapsed Ranger shield can change the result.
        match u.cavern {
            108 => {
                m.ignore += if self.weak(t, Elem::Quantum) {
                    0.20
                } else {
                    0.10
                }
            }
            112 if self.debuffs[t].iter().any(|&n| n > 0) => {
                m.crit += 0.10;
                if self.has(t, Debuff::Gravity) || self.has(t, Debuff::Imprison) {
                    m.cd += 0.20;
                }
            }
            _ => {}
        }
        let mut bonus = 0.;
        match u.cavern {
            102 if q.tag == "basic" => bonus += 0.10,
            122 if matches!(q.tag, "skill" | "ult") => {
                bonus += 0.20;
                if q.tag == "skill" && self.gear.scholar[i] {
                    bonus += 0.25;
                }
            }
            131 if matches!(q.tag, "skill" | "ult") => {
                bonus += 0.18 * f64::from(self.gear.navigator[i])
            }
            _ => {}
        }
        // Ability53061 / 53091 check live wearer CR, excluding bonuses
        // restricted to this target and bonuses restricted to this hit.
        match u.planar {
            306 if matches!(q.tag, "ult" | "fua") => {
                if self.crit_stats(i).0 + self.mods(Query::panel(i)).crit >= 0.50 {
                    bonus += 0.15;
                }
            }
            309 if matches!(q.tag, "basic" | "skill") => {
                if self.crit_stats(i).0 + self.mods(Query::panel(i)).crit >= 0.70 {
                    bonus += 0.20;
                }
            }
            311 if speed >= 135. => bonus += if speed >= 160. { 0.18 } else { 0.12 },
            328 if u.energy_cap >= 200. => bonus += ((u.energy_cap - 200.) * 0.002).min(0.32),
            _ => {}
        }
        m.dmg += bonus;
    }
}

#[cfg(feature = "parity")]
impl Relics {
    pub(super) fn snapshot(&self) -> Value {
        json!({"city":self.city.turns,"umbra":self.umbra,"insert":self.insert,"navigator":self.navigator,"scholar":self.scholar,"messenger":self.messenger,"sacred":self.sacred})
    }
}
