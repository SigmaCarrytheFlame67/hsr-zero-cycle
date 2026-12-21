//! 30126121, group 1036 floor 12 first side.
//! Enemy and event constants mirror solver/moc_data.py, revision 957e082a.
use super::*;

pub struct Hoolay;
const REBEL: EnemyDef = EnemyDef {
    id: 5013010,
    name: "Rebel",
    hp: 4085146.3185,
    atk: 625.5117,
    spd: 174.24,
    toughness: 120.,
    initial_ratio: 0.25,
    weak: &[Physical, Fire, Wind],
    res: [0., 0., 0.2, 0.2, 0., 0.2, 0.2],
    elite: true,
    kill_energy: 15.,
    ..EnemyDef::BASE
};
const SHADOW: EnemyDef = EnemyDef {
    id: 800304016,
    name: "Shadow",
    hp: 3404288.59875,
    atk: 625.5117,
    spd: 227.04,
    toughness: 100.,
    weak: &[Fire, Lightning, Wind],
    res: [0.2, 0., 0.2, 0., 0., 0.2, 0.2],
    elite: true,
    kill_energy: 15.,
    ..EnemyDef::BASE
};
const BOSS: EnemyDef = EnemyDef {
    id: 2034010,
    name: "Hoolay",
    hp: 6241195.764375,
    atk: 625.5117,
    spd: 264.,
    toughness: 240.,
    confine_res: 0.75,
    weak: &[Physical, Fire, Wind],
    res: [0., 0., 0.2, 0.2, 0., 0.2, 0.2],
    kill_energy: 20.,
    phases: 2,
    ..EnemyDef::BASE
};
pub(crate) const SABLE: EnemyDef = EnemyDef {
    id: 203201003,
    name: "Sableclaw",
    hp: 453905.14650000003,
    atk: 417.00800850390004,
    spd: 158.4,
    toughness: 30.,
    effect_res: 0.2,
    weak: &[Fire, Imaginary],
    res: [0.2, 0., 0.2, 0.2, 0.2, 0.2, 0.],
    ..EnemyDef::BASE
};
pub(crate) const ECLIPSE: EnemyDef = EnemyDef {
    id: 203202004,
    name: "Eclipse",
    weak: &[Physical, Wind],
    res: [0., 0.2, 0.2, 0.2, 0., 0.2, 0.2],
    ..SABLE
};
const WOLVES: usize = 0;
const RAGE: usize = 1;
const EVENT_SPD: f64 = 105.;
// Per-avatar slots, used on wave 2 only. Bleed instead lives on each
// Sableclaw's custom array so a second caster has an independent lifetime.
// Positive values count remaining normal starts for MCommon_FearPre.
// The resulting MCommon_Fear is a separate, dispellable hard control.
const TERROR: usize = 0;
const TERRIFIED: f64 = -1.;
const BLEED: usize = 0;

