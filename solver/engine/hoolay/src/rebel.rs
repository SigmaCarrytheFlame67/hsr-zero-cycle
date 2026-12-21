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
        // OneMore is granted at OnPhase1. During Aim the controller is
        // absent. Confine expires later at ModifierPhase1End, so a retried
        // Skill042 restores the controller too late for this turn's bonus.
        let charging = self.enemies[i].flag == 4;
        let retry = charging && self.enemies[i].custom[ARMED] != 0.;
        if retry {
            self.interrupt_rehearsal(i);
        }
        let actions = if charging { 1 } else { 2 };
        for step in 0..actions {
            let next = match self.enemies[i].flag {
                1 => {
                    self.strike(
                        i,
                        "Skill01",
                        Target::FixedBlast(party[party.len() - 2], 2.8),
                        2.8,
                        10.,
                    );
                    3
                }
                // Flag 3 with an unused OneMore sweeps and retains flag 3.
                // The second decision then charges instead of sweeping.
                2 | 3 if step == 0 => {
                    self.strike(
                        i,
                        "Sweep the Right!",
                        Target::FixedBlast(party[1], 2.8),
                        2.8,
                        10.,
                    );
                    if self.enemies[i].flag == 2 {
                        5
                    } else {
                        3
                    }
                }
                3 => {
                    self.strike(i, "Skill03", Target::SelfOnly, 0., 0.);
                    4
                }
                4 => {
                    self.strike(i, "Time to Rock!", Target::All, 5., 20.);
                    2
                }
                5 => {
                    self.get_hyped(i);
                    1
                }
                _ => {
                    self.interrupt("Unsupported Rocking Rebel decision");
                    return;
                }
            };
            if !self.stop.is_empty() {
                return;
            }
            self.enemies[i].flag = next;
        }
        let e = &mut self.enemies[i];
        // Skill042's vulnerability has no LifeStepImmediately. A retry
        // after turn start misses this turn's duration check.
        if !retry && e.custom[EXPOSED] > 0. {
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
        Hoolay.on_break(&mut b, 0, H, Fire);
        Hoolay.on_break(&mut b, 0, H, Fire);
        assert_eq!(b.points, 10);
        assert_eq!(b.enemies[0].flag, 2);
        assert_eq!(b.enemies[0].custom[ARMED], 0.);
        assert_eq!(b.enemies[0].vulnerability, 0.4);
        assert_eq!(b.enemies[0].custom[EXPOSED], 2.);
    }

    #[test]
    fn expiring_control_retries_once_without_a_retroactive_extra_action() {
        let mut b = Battle::fresh(&Hoolay, Config::default(), 1, false);
        b.start_wave(1);
        b.ally_hp = [50_000.; 4];
        b.enemy_turn(0);
        b.enemies[0].debuffs[services::IMPRISON] = 1;
        Hoolay.on_aha(&mut b);
        Hoolay.on_aha(&mut b);
        b.energy.fill(0.);
        let hp = b.enemies[1].hp;
        b.enemy_turn(0);
        assert!(b.stop.is_empty(), "{}", b.stop);
        assert_eq!(b.points, 10);
        assert_eq!(b.enemies[0].flag, 5);
        assert_eq!(b.enemies[0].custom[ARMED], 0.);
        assert_eq!(b.enemies[0].custom[EXPOSED], 2.);
        assert_eq!(b.enemies[0].vulnerability, 0.4);
        assert_eq!(b.enemies[1].hp, hp);
        assert!(!b.enemies[0].imprisoned());
        for i in ALL {
            let expected = if i == T {
                0.
            } else {
                10. * b.config.units[i].err
            };
            assert!((b.energy[i] - expected).abs() < 1e-8);
        }
        // Next natural turn receives OneMore, so Skill05 and Skill01 run.
        b.enemy_turn(0);
        assert_eq!(b.points, 20);
        assert!(b.enemies[1].hp < hp);
        assert_eq!(b.enemies[0].flag, 3);
        assert_eq!(b.enemies[0].custom[EXPOSED], 1.);
        b.enemy_turn(0);
        assert_eq!(b.enemies[0].flag, 4);
        assert_eq!(b.enemies[0].vulnerability, 0.);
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
