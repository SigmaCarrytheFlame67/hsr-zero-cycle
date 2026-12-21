//! Group 1036 side 1. Reuse the established Hoolay script and data. The
//! external host additionally supports an early Aha Instant interrupting
//! Rebel, a player cleanse, and actual party control on Shadow's hits.
//! Sources: Monster_W4_Claymore_02 and Monster_XP_Elite02_01, rev 957e082a.
use super::*;
use hsr_hoolay::Hoolay;

pub(super) struct PartyHoolay;

const SHADOW: u32 = 800304016;
const CONFINED: usize = 0;
const LAYERS: usize = 4;
const REDUCED: usize = 5;
const REVELRY: usize = 6;

impl Stage for PartyHoolay {
    fn id(&self) -> u32 {
        Hoolay.id()
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        Hoolay.wave(wave)
    }
    fn wave_start(&self, b: &mut Battle) {
        b.custom.fill(0.);
        Hoolay.wave_start(b);
    }
    fn phase_start(&self, b: &mut Battle) {
        Hoolay.phase_start(b)
    }
    fn rage_spd(&self, b: &Battle, i: usize) -> f64 {
        Hoolay.rage_spd(b, i)
    }
    fn clock_event(&self, b: &mut Battle, i: usize) {
        Hoolay.clock_event(b, i)
    }
    fn after_strike(&self, b: &mut Battle, i: usize, tag: &str) {
        Hoolay.after_strike(b, i, tag)
    }
    fn after_attack(&self, b: &mut Battle, actor: usize, targets: &[usize], tag: &str) {
        if b.wave == 1 {
            if b.custom[LAYERS] > 0. && targets.iter().any(|&i| b.enemies[i].data.id == SHADOW) {
                b.custom[LAYERS] -= 1.;
            }
        } else {
            Hoolay.after_attack(b, actor, targets, tag);
        }
    }
    fn before_hit(&self, b: &mut Battle, i: usize, _: usize, tag: &str) {
        // Fleeting Veil checks BPSkill / Insert / Maze / Normal / Pursued /
        // Ultra. The released Elation skill and True copies bypass this filter.
        let e = &mut b.enemies[i];
        if e.data.id == SHADOW && !matches!(tag, "aha" | "elation" | "true") {
            e.custom[REDUCED] = e.damage_scale;
            e.damage_scale *= 0.9;
        }
    }
    fn after_hit(&self, b: &mut Battle, i: usize, actor: usize, tag: &str, damage: f64) {
        if b.wave == 2 {
            return Hoolay.after_hit(b, i, actor, tag, damage);
        }
        let e = &mut b.enemies[i];
        if e.data.id == SHADOW && e.custom[REDUCED] > 0. {
            e.damage_scale = e.custom[REDUCED];
            e.custom[REDUCED] = 0.;
        }
    }
    fn on_break(&self, b: &mut Battle, i: usize, actor: usize, element: Element) {
        let e = &mut b.enemies[i];
        match e.data.id {
            SHADOW => {
                // Shadow's AIChange adds a further 25% delay.
                e.gauge += 2500.;
                e.flag = if (2..=5).contains(&e.flag) { 4 } else { 1 };
                b.custom[LAYERS] = 0.;
            }
            _ => Hoolay.on_break(b, i, actor, element),
        }
    }
    fn on_enemy_death(&self, b: &mut Battle, i: usize, actor: i32) {
        Hoolay.on_enemy_death(b, i, actor);
    }
    fn can_act(&self, b: &Battle, slot: usize) -> bool {
        if b.wave == 2 {
            return Hoolay.can_act(b, slot);
        }
        slot >= 4 || b.custom[CONFINED + slot] == 0.
    }
    fn ally_speed_ratio(&self, b: &Battle, slot: usize) -> f64 {
        if b.wave == 1 && slot < 4 && !self.can_act(b, slot) {
            -0.1
        } else {
            0.
        }
    }
    fn cleanse(&self, b: &mut Battle, slot: usize) -> bool {
        if b.wave == 2 {
            return Hoolay.cleanse(b, slot);
        }
        if !self.can_act(b, slot) {
            b.custom[CONFINED + slot] = 0.;
            return true;
        }
        false
    }
    fn on_aha(&self, b: &mut Battle) {
        if b.wave == 1 {
            // StageAbility_Elation removes control on Elation allies before
            // their Elation skills. Other allies keep their control status.
            for actor in 0..4 {
                if b.is_elation(actor) {
                    b.custom[CONFINED + actor] = 0.;
                }
            }
        }
        Hoolay.on_aha(b);
    }
    fn on_player_turn_start(&self, b: &mut Battle, actor: usize, extra: bool) {
        Hoolay.on_player_turn_start(b, actor, extra);
    }
    fn expire_turn_control(&self, b: &mut Battle, actor: usize) {
        if b.wave == 1 && actor < 4 {
            // MCommon_Confine has a single ModifierPhase1End tick. The
            // accrued delay is already in the gauge. This turn can act.
            b.custom[CONFINED + actor] = 0.;
        }
    }
    fn on_player_turn_end(&self, b: &mut Battle, actor: usize, extra: bool) {
        Hoolay.on_player_turn_end(b, actor, extra);
    }
    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        match b.enemies[i].data.id {
            SHADOW => shadow_turn(b, i),
            _ => Hoolay.enemy_turn(b, i),
        }
    }
}

