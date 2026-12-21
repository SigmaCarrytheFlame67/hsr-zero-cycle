//! Weakness Break on the external party path. Base and gauge constants come
//! from 4.7 AvatarBreakDamage and GameCoreConstValue. The external host
//! supplies the breaker's scaled mitigation and Break Effect.
//! https://wikiwiki.jp/star-rail/ダメージ計算式#break_adddot
//! https://hsr.keqingmains.com/misc/speed-guide/
use super::*;

#[derive(Clone, Copy)]
struct Effect {
    actor: usize,
    target: usize,
    element: Element,
    turns: u8,
    stacks: u8,
    fresh: bool,
    tick: f64,
}

#[derive(Clone, Default)]
pub(super) struct Afflictions(Vec<Effect>);
impl Afflictions {
    pub fn apply(&mut self, b: &mut Battle, hit: &HitPacket<'_>, be: f64) {
        let HitPacket {
            actor,
            target,
            element,
            break_mitigation,
            ..
        } = *hit;
        let enemy = &b.enemies[target];
        if enemy.dead() {
            return;
        }
        let data = enemy.data;
        // Yabuli has STAT_CTRL 1.00, while her opening enemies have no
        // special resistance. The other shipped nodes also use the same
        // Confine, Freeze and Entangle resistance on each actor.
        let crowd_control = matches!(element, Ice | Quantum | Imaginary);
        let resistance = if crowd_control { data.confine_res } else { 0. };
        let accuracy = b.bridge.host.as_ref().unwrap().effect_hit_rate(actor);
        let chance = 1.5 * (1. + accuracy) * (1. - data.effect_res) * (1. - resistance);
        if chance <= 0. || (chance < 1. && b.random_stream().random() >= chance) {
            return;
        }
        let elite = data.elite || data.kill_energy >= 20.;
        let base = 3767.5535;
        let factor = 0.5 + data.toughness / 40.;
        let (turns, mut stacks, raw) = match element {
            Physical => (
                2,
                1,
                (data.hp * if elite { 0.07 } else { 0.16 }).min(2. * base * factor),
            ),
            Fire => (2, 1, base),
            Lightning => (2, 1, 2. * base),
            Wind => (2, if elite { 3 } else { 1 }, base),
            Ice => (1, 1, base),
            Quantum => {
                b.enemies[target].gauge += 2000. * (1. + be);
                (1, 1, 0.6 * base * factor)
            }
            Imaginary => {
                b.enemies[target].gauge += 3000. * (1. + be);
                b.enemies[target].debuffs[services::IMPRISON] = 1;
                return;
            }
        };
        self.0.retain(|effect| {
            if effect.target != target || effect.element != element {
                return true;
            }
            if element == Wind {
                stacks = (stacks + effect.stacks).min(5);
            }
            false
        });
        self.0.push(Effect {
            actor,
            target,
            element,
            turns,
            stacks,
            fresh: true,
            tick: raw * (1. + be) * break_mitigation,
        });
    }

    pub fn after_attack(&mut self, targets: &[usize]) {
        for effect in &mut self.0 {
            if effect.element != Quantum || !targets.contains(&effect.target) {
                continue;
            }
            if effect.fresh {
                effect.fresh = false;
            } else {
                effect.stacks = (effect.stacks + 1).min(5);
            }
        }
    }

    pub fn reset_bar(&mut self) {
        self.0.retain(|e| e.target != 0);
    }

    /// Resolve statuses before Toughness recovery. DoT snapshots the original
    /// mitigation but rechecks broken stance and routes through live shields.
    pub fn skip_turn(&mut self, b: &mut Battle, target: usize) -> bool {
        let mut frozen = false;
        for effect in &mut self.0 {
            if effect.target != target || b.enemies[target].dead() {
                continue;
            }
            frozen |= effect.element == Ice;
            let value = effect.tick * f64::from(effect.stacks) * b.enemies[target].stance_factor();
            let loss = b.stage.on_packet(b, target, effect.actor, value, false);
            let before = b.enemies[target].hp;
            b.direct_damage(target, loss, effect.actor as i32);
            b.bridge.host.as_mut().unwrap().break_tick(
                effect.actor,
                target,
                value,
                (before - b.enemies[target].hp).max(0.),
                b.enemies[target].data.hp,
            );
            effect.turns -= 1;
            b.note(format!(
                "{} · {:?} Break effect",
                b.enemies[target].data.name, effect.element
            ));
        }
        self.0
            .retain(|e| e.turns > 0 && !b.enemies[e.target].dead());
        b.settle_kills();
        if b.enemies[target].dead() || !b.stop.is_empty() {
            return true;
        }
        if frozen {
            b.enemies[target].gauge = 5000.;
            b.note(format!(
                "{} thaws and skips a turn",
                b.enemies[target].data.name
            ));
        }
        frozen
    }
}
