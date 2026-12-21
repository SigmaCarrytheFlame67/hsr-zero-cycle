//! Conditional planar bonuses from the pinned 4.7 Equip41 and Equip47 scripts.
//! Each wearer has an independent flag. A combat snapshot owns its own flags.
#[derive(Clone, Copy, Debug, Default)]
pub struct Punklorde {
    watch: u8,
    tier: [u8; 4],
}

impl Punklorde {
    pub fn new(active: [bool; 4]) -> Self {
        let watch = (0..4).fold(0, |m, i| m | ((active[i] as u8) << i));
        Self {
            watch,
            tier: [0; 4],
        }
    }

    pub fn pending(&self) -> u8 {
        self.watch
    }

    /// Return true when the lower tier has just activated. The extra CD can
    /// itself raise Elation, so a caller may need one further threshold check.
    pub fn observe(&mut self, i: usize, elation: f64) -> bool {
        if self.watch & (1 << i) == 0 {
            return false;
        }
        if elation + 1e-9 >= 0.80 {
            self.tier[i] = 32;
            self.watch &= !(1 << i);
        } else if elation + 1e-9 >= 0.40 && self.tier[i] == 0 {
            self.tier[i] = 20;
            return true;
        }
        false
    }

    pub fn crit_damage(&self, i: usize) -> f64 {
        self.tier[i] as f64 / 100.
    }
}

/// Only OnEnterBattle checks God's Moment of Joy. Later increases do not
/// retroactively grant an advance, nor does an HP or wave change repeat it.
pub fn joy_advance(elation: f64) -> f64 {
    if elation + 1e-9 >= 0.40 {
        4000.
    } else {
        0.
    }
}

/// Equip41, Ability53261. The personal ATK bonus is applied at
/// OnBeforeAttack for Insert attacks. The party CD on defeat has a
/// separate battle lifetime. A multi-hit attack refreshes the same grant.
#[derive(Clone, Copy, Debug, Default)]
pub struct City {
    pub turns: [u8; 4],
}
impl City {
    pub fn trigger(&mut self, i: usize, normal: usize) {
        self.turns[i] = 2 + u8::from(i == normal);
    }
    pub fn end_turn(&mut self, i: usize) {
        self.turns[i] = self.turns[i].saturating_sub(1);
    }
    pub fn attack(&self, i: usize) -> f64 {
        if self.turns[i] > 0 {
            0.24
        } else {
            0.
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn city_grants_two_turns_per_wearer_and_replaces_the_previous_grant() {
        let mut c = City::default();
        c.trigger(1, 4);
        let frozen = c;
        c.trigger(2, 2);
        for _ in 0..10 {
            c.trigger(1, 4);
        }
        assert_eq!(c.turns, [0, 2, 3, 0]);
        c.end_turn(2);
        c.end_turn(1);
        assert_eq!(c.attack(1), 0.24);
        c.end_turn(1);
        assert_eq!(c.attack(1), 0.);
        assert_eq!(c.attack(2), 0.24);
        assert_eq!(frozen.turns, [0, 2, 0, 0]);
    }
    #[test]
    fn tiers_never_drop_or_stack_and_belong_to_their_branch() {
        let mut p = Punklorde::new([true, false, true, false]);
        p.observe(0, 0.39999);
        p.observe(1, 4.);
        assert_eq!(p.crit_damage(0), 0.);
        assert_eq!(p.crit_damage(1), 0.);
        assert!(p.observe(0, 0.4));
        p.observe(0, 0.);
        p.observe(2, 0.81);
        let old = p;
        assert_eq!(p.pending(), 1);
        assert_eq!(p.crit_damage(0), 0.2);
        assert_eq!(p.crit_damage(2), 0.32);
        p.observe(0, 0.8);
        p.observe(0, 0.4);
        assert_eq!(p.crit_damage(0), 0.32);
        assert_eq!(p.pending(), 0);
        assert_eq!(old.crit_damage(0), 0.2);
        assert_eq!(joy_advance(0.39999), 0.);
        assert_eq!(joy_advance(0.4), 4000.);
    }
}
