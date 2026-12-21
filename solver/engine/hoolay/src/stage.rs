//! Extension points for MoC encounters sharing the Nova/Welt/Trailblazer/Tingyun team.
//! Target indices are stable within a wave. Append summons with Battle::spawn.
//! Never remove a slot from the enemy vector. Set its HP to zero to retire it.
use crate::Battle;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(usize)]
pub enum Element {
    Physical,
    Fire,
    Ice,
    Lightning,
    Wind,
    Quantum,
    Imaginary,
}
pub use Element::*;

#[derive(Clone, Copy, Debug)]
pub struct EnemyDef {
    pub id: u32,
    pub name: &'static str,
    pub hp: f64,
    pub atk: f64,
    pub defense: f64,
    pub spd: f64,
    pub toughness: f64,
    pub initial_ratio: f64,
    pub effect_res: f64,
    pub confine_res: f64,
    pub weak: &'static [Element],
    /// Physical, Fire, Ice, Lightning, Wind, Quantum, Imaginary.
    pub res: [f64; 7],
    /// Set to true for enemies subject to the 10/15 Energy setting.
    pub elite: bool,
    pub kill_energy: f64,
    pub phases: u8,
}

impl EnemyDef {
    pub const BASE: Self = Self {
        id: 0,
        name: "",
        hp: 1.,
        atk: 0.,
        defense: 1150.,
        spd: 100.,
        toughness: 1.,
        initial_ratio: 1.,
        effect_res: 0.3,
        confine_res: 0.,
        weak: &[],
        res: [0.2; 7],
        elite: false,
        kill_energy: 10.,
        phases: 1,
    };
}

