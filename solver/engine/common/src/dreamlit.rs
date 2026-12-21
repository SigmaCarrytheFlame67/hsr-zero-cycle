//! Dreamlit Actor (1334). Equip46 Ability51331 checks the caster's
//! ElationEchoPoint on OnBeforeSkillUse. Both modifiers use ReplaceByCaster,
//! so a new cast refreshes that wearer's grants only. Slots 0–3 are avatars,
//! slot 4 is an optional memosprite with an independent clock.
const SLOTS: usize = 5;
const CASTERS: usize = 4;
const TURNS: u8 = 3;

#[derive(Clone, Default, Debug)]
pub struct Dreamlit {
    // Elation then CRIT DMG. The columns identify each effect's caster.
    turns: [[u8; CASTERS]; 2 * SLOTS],
    fresh: u64,
    due: u64,
}

impl Dreamlit {
    /// Only call for a Skill or Ultimate targeting a single other ally.
    /// Take the CB snapshot before the Skill/Ultimate changes it.
    pub fn grant(
        &mut self,
        caster: usize,
        target: usize,
        held_cb: f64,
        normal_owner: usize,
        living: [bool; SLOTS],
    ) {
        if caster >= CASTERS || target >= SLOTS || target == caster || !living[target] {
            return;
        }
        self.refresh(target, caster, normal_owner);
        if held_cb >= 10.0 {
            for (i, alive) in living.into_iter().enumerate() {
                if alive {
                    self.refresh(i + SLOTS, caster, normal_owner);
                }
            }
        }
    }

    fn refresh(&mut self, row: usize, caster: usize, normal_owner: usize) {
        self.turns[row][caster] = TURNS;
        let bit = 1 << (row * CASTERS + caster);
        if row % SLOTS == normal_owner {
            self.fresh |= bit;
        }
        self.due &= !bit;
    }

    fn count(&self, row: usize) -> f64 {
        self.turns[row].iter().filter(|&&v| v > 0).count() as f64
    }

    pub fn elation(&self, actor: usize) -> f64 {
        0.16 * self.count(actor)
    }

    pub fn crit_damage(&self, actor: usize) -> f64 {
        0.12 * self.count(actor + SLOTS)
    }

    /// Call only at the end of an avatar's normal turn. Matching the
    /// simulator's normal duration rule, gains during that turn do not
    /// immediately tick and the last turn includes queued follow-ups.
    pub fn end_turn(&mut self, actor: usize) {
        for row in [actor, actor + SLOTS] {
            for (caster, turns) in self.turns[row].iter_mut().enumerate() {
                let bit = 1 << (row * CASTERS + caster);
                if *turns > 0 && self.fresh & bit == 0 {
                    if *turns == 1 {
                        self.due |= bit;
                    } else {
                        *turns -= 1;
                    }
                }
                self.fresh &= !bit;
            }
        }
    }

    /// Settle after queued actions, before the next turn.
    pub fn expire(&mut self) {
        while self.due != 0 {
            let k = self.due.trailing_zeros() as usize;
            self.due &= self.due - 1;
            let turns = &mut self.turns[k / CASTERS][k % CASTERS];
            *turns = turns.saturating_sub(1);
        }
    }

    /// E2 Silver Wolf's duration extension only affects active grants.
    pub fn extend(&mut self, actor: usize) {
        for row in [actor, actor + SLOTS] {
            for turns in &mut self.turns[row] {
                if *turns > 0 {
                    *turns = turns.saturating_add(1);
                }
            }
        }
    }

    /// A retiring summon never passes its buffs on to a fresh summon.
    pub fn summon_tick(&mut self, retire: bool) {
        for row in [SLOTS - 1, 2 * SLOTS - 1] {
            for turns in &mut self.turns[row] {
                *turns = if retire { 0 } else { turns.saturating_sub(1) };
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const NONE: usize = usize::MAX;
    const PARTY: [bool; SLOTS] = [true, true, true, true, false];

    #[test]
    fn before_snapshot_living_targets_and_threshold() {
        let mut d = Dreamlit::default();
        d.grant(1, 1, 20., NONE, PARTY); // self
        d.grant(2, 4, 20., NONE, PARTY); // absent summon
        assert_eq!(d.elation(1), 0.);
        assert_eq!(d.crit_damage(0), 0.);
        d.grant(1, 3, 9.999, NONE, PARTY);
        assert_eq!(d.elation(3), 0.16);
        assert_eq!(d.crit_damage(0), 0.);
        d.grant(1, 3, 10., NONE, PARTY);
        assert_eq!(d.elation(3), 0.16);
        assert_eq!(d.crit_damage(0), 0.12);
        assert_eq!(d.crit_damage(1), 0.12);
        assert_eq!(d.crit_damage(4), 0.);
    }

    #[test]
    fn independent_casters_turns_and_queued_refresh() {
        let mut d = Dreamlit::default();
        d.grant(3, 0, 10., NONE, PARTY);
        d.grant(1, 0, 10., 0, PARTY);
        assert_eq!(d.elation(0), 0.32);
        assert_eq!(d.crit_damage(0), 0.24);
        for _ in 0..3 {
            d.end_turn(0);
        }
        // Caster 3 has reached their final tick. A recast in the follow-up
        // window saves Elation but a low-CB recast cannot refresh CRIT DMG.
        assert_eq!(d.crit_damage(0), 0.24);
        d.grant(3, 0, 0., NONE, PARTY);
        d.expire();
        assert_eq!(d.elation(0), 0.32);
        assert_eq!(d.crit_damage(0), 0.12);
        assert_eq!(d.crit_damage(2), 0.24);
        d.end_turn(0);
        d.expire();
        assert_eq!(d.elation(0), 0.16);
        assert_eq!(d.crit_damage(0), 0.);
    }

    #[test]
    fn summon_and_extended_avatar_have_separate_clocks() {
        let mut d = Dreamlit::default();
        d.grant(3, 0, 10., NONE, [true; SLOTS]);
        d.extend(0);
        for _ in 0..3 {
            d.end_turn(0);
            d.expire();
            d.summon_tick(false);
        }
        assert_eq!(d.crit_damage(0), 0.12);
        assert_eq!(d.crit_damage(4), 0.);
        assert_eq!(d.crit_damage(1), 0.12);
        d.grant(3, 1, 10., NONE, [true; SLOTS]);
        d.summon_tick(true);
        assert_eq!(d.crit_damage(4), 0.);
    }
}