fn shadow_strike(b: &mut Battle, i: usize, label: &str, ratio: f64, energy: f64) {
    let target = b.roll_target();
    b.strike(i, label, Target::Fixed(target), ratio, energy);
    if !b.stop.is_empty() || target >= 4 || b.custom[CONFINED + target] > 0. {
        return;
    }
    let chance = 0.2 * 1.36 * (1. - b.effect_res(target));
    if chance > 0. && b.random_stream().random() < chance {
        if b.cc_immune(target) {
            b.note(format!(
                "Firewall prevents Imprisonment on {}",
                b.actor_name(target, NAMES[target])
            ));
            return;
        }
        b.custom[CONFINED + target] = 1.;
        b.adv_gauge(target, -5000.);
        b.controlled(target);
        b.note(format!(
            "Imprisonment delays {} by 50%",
            b.actor_name(target, NAMES[target])
        ));
    }
}
fn shadow_turn(b: &mut Battle, i: usize) {
    if b.enemies[i].custom[REVELRY] > 0. {
        b.enemies[i].custom[REVELRY] -= 1.;
        b.note("Decaying Shadow loses its turn to Revelry");
        return;
    }
    match b.enemies[i].flag {
        1 | 2 => {
            b.enemies[i].flag = 3;
            shadow_strike(b, i, "Fleeting Gilded Spikes", 3., 10.);
        }
        3 | 6 => {
            b.enemies[i].flag = if b.enemies[i].flag == 3 { 4 } else { 1 };
            shadow_strike(b, i, "Fleeting Punishment", 5., 15.);
        }
        4 => {
            b.enemies[i].flag = 5;
            b.custom[LAYERS] = 9.;
            b.enemies[i].gauge = 2. * FULL;
            b.note("Binding of the Golden Age grants 9 Gauge Recollection");
        }
        5 => {
            b.enemies[i].flag = 6;
            let count = b.custom[LAYERS] as usize;
            b.custom[LAYERS] = 0.;
            for _ in 0..count {
                shadow_strike(b, i, "Liberation of the Golden Age", 2.25, 5.);
                if !b.stop.is_empty() {
                    break;
                }
            }
            if count == 0 {
                b.note("Gauge Recollection is empty");
            }
        }
        _ => b.interrupt("Unmodeled Decaying Shadow decision"),
    }
    b.expire_rebel_speed(i);
}
