//! King Pom-Pom uses target 0 for the King and 1..=4 for the Daybreaks.
//! Equip40 MEquip_21064_Sub (ReplaceByCaster) lives on each enemy. A
//! refresh replaces that wearer's timer only. A new phase has new targets.
//! Memory of Chaos keeps the same counters on its dynamic enemy records.

#[derive(Clone, Copy, Default, Debug)]
pub struct KingMushy {
    turns: [[u8; 4]; 5],
}

impl KingMushy {
    pub fn grant(&mut self, targets: impl IntoIterator<Item = usize>, wearer: usize, turns: u8) {
        for t in targets {
            self.turns[t][wearer] = turns;
        }
    }

    pub fn end_turn(&mut self, target: usize) {
        for duration in &mut self.turns[target] {
            *duration = duration.saturating_sub(1);
        }
    }

    pub fn casters(&self, target: usize) -> impl Iterator<Item = usize> + '_ {
        (0..4).filter(move |&i| self.turns[target][i] != 0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_enemy_and_wearer_has_an_independent_clock() {
        let mut d = KingMushy::default();
        d.grant([0, 1, 3], 0, 2);
        d.grant([0, 1, 3], 2, 2);
        d.end_turn(1);
        d.grant([0, 1, 3], 2, 2);
        d.end_turn(1);
        assert_eq!(d.casters(1).collect::<Vec<_>>(), [2]);
        assert_eq!(d.casters(0).collect::<Vec<_>>(), [0, 2]);
        assert_eq!(d.casters(2).count(), 0);
        d.end_turn(1);
        d.end_turn(0);
        d.end_turn(0);
        assert_eq!(d.casters(1).count(), 0);
        assert_eq!(d.casters(0).count(), 0);
        assert_eq!(d.casters(3).collect::<Vec<_>>(), [0, 2]);
    }
}
