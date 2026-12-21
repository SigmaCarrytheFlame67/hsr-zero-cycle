//! Conditional Elation bonuses from the pinned 4.7 Equip41 and Equip47 scripts.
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

#[cfg(test)]
mod tests {
    use super::*;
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
