//! Shared Rocking Rebel AI, Monster_W4_Claymore_02, skills 501301001–05.
//! Both 1036 and 1037 use template 5013010 with different HP scaling.
use super::*;

const FRENZY: usize = 0;
const EXPOSED: usize = 1;
const ARMED: usize = 2;
const REVELRY: usize = 6;
const HASTE: usize = 7;

impl Battle<'_> {
    pub fn rebel_instant(&mut self, i: usize) {
        let e = &mut self.enemies[i];
        e.custom[FRENZY] = 1.;
        if e.flag == 4 && !e.broken() {
            if e.imprisoned() {
                // Aim sets MDF_Trigger before requesting Skill042. Control
                // aborts that insert and resets MDF_Insert only. Another
                // Instant in the same charge cannot queue another reward.
                e.custom[ARMED] = 1.;
                self.note(
                    "Rebel's Aha interruption waits for Imprisonment to end or Weakness Break",
                );
                return;
            }
            self.interrupt_rehearsal(i);
        }
    }
    fn interrupt_rehearsal(&mut self, i: usize) {
        let e = &mut self.enemies[i];
        e.custom[ARMED] = 0.;
        e.flag = 2;
        e.vulnerability = 0.4;
        e.custom[EXPOSED] = 2.;
        self.points += 10;
        self.note("Aha interrupts Performance Rehearsal, +10 Punchline and +40% damage taken");
    }
    pub fn cancel_rehearsal(&mut self, i: usize) {
        // Aim.OnBeingBreak pays the bonus only if MDF_Trigger was set.
        // Aim.OnDestroy then restores OneMorePerTurn and sets AIFlag=2.
        if self.enemies[i].flag == 4 {
            if self.enemies[i].custom[ARMED] != 0. {
                self.interrupt_rehearsal(i);
            } else {
                self.enemies[i].flag = 2;
            }
        }
    }
    pub fn rocking_rebel(&mut self, i: usize) {
        let party = self.party();
        if party.len() < 2 {
            self.interrupt("Too few allies to sweep");
            return;
        }
        match self.enemies[i].flag {
            1 => {
                self.strike(
                    i,
                    "Skill01",
                    Target::FixedBlast(party[party.len() - 2], 2.8),
                    2.8,
                    10.,
                );
                if !self.stop.is_empty() {
                    return;
                }
                // OneMore expires after the first sweep. Flag 3 now
                // charges Skill03 and removes OneMorePerTurn until Aim ends.
                self.strike(i, "Skill03", Target::SelfOnly, 0., 0.);
                self.enemies[i].flag = 4;
            }
            4 if self.enemies[i].custom[ARMED] != 0. => {
                // The last control removal retries a MonsterBuffSelf insert.
                // Its order relative to a due natural action is unverified.
                self.interrupt("Rebel's control recovery overlaps its natural turn");
                return;
            }
            4 => {
                self.strike(i, "Time to Rock!", Target::All, 5., 20.);
                self.cancel_rehearsal(i);
            }
            2 => {
                self.strike(
                    i,
                    "Sweep the Right!",
                    Target::FixedBlast(party[1], 2.8),
                    2.8,
                    10.,
                );
                if !self.stop.is_empty() {
                    return;
                }
                self.get_hyped(i);
                self.enemies[i].flag = 1;
            }
            _ => self.interrupt("Unsupported Rocking Rebel decision"),
        }
        let e = &mut self.enemies[i];
        if e.custom[EXPOSED] > 0. {
            e.custom[EXPOSED] -= 1.;
            if e.custom[EXPOSED] == 0. {
                e.vulnerability = 0.;
            }
        }
    }
    fn get_hyped(&mut self, i: usize) {
        if self.enemies[i].custom[FRENZY] == 0. {
            for j in self.live_targets() {
                if j == i {
                    continue;
                }
                let target = &mut self.enemies[j];
                if target.custom[HASTE] == 0. {
                    target.speed_bonus += 0.5;
                }
                target.custom[HASTE] = 1.;
            }
            self.note("Get Hyped! increases the other enemies' SPD");
            return;
        }
        // Skill052 is the Frenzied Rendition variant. On these two
        // openings no other enemy is Imaginary-weak.
        let raw = 0.1 * self.enemies[i].data.hp;
        let c = self.defense_constant();
        for j in self.live_targets() {
            if j == i {
                continue;
            }
            let e = &self.enemies[j];
            let damage = raw * c / (c + e.data.defense)
                * (1. - e.data.res[Imaginary as usize])
                * (1. + e.vulnerability)
                * e.stance_factor();
            self.direct_damage(j, damage, -1);
            if !self.enemies[j].dead() && self.random_stream().random() < 0.5 {
                self.enemies[j].custom[REVELRY] = 1.;
            }
        }
        self.points += 10;
        self.enemies[i].custom[FRENZY] = 0.;
        self.note("Get Hyped! hits the other enemies and grants 10 Punchline");
    }
    pub fn expire_rebel_speed(&mut self, i: usize) {
        let target = &mut self.enemies[i];
        if target.custom[HASTE] > 0. {
            target.custom[HASTE] -= 1.;
            if target.custom[HASTE] == 0. {
                target.speed_bonus -= 0.5;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn imprisoned_rehearsal_waits_and_break_pays_the_armed_bonus_only_once() {
        let mut b = Battle::fresh(&Hoolay, Config::default(), 1, false);
        b.start_wave(1);
        b.ally_hp = [50_000.; 4];
        b.enemy_turn(0);
        b.enemies[0].debuffs[services::IMPRISON] = 1;
        Hoolay.on_aha(&mut b);
        Hoolay.on_aha(&mut b);
        assert!(b.stop.is_empty());
        assert_eq!(b.enemies[0].flag, 4);
        assert_eq!(b.points, 0);
        assert_eq!(b.enemies[0].vulnerability, 0.);
        let mut overlap = b.clone();
        overlap.enemy_turn(0);
        assert!(overlap.stop.contains("control recovery"));
        assert_eq!(overlap.points, 0);
        Hoolay.on_break(&mut b, 0, H, Fire);
        Hoolay.on_break(&mut b, 0, H, Fire);
        assert_eq!(b.points, 10);
        assert_eq!(b.enemies[0].flag, 2);
        assert_eq!(b.enemies[0].custom[ARMED], 0.);
        assert_eq!(b.enemies[0].vulnerability, 0.4);
        assert_eq!(b.enemies[0].custom[EXPOSED], 2.);
    }

    #[test]
    fn rehearsal_has_distinct_charge_release_break_and_aha_outcomes() {
        let mut b = Battle::fresh(&Hoolay, Config::default(), 1, false);
        b.start_wave(1);
        b.ally_hp = [50_000.; 4];
        b.energy.fill(0.);
        b.enemy_turn(0);
        assert_eq!(b.enemies[0].flag, 4);
        assert_eq!(b.energy[H], 0.);
        let (mut broken, mut bonus) = (b.clone(), b.clone());
        let before = b.energy;
        b.enemy_turn(0);
        for a in ALL {
            assert!((b.energy[a] - before[a] - 20. * b.config.units[a].err).abs() < 1e-7);
        }
        assert_eq!(b.enemies[0].flag, 2);
        Hoolay.on_break(&mut broken, 0, H, Fire);
        broken.enemy_turn(0);
        assert_eq!(broken.enemies[0].flag, 1);
        assert_eq!(broken.points, 0);
        assert_eq!(broken.enemies[1].speed_bonus, 0.5);
        assert_eq!(broken.energy[T], before[T]);
        broken.enemy_turn(1);
        assert_eq!(broken.enemies[1].speed_bonus, 0.);
        Hoolay.on_aha(&mut bonus);
        assert_eq!(bonus.points, 10);
        assert_eq!(bonus.enemies[0].vulnerability, 0.4);
        let hp = bonus.enemies[1].hp;
        bonus.enemy_turn(0);
        assert!(bonus.enemies[1].hp < hp);
        assert_eq!(bonus.points, 20);
        assert_eq!(bonus.enemies[0].custom[FRENZY], 0.);
        bonus.enemy_turn(0);
        assert_eq!(bonus.enemies[0].flag, 4);
        assert_eq!(bonus.enemies[0].vulnerability, 0.);
        assert!(bonus.stop.is_empty());
    }
}