impl Stage for Hoolay {
    fn id(&self) -> u32 {
        30126121
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        match wave {
            1 => &[REBEL, SHADOW],
            _ => &[BOSS],
        }
    }
    fn wave_start(&self, b: &mut Battle) {
        b.reset_moon();
        if b.wave == 2 {
            b.custom[TERROR..TERROR + 4].fill(0.);
            b.event_clocks[WOLVES] = Some((0., EVENT_SPD));
        }
    }
    fn phase_start(&self, b: &mut Battle) {
        b.reset_moon();
    }
    fn clock_event(&self, b: &mut Battle, event: usize) {
        match event {
            WOLVES => b.spawn_wolves(),
            RAGE => b.end_moon(),
            _ => unreachable!(),
        }
    }
    fn on_aha(&self, b: &mut Battle) {
        if b.wave == 1 && !b.enemies[0].dead() {
            b.rebel_instant(0);
        }
        if b.wave == 2 {
            // StageAbility_Elation removes STAT_CTRL before the Elation skills.
            for actor in ALL {
                if b.custom[TERROR + actor] == TERRIFIED && b.is_elation(actor) {
                    b.custom[TERROR + actor] = 0.;
                }
            }
        }
    }
    fn on_break(&self, b: &mut Battle, i: usize, _: usize, _: Element) {
        if b.wave == 1 && b.enemies[i].data.id == REBEL.id {
            b.cancel_rehearsal(i);
            return;
        }
        b.remove_rage(i);
    }
    fn on_enemy_death(&self, b: &mut Battle, i: usize, _: i32) {
        if b.wave == 2 && i != 0 {
            b.end_if_unmarked();
        }
    }
    fn after_hit(&self, b: &mut Battle, i: usize, actor: usize, tag: &str, _: f64) {
        // MCommon_FearPre.OnAfterHit checks the original caster. A hit
        // against a wolf cannot remove Hoolay's Terror Grip.
        if b.wave == 2 && i == 0 && actor < 4 && tag != "summon" && b.custom[TERROR + actor] > 0. {
            b.custom[TERROR + actor] = 0.;
            b.note(format!(
                "{} dispels Terror Grip by hitting Hoolay",
                b.actor_name(actor, short(actor))
            ));
        }
    }
    fn can_act(&self, b: &Battle, actor: usize) -> bool {
        b.wave != 2 || actor >= 4 || b.custom[TERROR + actor] != TERRIFIED
    }
    fn on_player_turn_start(&self, b: &mut Battle, actor: usize, extra: bool) {
        if b.wave != 2 || extra || actor >= 4 {
            return;
        }
        let countdown = b.custom[TERROR + actor];
        if countdown == 1. {
            // MCommon_FearListener.OnListenTurnBegin consumes the marker even
            // when the ensuing STAT_CTRL is blocked. No second RES roll.
            let who = b.actor_name(actor, short(actor));
            if b.cc_immune(actor) {
                b.custom[TERROR + actor] = 0.;
                b.note(format!("{who} resists Terrified"));
            } else {
                b.custom[TERROR + actor] = TERRIFIED;
                b.note(format!("{who} becomes Terrified"));
            }
        } else {
            // The first normal turn after the skipped one removes hard
            // control before the party can issue commands. Bleed ticks on both.
            b.custom[TERROR + actor] = (countdown - 1.).max(0.);
        }
        for i in 1..b.enemies.len() {
            let wolf = &mut b.enemies[i];
            if wolf.data.id != SABLE.id || wolf.custom[BLEED + actor] <= 0. {
                continue;
            }
            wolf.custom[BLEED + actor] -= 1.;
            // MCommon_DOT_Tear uses the original ATK and the recipient's
            // Max HP, including after the original Sableclaw is defeated.
            let raw = (0.30 * b.ally_max_hp[actor]).min(5. * wolf.data.atk);
            b.receive_single(actor, raw, 0.);
            b.note(format!(
                "Sableclaw Bleed on {}",
                b.actor_name(actor, short(actor))
            ));
            if b.ally_hp[actor] <= 0. {
                b.interrupt("Ally defeated by Sableclaw Bleed");
                return;
            }
        }
    }
    fn on_player_turn_end(&self, b: &mut Battle, actor: usize, extra: bool) {
        // The Global Skill's ActivePredicate requires a surviving STAT_CTRL.
        // Huohuo's OnPhase1 can cleanse Terrified before the skip resolves.
        if !extra && !self.can_act(b, actor) {
            b.controlled(actor);
        }
    }
    fn cleanse(&self, b: &mut Battle, actor: usize) -> bool {
        if b.wave != 2 || actor >= 4 {
            return false;
        }
        // Terrified 220330102 and Bleed 30020005 are dispellable. The
        // pending Terror Grip 220330101 is not. Prefer control on a cleanse.
        if b.custom[TERROR + actor] == TERRIFIED {
            b.custom[TERROR + actor] = 0.;
            return true;
        }
        for wolf in b.enemies.iter_mut().skip(1) {
            if wolf.data.id == SABLE.id && wolf.custom[BLEED + actor] > 0. {
                wolf.custom[BLEED + actor] = 0.;
                return true;
            }
        }
        false
    }
    fn rage_spd(&self, b: &Battle, i: usize) -> f64 {
        if !b.enemies[i].enraged {
            0.
        } else if b.enemies[i].data.id != BOSS.id {
            0.3
        } else if b.phase == 1 {
            0.4
        } else {
            0.8
        }
    }
    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        let id = b.enemies[i].data.id;
        let flag = b.enemies[i].flag;
        if id == REBEL.id {
            b.rocking_rebel(i);
        } else if id == SHADOW.id {
            if b.enemies[i].custom[6] > 0. {
                b.enemies[i].custom[6] -= 1.;
                b.note("Shadow loses its turn to Revelry");
                return;
            }
            let (next, key, target, ratio, energy) = match flag {
                0 => (1, "Skill01", Target::SelfOnly, 0., 0.),
                1 | 2 => (3, "Skill02", Target::Single, 3., 10.),
                3 => (4, "Skill03", Target::Single, 5., 15.),
                4 => (5, "Skill05", Target::SelfOnly, 0., 0.),
                6 => (1, "Skill03", Target::Single, 5., 15.),
                _ => {
                    b.interrupt(&format!("Unmodeled AI branch {id}/{flag}"));
                    return;
                }
            };
            b.enemies[i].flag = next;
            b.strike(i, key, target, ratio, energy);
            b.expire_rebel_speed(i);
        } else if id == BOSS.id {
            for j in 0..2 {
                let flag = b.enemies[i].flag;
                let (next, key, target, ratio, energy) = match flag {
                    1 | 3 | 7 | 9 => (flag + 1, "Skill01", Target::Single, 2., 10.),
                    2 | 6 | 8 => (flag + 1, "Skill02", Target::Blast(1.5), 1.8, 15.),
                    4 | 10 => (
                        if flag == 4 { 1 } else { 5 },
                        "Skill03",
                        Target::All,
                        2.,
                        15.,
                    ),
                    5 => {
                        // Skill04 delays allies and wolves, then deals friendly
                        // fire to the pack without kill credit or ally Energy.
                        for a in ALL {
                            b.adv_gauge(a, -2000.);
                        }
                        if b.mem_present() {
                            b.adv_gauge(MEM, -2000.);
                        }
                        let base = b.defense_constant();
                        for wolf in b.enemies.iter_mut().skip(1).filter(|t| !t.dead()) {
                            wolf.gauge += 3000.;
                            let damage = BOSS.atk * 1000. * base / (base + wolf.data.defense)
                                * (1. - wolf.data.res[Lightning as usize])
                                * wolf.stance_factor();
                            wolf.hp = (wolf.hp - damage).max(0.);
                        }
                        (6, "Skill04", Target::All, 0.5, 0.)
                    }
                    11 | 12 => (
                        if flag == 11 { 1 } else { 5 },
                        "Skill01",
                        Target::Single,
                        2.,
                        10.,
                    ),
                    _ => {
                        b.interrupt(&format!("Unmodeled AI branch {id}/{flag}"));
                        return;
                    }
                };
                b.enemies[i].flag = next;
                b.strike(i, key, target, ratio, energy);
                b.rage_reaction(j == 0);
                if !b.stop.is_empty() {
                    break;
                }
            }
        } else {
            if id == SABLE.id {
                if b.enemies[i].enraged {
                    b.enraged_claw(i);
                } else {
                    b.strike(i, "Skill01", Target::Blast(1.8), 1.8, 10.);
                }
            } else {
                b.strike(i, "Skill01", Target::Single, 2.8, 10.);
            }
            b.rage_reaction(false);
        }
    }
    fn after_strike(&self, b: &mut Battle, i: usize, key: &str) {
        if b.wave != 2 {
            return;
        }
        let t = &mut b.enemies[i];
        if t.enraged && t.data.id == ECLIPSE.id {
            t.hp = (t.hp + 0.4 * t.data.hp).min(t.data.hp);
        }
        if b.event_clocks[RAGE].is_none() {
            b.bloodlust += 1;
        } else if key == "Skill05" {
            b.irate = 0;
        } else if b.enemies[0].enraged {
            b.irate = (b.irate + 1 + u8::from(i == 0)).min(8);
        }
    }
    fn after_attack(&self, b: &mut Battle, _actor: usize, _targets: &[usize], _tag: &str) {
        if b.irate == 0 || b.irate == 8 {
            return;
        }
        let boss = &mut b.enemies[0];
        if boss.dead() || !boss.enraged {
            return;
        }
        b.irate -= 1;
        if b.irate > 0 {
            return;
        }
        b.irate = 4;
        boss.gauge += 2500.;
        boss.toughness = (boss.toughness - 60.).max(0.);
        if boss.broken() {
            boss.gauge += 2500.;
            b.remove_rage(0);
        }
    }
}
impl Battle<'_> {
    fn spawn_wolves(&mut self) {
        let mut born = vec![];
        for delay in [0.15, 0.33].into_iter().take(self.phase as usize) {
            if self.enemies.iter().filter(|t| !t.dead()).count() >= 5 {
                break;
            }
            let rolled = self.random_stream().choice(&[SABLE.id, ECLIPSE.id]);
            let id = self
                .config
                .pins
                .wolves
                .get(self.wolves.len())
                .copied()
                .unwrap_or(rolled);
            self.wolves.push(id);
            let wolf = if id == SABLE.id { SABLE } else { ECLIPSE };
            let i = self.spawn(wolf);
            self.enemies[i].gauge = 10000. * delay;
            if self.record || self.is_external() {
                born.push(wolf.name);
            }
        }
        if self.record || self.is_external() {
            self.note(format!("Summon {}", born.join(", ")));
        }
    }
    fn reset_moon(&mut self) {
        self.bloodlust = 0;
        self.irate = 0;
        self.event_clocks[RAGE] = None;
        for t in &mut self.enemies {
            t.enraged = false;
        }
    }
    fn start_moon(&mut self) {
        self.bloodlust = 0;
        let boss = &self.enemies[0];
        if boss.broken() || boss.imprisoned() {
            self.interrupt("Unmodeled Moon Rage during control or Weakness Break");
            return;
        }
        self.moon_entries += 1;
        self.event_clocks[RAGE] = Some((10000., EVENT_SPD));
        self.event_clocks[WOLVES] = Some((10000.1, EVENT_SPD));
        for t in &mut self.enemies {
            if !t.dead() {
                t.enraged = true;
            }
        }
        self.enemies[0].gauge = 0.;
        self.enemies[0].flag = if self.phase == 2 { 5 } else { 1 };
        self.irate = 3;
        self.note("Moon Rage · 3 Irate");
    }
    fn end_moon(&mut self) {
        self.event_clocks[RAGE] = None;
        self.irate = 0;
        for t in &mut self.enemies {
            if t.dead() {
                continue;
            }
            if t.data.id == BOSS.id && t.enraged {
                t.flag = 1;
            }
            t.enraged = false;
        }
        self.note("Moon Rage ends");
    }
    fn remove_rage(&mut self, i: usize) {
        let t = &mut self.enemies[i];
        t.enraged = false;
        if t.data.id == BOSS.id {
            self.irate = 0;
            t.flag = 1;
        }
        self.end_if_unmarked();
    }
    fn end_if_unmarked(&mut self) {
        // Modifier_BattleEventAbility_Rage.OnListenModifierRemove requests
        // RageFinish as soon as no active dark-team RageMarkV2 remains.
        if self.event_clocks[RAGE].is_some() && !self.enemies.iter().any(|t| !t.dead() && t.enraged)
        {
            self.end_moon();
        }
    }
    fn lycan_debuff(&mut self, slot: usize) -> bool {
        let chance = 1.36 * (1. - self.effect_res(slot));
        chance >= 1. || (chance > 0. && self.random_stream().random() < chance)
    }
    fn enraged_claw(&mut self, i: usize) {
        let center = self.roll_target();
        let party = self.party();
        let Some(pos) = party.iter().position(|&slot| slot == center) else {
            self.interrupt("Sableclaw needs a living target");
            return;
        };
        self.strike(i, "Skill01", Target::FixedBlast(center, 1.8), 1.8, 10.);
        if !self.stop.is_empty() {
            return;
        }
        for (index, slot) in party.into_iter().enumerate() {
            if pos.abs_diff(index) > 1 {
                continue;
            }
            if slot == MEM {
                self.interrupt("Sableclaw Bleed on a summoned ally needs its own DoT clock");
                return;
            }
            if self.lycan_debuff(slot) {
                self.enemies[i].custom[BLEED + slot] = 2.;
                self.note(format!(
                    "Sableclaw inflicts Bleed on {}",
                    self.actor_name(slot, short(slot))
                ));
            }
        }
    }
    fn rage_reaction(&mut self, mid_pair: bool) {
        if self.wave != 2 || !self.stop.is_empty() {
            return;
        }
        if self.bloodlust == 6 {
            if mid_pair {
                self.interrupt("Unmodeled Moon Rage between Hoolay actions");
            } else {
                self.start_moon();
            }
        } else if self.irate == 8 {
            if mid_pair || self.enemies[0].imprisoned() {
                self.interrupt("Unmodeled Irate interrupt");
                return;
            }
            let target = self.roll_target();
            self.strike(0, "Skill05", Target::Fixed(target), 5., 15.);
            if self.stop.is_empty()
                && target < 4
                && self.custom[TERROR + target] != TERRIFIED
                && self.lycan_debuff(target)
            {
                self.custom[TERROR + target] = 2.;
                self.note(format!(
                    "Terror Grip on {}. Hit Hoolay before the second turn",
                    self.actor_name(target, short(target))
                ));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pack() -> Battle<'static> {
        let mut b = Battle::fresh(&Hoolay, Config::default(), 7, false);
        b.wave = 2;
        b.spawn(BOSS);
        b.spawn(SABLE);
        Hoolay.wave_start(&mut b);
        b.ally_hp = [20_000.; 4];
        b.ally_max_hp = b.ally_hp;
        b.energy.fill(0.);
        b.config.pins.targets = &[Some(W)];
        for n in 1..=6 {
            Hoolay.after_strike(&mut b, 0, "Skill01");
            b.rage_reaction(false);
            assert_eq!(b.bloodlust, n % 6);
        }
        assert!(b.stop.is_empty());
        assert_eq!(b.irate, 3);
        assert!(b.enemies.iter().all(|e| e.enraged));
        assert_eq!(b.event_clocks[RAGE], Some((10000., 105.)));
        b
    }
    #[test]
    fn removing_the_last_rage_mark_cancels_countdown_but_preserves_pack_delay() {
        let mut b = pack();
        let next = b.event_clocks[WOLVES];
        b.enemies[0].toughness = 60.;
        for _ in 0..3 {
            Hoolay.after_attack(&mut b, H, &[0], "skill");
        }
        assert!(b.enemies[0].broken() && !b.enemies[0].enraged);
        assert!(b.enemies[1].enraged && b.event_clocks[RAGE].is_some());
        assert_eq!(b.irate, 0);
        let mut alt = b.clone();
        Hoolay.on_break(&mut b, 1, W, Imaginary);
        alt.direct_damage(1, SABLE.hp, -1);
        alt.settle_kills();
        for state in [&mut b, &mut alt] {
            assert_eq!(state.event_clocks[WOLVES], next);
            assert_eq!(state.event_clocks[RAGE], None);
            Hoolay.after_strike(state, 0, "Skill01");
            assert_eq!(state.bloodlust, 1);
        }
    }
    #[test]
    fn sableclaw_bleed_hits_the_blast_only_lasts_two_turns_and_uses_the_hp_cap() {
        let mut b = pack();
        b.ally_max_hp[H] = 3000.;
        Hoolay.enemy_turn(&mut b, 1);
        assert!(b.stop.is_empty());
        assert_eq!(&b.enemies[1].custom[..4], &[2., 2., 2., 0.]);
        let energy = b.energy;
        assert!(energy[..3].iter().all(|e| *e > 0.) && energy[3] == 0.);
        assert!(Hoolay.cleanse(&mut b, R));
        assert!(!Hoolay.cleanse(&mut b, R));
        b.direct_damage(1, SABLE.hp, -1);
        b.settle_kills();
        let hp = b.ally_hp;
        Hoolay.on_player_turn_start(&mut b, H, true);
        assert_eq!(b.ally_hp, hp);
        for slot in ALL {
            for _ in 0..3 {
                Hoolay.on_player_turn_start(&mut b, slot, false);
            }
        }
        for (slot, raw) in [(H, 900.), (W, SABLE.atk * 5.), (R, 0.), (T, 0.)] {
            let loss = raw * 2. * 1150. / (1150. + b.config.units[slot].defense);
            assert!((b.ally_hp[slot] - hp[slot] + loss).abs() < 1e-6);
        }
        assert_eq!(b.energy, energy);
    }
    #[test]
    fn terrified_consumes_a_normal_turn_with_bleed_and_no_command() {
        let mut b = pack();
        b.config.globals.sw = true;
        b.account_wave();
        b.custom[TERROR + W] = 2.;
        Hoolay.on_player_turn_start(&mut b, W, true);
        assert_eq!(b.custom[TERROR + W], 2.);
        Hoolay.on_player_turn_start(&mut b, W, false);
        Hoolay.on_player_turn_start(&mut b, W, true);
        assert_eq!(b.custom[TERROR + W], 1.);
        b.enemies[1].custom[BLEED + W] = 2.;
        b.gauge[W] = 0.;
        b.ting.ult[W] = 2;
        b.energy[W] = b.max_energy(W);
        let prior = (b.sp, b.energy, b.ally_hp[W]);
        b.step(WAIT);
        assert!(b.stop.is_empty());
        assert_eq!(b.active, None);
        assert_eq!(b.gauge[W], 10000.);
        assert_eq!(b.ting.ult[W], 1);
        assert_eq!(b.enemies[1].custom[BLEED + W], 1.);
        assert!(b.ally_hp[W] < prior.2);
        assert_eq!((b.sp, b.energy), (prior.0, prior.1));
        assert_eq!(b.legal(), [WAIT]);
        assert!(ALL.into_iter().all(|i| b.cc_immune(i)));
        assert!(!Hoolay.can_act(&b, W));
        Hoolay.on_aha(&mut b);
        Hoolay.on_player_turn_start(&mut b, W, true);
        assert!(!Hoolay.can_act(&b, W));
        b.gauge[W] = 0.;
        b.step(WAIT);
        assert!(Hoolay.can_act(&b, W));
        assert_eq!(b.active, Some(W));
        assert!(b.legal().contains(&Action(Ult, W as i32, W as i32)));
    }

    #[test]
    fn immunity_prevents_conversion_without_leaving_a_pending_marker() {
        let mut b = pack();
        b.config.globals.sw = true;
        b.account_wave();
        b.controlled(R);
        b.account_boundary();
        b.custom[TERROR + W] = 1.;
        b.gauge[W] = 0.;
        b.step(WAIT);
        assert_eq!(b.active, Some(W));
        assert_eq!(b.custom[TERROR + W], 0.);
        assert!(Hoolay.can_act(&b, W));
        b.end_turn(W, false);
        assert!(!b.cc_immune(W));
        Hoolay.on_player_turn_start(&mut b, W, false);
        assert!(Hoolay.can_act(&b, W));
    }

    #[test]
    fn terror_grip_checks_only_hits_by_the_marked_character_against_hoolay() {
        let mut b = pack();
        b.irate = 7;
        Hoolay.after_strike(&mut b, 1, "Skill01");
        b.rage_reaction(false);
        assert!(b.stop.is_empty());
        assert_eq!(b.irate, 0);
        assert_eq!(b.custom[TERROR + W], 2.);
        assert!(!Hoolay.cleanse(&mut b, W));
        Hoolay.on_player_turn_start(&mut b, W, false);
        Hoolay.after_hit(&mut b, 1, W, "skill", 1.);
        Hoolay.after_hit(&mut b, 0, H, "ult", 1.);
        assert_eq!(b.custom[TERROR + W], 1.);
        let mut missed = b.clone();
        Hoolay.on_player_turn_start(&mut missed, W, false);
        assert!(missed.stop.is_empty());
        assert!(!Hoolay.can_act(&missed, W));
        Hoolay.after_hit(&mut missed, 0, W, "ult", 1.);
        assert!(!Hoolay.can_act(&missed, W));
        assert!(Hoolay.cleanse(&mut missed, W));
        assert!(Hoolay.can_act(&missed, W));
        Hoolay.after_hit(&mut b, 0, W, "ult", 1.);
        Hoolay.on_player_turn_start(&mut b, W, false);
        assert!(b.stop.is_empty());
        assert_eq!(b.custom[TERROR + W], 0.);
    }
}