#[derive(Clone, Debug)]
pub struct Enemy {
    pub data: EnemyDef,
    pub hp: f64,
    pub gauge: f64,
    pub toughness: f64,
    pub flag: i32,
    pub turns: i32,
    pub phase: u8,
    pub killer: i32,
    pub burned: f64,
    pub burn_left: u8,
    pub inherited_break: bool,
    pub enraged: bool,
    /// Encounter-specific values independent of kit debuffs.
    pub custom: [f64; 8],
    /// Multiplicative damage and additive vulnerability, respectively.
    pub damage_scale: f64,
    pub vulnerability: f64,
    pub speed_bonus: f64,
    /// Held apart from encounter haste so phase scripts can clear either.
    pub(crate) party_speed: f64,
    pub(crate) party_confined: bool,
    pub locked: bool,
    pub(crate) debuffs: [u8; 5],
}
impl Enemy {
    pub fn new(data: EnemyDef) -> Self {
        Self {
            hp: data.hp,
            gauge: data.initial_ratio * 10000.,
            toughness: data.toughness,
            data,
            flag: 1,
            turns: 0,
            phase: 1,
            killer: -1,
            burned: 0.,
            burn_left: 0,
            inherited_break: false,
            enraged: false,
            custom: [0.; 8],
            damage_scale: 1.,
            vulnerability: 0.,
            speed_bonus: 0.,
            party_speed: 0.,
            party_confined: false,
            locked: false,
            debuffs: [0; 5],
        }
    }
    pub fn dead(&self) -> bool {
        self.hp <= 0.
    }
    pub fn imprisoned(&self) -> bool {
        self.party_confined || self.debuffs[crate::services::IMPRISON] != 0
    }
    pub fn broken(&self) -> bool {
        self.toughness <= 1e-7
    }
    pub fn stance_factor(&self) -> f64 {
        if self.broken() || self.inherited_break {
            1.
        } else {
            0.9
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub enum Target {
    Single,
    /// Adjacent unit ratio as a fraction of ATK, independent of the primary ratio.
    Blast(f64),
    All,
    Fixed(usize),
    FixedBlast(usize, f64),
    SelfOnly,
}

/// Extras may override the default two-wave schedule, second-wave boss in slot zero.
/// AI handlers run after Burn, Toughness recovery and the increment of the turn count.
/// Debuffs expire after the handler returns. Uncertain cases may set b.stop directly.
pub trait Stage: Sync {
    fn id(&self) -> u32;
    fn level(&self) -> u8 {
        95
    }
    fn instant_base(&self) -> f64 {
        9398.516
    }
    fn pl_per_ult(&self) -> i32 {
        5
    }
    fn basic_bonus(&self) -> f64 {
        0.
    }
    fn on_aha(&self, _b: &mut Battle) {}
    fn after_aha(&self, _b: &mut Battle) {}
    fn can_crit(&self, _b: &Battle, _i: usize, _actor: usize) -> bool {
        true
    }
    fn break_effect_bonus(&self, _b: &Battle, _actor: usize) -> f64 {
        0.
    }
    fn ally_atk_ratio(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    fn ally_def_ratio(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    fn ally_vulnerability(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    fn ally_dmg_bonus(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    fn ally_err_bonus(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    /// Fraction of max HP which can be restored by healing.
    fn ally_hp_limit(&self, _b: &Battle, _slot: usize) -> f64 {
        1.
    }
    /// Additive speed adjustment as a fraction of base SPD.
    fn ally_speed_ratio(&self, _b: &Battle, _slot: usize) -> f64 {
        0.
    }
    fn can_act(&self, _b: &Battle, _slot: usize) -> bool {
        true
    }
    /// Dispel one removable debuff on an avatar if available.
    fn cleanse(&self, _b: &mut Battle, _slot: usize) -> bool {
        false
    }
    fn before_hit(&self, _b: &mut Battle, _i: usize, _actor: usize, _tag: &str) {}
    fn after_strike(&self, _b: &mut Battle, _i: usize, _key: &str) {}
    fn rage_spd(&self, _b: &Battle, _i: usize) -> f64 {
        0.
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef];
    /// Return live enemy indices in combat order. Implementations should
    /// read b.enemies directly because b.live_targets() delegates here.
    fn formation(&self, b: &Battle) -> Vec<usize> {
        b.enemies
            .iter()
            .enumerate()
            .filter_map(|(i, e)| (!e.dead()).then_some(i))
            .collect()
    }
    fn enemy_turn(&self, b: &mut Battle, i: usize);
    fn wave_start(&self, _b: &mut Battle) {}
    fn phase_start(&self, _b: &mut Battle) {}
    fn on_break(&self, _b: &mut Battle, _i: usize, _actor: usize, _element: Element) {}
    /// Called once when a lethal hit has settled. Excludes phase transitions.
    fn on_enemy_death(&self, _b: &mut Battle, _i: usize, _actor: i32) {}
    /// For scripted redirects or secondary damage, return the amount remaining on target i.
    /// Use b.direct_damage for secondary damage to avoid calling this hook recursively.
    fn on_damage(&self, _b: &mut Battle, _i: usize, _actor: i32, damage: f64) -> f64 {
        damage
    }
    /// Explicit damage type for attacks attributed to a playable Elation unit.
    fn on_packet(
        &self,
        b: &mut Battle,
        i: usize,
        actor: usize,
        damage: f64,
        _elation: bool,
    ) -> f64 {
        self.on_damage(b, i, actor as i32, damage)
    }
    /// True damage recorded from other targets may resolve into a shield,
    /// even when that same shield would prevent earning a new recording.
    fn on_true_packet(&self, b: &mut Battle, i: usize, actor: usize, damage: f64) -> f64 {
        self.on_packet(b, i, actor, damage, false)
    }
    fn permits_hit_copy(&self, _b: &Battle, _i: usize) -> bool {
        true
    }
    fn after_hit(&self, _b: &mut Battle, _i: usize, _actor: usize, _tag: &str, _damage: f64) {}
    fn after_attack(&self, _b: &mut Battle, _actor: usize, _targets: &[usize], _tag: &str) {}
    fn on_player_turn_start(&self, _b: &mut Battle, _actor: usize, _extra: bool) {}
    /// Only the normal owner's Phase1End. Start-of-turn cleanses may have
    /// removed an expiring control before this point.
    fn expire_turn_control(&self, _b: &mut Battle, _actor: usize) {}
    fn on_player_turn_end(&self, _b: &mut Battle, _actor: usize, _extra: bool) {}
    fn on_ultimate(&self, _b: &mut Battle, _actor: usize) {}
    fn on_skill(&self, _b: &mut Battle, _actor: usize) {}
    fn clock_event(&self, _b: &mut Battle, _event: usize) {}
    fn foes_finished(&self, b: &Battle) -> bool {
        if b.wave == 1 {
            b.enemies.iter().all(Enemy::dead)
        } else {
            b.enemies[0].dead() && !b.change_bar
        }
    }
    fn barrier(&self, _b: &Battle) -> f64 {
        0.
    }
    fn enemy_hp(&self, b: &Battle) -> f64 {
        if b.wave == 1 {
            b.enemies.iter().map(|t| t.hp).sum()
        } else {
            b.enemies[0].hp
        }
    }
    fn remaining(&self, b: &Battle) -> f64 {
        let boss = self.wave(2)[0];
        if b.wave == 1 {
            f64::from(boss.phases) * boss.hp + b.enemies.iter().map(|e| e.hp).sum::<f64>()
        } else {
            b.enemies[0].hp + f64::from(boss.phases.saturating_sub(b.phase)) * boss.hp
        }
    }
}
