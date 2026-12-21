//! Survival of the Fittest, floor 12 side 2, stage 30126122.
//! The ceremony has no ordinary boss clock. The two timed actions come
//! from BattleEventConfig 20041 and 20062, independently of the boss.
use super::*;
use hsr_hoolay::Element;

pub(super) struct Yabuli;
const SUMMON_CLOCK: usize = 0;
const IMBALANCE_CLOCK: usize = 2;
const LYSIS_SPEED: f64 = 100.;
const LOCK: usize = 0;
const SHIELD: usize = 1;
const CHARGE: usize = 2;
const SIGN: usize = 3;
const EYES: usize = 4;
const BUFF: usize = 5;
const BUFF_TURNS: usize = 6;
const STACKS: usize = 7; // four avatar slots
const LIFE: usize = 11;
const DIRTY: usize = 15;
const SLOW: usize = 19;
const SLOW_LIFE: usize = 1; // boss slots 1..=4 persist across the phase
const POSITION: usize = 0; // Each Germ's own custom array.

// Wave 1 uses separate state for marks and eagle decision flags.
const AQUILA: usize = 0;
const ORONYX: usize = 5;
const USED_EAGLE: usize = 10;
const LAST_BLESSING: usize = 11;
const STORMRIDE: usize = 7; // Per-enemy custom array

impl Stage for Yabuli {
    fn id(&self) -> u32 {
        30126122
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        if wave == 1 {
            &[PEGASUS, NOONTIDE]
        } else {
            &[YABULI]
        }
    }

    fn formation(&self, b: &Battle) -> Vec<usize> {
        if b.wave == 1 {
            by_position(b, |e| {
                if e.data.id == PEGASUS.id {
                    -20
                } else {
                    e.custom[POSITION] as i32
                }
            })
        } else {
            by_position(b, |e| e.custom[POSITION] as i32)
        }
    }

    fn wave_start(&self, b: &mut Battle) {
        b.custom.fill(0.);
        if b.wave == 1 {
            b.custom[LAST_BLESSING] = -1000.;
        } else {
            b.enemies[0].gauge = DORMANT;
            b.custom[SIGN] = -1.;
            b.event_clocks[SUMMON_CLOCK] = Some((0., LYSIS_SPEED));
        }
    }

    fn phase_start(&self, b: &mut Battle) {
        let e = &mut b.enemies[0];
        e.data.hp = YABULI.hp * skill(503401005).p[5];
        e.hp = e.data.hp;
        e.gauge = 0.;
        e.speed_bonus = 0.;
        e.locked = false;
        b.custom[LOCK] = 0.;
        b.custom[SHIELD] = 0.;
        b.custom[CHARGE] = 0.;
        b.custom[EYES] = 0.;
        b.event_clocks[SUMMON_CLOCK] = Some((0., LYSIS_SPEED));
        b.event_clocks[IMBALANCE_CLOCK] = None;
        for j in living(b, GERM.id).collect::<Vec<_>>() {
            b.enemies[j].flag = 1;
        }
    }

    fn barrier(&self, b: &Battle) -> f64 {
        if b.wave == 2 {
            b.custom[SHIELD]
        } else {
            0.
        }
    }

    fn remaining(&self, b: &Battle) -> f64 {
        // Include active and future barriers, so the planner ranks shield
        // damage as progress even on frames when the HP bar is unchanged.
        let future = YABULI.hp * skill(503401005).p[5] * (1. + barrier(2).capacity);
        if b.wave == 1 {
            return b.enemies.iter().map(|e| e.hp).sum::<f64>()
                + YABULI.hp * (1. + barrier(1).capacity)
                + future;
        }
        let boss = &b.enemies[0];
        let shield = if b.custom[LOCK] < 2. {
            boss.data.hp * barrier(b.phase).capacity
        } else {
            b.custom[SHIELD]
        };
        boss.hp + shield + if b.phase == 1 { future } else { 0. }
    }

    fn clock_event(&self, b: &mut Battle, event: usize) {
        match event {
            SUMMON_CLOCK => summon_germs(b),
            IMBALANCE_CLOCK => imbalance(b),
            _ => b.interrupt("Unknown Yabuli clock"),
        }
    }

    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        if b.wave == 1 {
            opening_turn(b, i);
            if b.enemies[i].custom[STORMRIDE] > 0. {
                b.enemies[i].custom[STORMRIDE] -= 1.;
                b.enemies[i].gauge = 0.;
                b.note("Stormride advances its owner's next turn");
            }
            return;
        }
        if i == 0 {
            begin_barrier(b);
            if b.phase == 1 {
                b.enemies[i].gauge = DORMANT;
            } else {
                boss_turn(b);
            }
        } else {
            germ_turn(b, i);
        }
    }

    fn on_break(&self, b: &mut Battle, i: usize, _: usize, _: Element) {
        if b.wave == 1 {
            let e = &mut b.enemies[i];
            if e.data.id == PEGASUS.id {
                e.flag = match e.flag {
                    2 | 5 => e.flag - 1,
                    3 => 4,
                    _ => e.flag,
                };
            } else if e.data.id == NOONTIDE.id {
                e.flag = match e.flag {
                    2 | 4 => e.flag - 1,
                    5 => 1,
                    _ => e.flag,
                };
            }
        }
    }

    fn on_damage(&self, b: &mut Battle, i: usize, actor: i32, damage: f64) -> f64 {
        if b.wave != 2 || i != 0 {
            return damage;
        }
        // Aha uses -1 here. No playable Elation unit is in nova-moc.
        route_damage(
            b,
            damage,
            if actor == -1 {
                Hit::Elation
            } else {
                Hit::Ordinary
            },
        )
    }

    fn on_packet(&self, b: &mut Battle, i: usize, actor: usize, damage: f64, elation: bool) -> f64 {
        if b.wave == 2 && i == 0 && elation {
            route_damage(b, damage, Hit::Elation)
        } else {
            self.on_damage(b, i, actor as i32, damage)
        }
    }

    fn permits_hit_copy(&self, b: &Battle, i: usize) -> bool {
        !(b.wave == 2 && i == 0 && b.custom[SHIELD] > 0.)
    }

    fn on_true_packet(&self, b: &mut Battle, i: usize, actor: usize, damage: f64) -> f64 {
        if b.wave == 2 && i == 0 {
            route_damage(b, damage, Hit::True)
        } else {
            self.on_damage(b, i, actor as i32, damage)
        }
    }

    fn after_attack(&self, b: &mut Battle, actor: usize, targets: &[usize], tag: &str) {
        if b.wave != 2 || b.enemies[0].dead() {
            return;
        }
        if b.has_party_host() && !matches!(tag, "ult" | "skill") {
            // Monster_W5_Witch_00_Corrosion listens to OnAfterSkillUse.
            // Skills and Ultimates each have their own hook, even without a hit.
            reduce_decay(b, actor);
        }
        if targets.contains(&0) {
            if actor < 4 {
                b.custom[SIGN] = actor as f64;
            }
            after_boss_hit(b);
        }
        begin_barrier(b);
    }

    fn after_aha(&self, b: &mut Battle) {
        if b.wave == 2 && !b.enemies[0].dead() {
            begin_barrier(b);
        }
    }

    fn on_enemy_death(&self, b: &mut Battle, i: usize, actor: i32) {
        let id = b.enemies[i].data.id;
        if b.wave == 1 {
            if actor >= 0 {
                cleanse_mark(b, actor as usize);
            }
            if id == NOONTIDE.id {
                retire(b, EAGLE.id);
                b.custom[AQUILA..AQUILA + 5].fill(0.);
            } else if id == PEGASUS.id {
                b.custom[ORONYX..ORONYX + 5].fill(0.);
            }
        } else if id == GERM.id && !b.enemies[0].dead() {
            let loss = b.enemies[0].data.hp * skill(503401007).p[3];
            let actual = route_damage(b, loss, Hit::Germ);
            b.direct_damage(0, actual, -1);
            if b.custom[SHIELD] > 0. {
                b.custom[CHARGE] += 1.;
            }
            b.note("Seed Germ defeated, Yabuli loses 2% max HP through its barrier");
        }
    }

    fn on_player_turn_end(&self, b: &mut Battle, actor: usize, extra: bool) {
        if b.wave == 2 && actor < 4 && !extra {
            if !b.has_party_host() {
                reduce_decay(b, actor);
            }
            let t = &mut b.enemies[0].custom[SLOW_LIFE + actor];
            if *t > 0. {
                *t -= 1.;
                if *t == 0. {
                    b.custom[SLOW + actor] = 0.;
                }
            }
            if b.custom[LIFE + actor] > 0. {
                b.custom[LIFE + actor] -= 1.;
                if b.custom[LIFE + actor] == 0. {
                    b.custom[STACKS + actor] = 0.;
                }
            }
        }
    }

    fn on_ultimate(&self, b: &mut Battle, actor: usize) {
        if b.wave == 1 {
            b.custom[ORONYX + actor] = 0.;
        } else {
            reduce_decay(b, actor);
        }
    }

    fn on_skill(&self, b: &mut Battle, actor: usize) {
        if b.wave == 2 && b.has_party_host() {
            reduce_decay(b, actor);
        }
    }

    fn ally_speed_ratio(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 && actor < 4 {
            -b.custom[SLOW + actor] * skill(503201001).p[4]
        } else {
            0.
        }
    }

    fn ally_hp_limit(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 && actor < 4 {
            1. - b.custom[DIRTY + actor]
        } else {
            1.
        }
    }
}

fn mark_slot(actor: usize) -> usize {
    if actor == MEM {
        4
    } else {
        actor
    }
}

fn cleanse_mark(b: &mut Battle, actor: usize) {
    let slot = mark_slot(actor);
    if b.custom[AQUILA + slot] > 0. {
        b.custom[AQUILA + slot] = 0.;
        return;
    }
    let marked: Vec<_> = b
        .party()
        .into_iter()
        .map(mark_slot)
        .filter(|&i| b.custom[AQUILA + i] > 0.)
        .collect();
    if !marked.is_empty() {
        let choice = b.random_stream().choice(&marked);
        b.custom[AQUILA + choice] = 0.;
    }
}

fn mark(b: &mut Battle, actor: usize, kind: usize) {
    if b.has_party_host() && actor == MEM {
        // The external summon can receive an attack but has no avatar
        // Energy bar or independent status ledger.
        return;
    }
    let slot = mark_slot(actor);
    let other = if kind == AQUILA { ORONYX } else { AQUILA };
    let mixed = b.custom[other + slot] > 0.;
    if !mixed && b.custom[kind + slot] == 0. {
        b.custom[kind + slot] = 1.;
        return;
    }
    let s = skill(402301005);
    b.custom[AQUILA + slot] = 0.;
    b.custom[ORONYX + slot] = 0.;
    if mixed || kind == AQUILA {
        let owner = unit(actor);
        b.energy[owner] = (b.energy[owner] - s.p[0]).max(0.);
    }
    if mixed && actor < 4 {
        b.ally_hp[actor] = (b.ally_hp[actor] - b.ally_max_hp[actor] * s.p[2]).max(0.);
    } else if !mixed {
        b.receive_single(actor, NOONTIDE.atk * s.p[1], 0.);
    }
    stop_if_defeated(b);
    if (mixed || kind == ORONYX) && b.stop.is_empty() {
        b.interrupt("Overlapping marks would need an Entanglement turn");
    }
}

fn sweep(b: &mut Battle, i: usize, kind: usize) {
    let mut party = b.party();
    // Same formation convention as the observed Rocking Rebel sweep.
    if kind == AQUILA {
        party.reverse();
    }
    let (s, label) = if kind == AQUILA {
        (skill(402301002), "Heralding the Dawn")
    } else {
        (skill(402302002), "Triple Waning Moon")
    };
    let Some(&center) = party.get(1) else {
        b.interrupt("Too few targets for a sweep");
        return;
    };
    s.attack(b, i, label, Target::FixedBlast(center, s.p[0]));
    if !b.stop.is_empty() {
        return;
    }
    for &actor in party.iter().take(3) {
        mark(b, actor, kind);
        if !b.stop.is_empty() {
            return;
        }
    }
    if kind == AQUILA {
        let mut count = 0;
        for (n, &delay) in s.p[1..].iter().enumerate() {
            if b.live_targets().len() >= 5 {
                break;
            }
            let j = b.spawn(EAGLE);
            b.enemies[j].gauge = FULL * delay;
            b.enemies[j].custom[POSITION] = [-1., 1., -2., 2.][n];
            count += 1;
        }
        b.note(format!(
            "Heralding the Dawn summons {count} Meteoric Eagles"
        ));
    }
}

fn opening_turn(b: &mut Battle, i: usize) {
    let id = b.enemies[i].data.id;
    let flag = b.enemies[i].flag;
    if id == EAGLE.id {
        let allies: Vec<_> = b
            .live_targets()
            .into_iter()
            .filter(|&j| j != i && b.enemies[j].custom[STORMRIDE] == 0.)
            .collect();
        if b.custom[USED_EAGLE] > 0. && b.av - b.custom[LAST_BLESSING] >= 12. && !allies.is_empty()
        {
            let target = allies
                .iter()
                .copied()
                .find(|&j| b.enemies[j].data.elite)
                .unwrap_or(allies[0]);
            b.enemies[target].custom[STORMRIDE] = 1.;
            b.custom[LAST_BLESSING] = b.av;
            b.note(format!(
                "Meteoric Eagle grants Stormride to {}",
                b.enemies[target].data.name
            ));
        } else {
            skill(402201001).attack(b, i, "Pierce the Night Sky", Target::Single);
        }
        b.custom[USED_EAGLE] = 1.;
        return;
    }
    if id == NOONTIDE.id {
        if flag == 5 {
            let slot = b.enemies[i].custom[1] as usize;
            let s = skill(402301004);
            s.attack(b, i, "Praise Aquila", Target::FixedBlast(slot, s.p[1]));
            if b.stop.is_empty() {
                let party = b.party();
                if let Some(k) = party.iter().position(|&who| who == slot) {
                    for (index, who) in party.into_iter().enumerate() {
                        if k.abs_diff(index) <= 1 {
                            mark(b, who, AQUILA);
                        }
                    }
                }
            }
            b.enemies[i].flag = 1;
            return;
        }
        skill(402301001).attack(b, i, "Through the Darkness", Target::Single);
        if !b.stop.is_empty() {
            return;
        }
        if flag == 1 {
            sweep(b, i, AQUILA);
            b.enemies[i].flag = 3;
        } else {
            let slot = b.roll_target();
            b.enemies[i].custom[1] = slot as f64;
            b.enemies[i].flag = 5;
            b.note(format!(
                "Light the Future locks onto {}",
                b.actor_name(slot, NAMES[unit(slot)])
            ));
        }
    } else if id == PEGASUS.id {
        if flag == 3 {
            for n in 1..=2 {
                let slot = b.enemies[i].custom[n] as usize;
                skill(402302004).attack(b, i, "Sixfold Plenilune", Target::Fixed(slot));
                if !b.stop.is_empty() {
                    return;
                }
                mark(b, slot, ORONYX);
                if !b.stop.is_empty() {
                    return;
                }
            }
            b.enemies[i].flag = 4;
            return;
        }
        skill(402302001).attack(b, i, "Creating Moonlight", Target::Single);
        if !b.stop.is_empty() {
            return;
        }
        if flag == 1 {
            let mut choices = b.party();
            if b.has_party_host() {
                choices.retain(|&slot| slot != MEM);
            }
            b.random_stream().shuffle(&mut choices);
            choices.sort_by_key(|&slot| b.custom[AQUILA + mark_slot(slot)] == 0.);
            if choices.len() < 2 {
                b.interrupt("Double Waxing Moon needs two targets");
                return;
            }
            b.enemies[i].custom[1] = choices[0] as f64;
            b.enemies[i].custom[2] = choices[1] as f64;
            b.enemies[i].flag = 3;
            b.note(format!(
                "Double Waxing Moon locks onto {} and {}",
                b.actor_name(choices[0], NAMES[unit(choices[0])]),
                b.actor_name(choices[1], NAMES[unit(choices[1])])
            ));
        } else {
            sweep(b, i, ORONYX);
            b.enemies[i].flag = 1;
        }
    } else {
        b.interrupt("Unknown opening enemy on Yabuli's side");
    }
}

#[derive(Clone, Copy)]
struct Barrier {
    trigger: f64,
    floor: f64,
    capacity: f64,
    reduction: f64,
    break_loss: f64,
    haste: f64,
    delay: f64,
    initial: f64,
    per_germ: f64,
    speed: f64,
}

// Only the first two variants of the encounter-specific behavior are used.
// These are bindings of PassiveSkill01 and PassiveSkill02, not the unused
// percentages in the PassiveSkill04 description.
fn barrier(phase: u8) -> Barrier {
    let p = if phase == 1 {
        skill(503401005).p
    } else {
        skill(503401006).p
    };
    let k = if phase == 1 { 1 } else { 0 };
    Barrier {
        trigger: p[k],
        capacity: p[k + 1],
        reduction: p[k + 2],
        break_loss: p[k + 3],
        delay: if phase == 1 { 0. } else { p[4] },
        haste: if phase == 1 { 0. } else { p[5] },
        floor: p[6],
        per_germ: p[7],
        initial: p[8],
        speed: p[9],
    }
}

pub(super) fn capacities() -> [f64; 2] {
    [
        YABULI.hp * barrier(1).capacity,
        YABULI.hp * skill(503401005).p[5] * barrier(2).capacity,
    ]
}

enum Hit {
    Ordinary,
    Elation,
    True,
    Germ,
}

fn route_damage(b: &mut Battle, damage: f64, source: Hit) -> f64 {
    let p = barrier(b.phase);
    let boss = &b.enemies[0];
    if b.custom[LOCK] < 2. {
        let permitted = damage.min((boss.hp - boss.data.hp * p.floor).max(0.));
        if boss.hp - permitted <= p.trigger * boss.data.hp {
            b.custom[LOCK] = 1.; // The insert resolves after this attack.
        }
        return permitted;
    }
    if b.custom[SHIELD] <= 0. {
        return damage;
    }
    let effective = if matches!(source, Hit::Ordinary) {
        damage * (1. - p.reduction)
    } else {
        damage
    };
    let absorbed = effective.min(b.custom[SHIELD]);
    b.custom[SHIELD] -= absorbed;
    if b.custom[SHIELD] <= 1e-6 {
        shatter(b);
    }
    // SingleBlock is a separate pool. Discard overflow from its final hit.
    0.
}

fn begin_barrier(b: &mut Battle) {
    if b.custom[LOCK] != 1. || b.enemies[0].dead() {
        return;
    }
    let p = barrier(b.phase);
    b.custom[LOCK] = 2.;
    b.custom[SHIELD] = p.capacity * b.enemies[0].data.hp;
    b.custom[CHARGE] = 0.;
    b.event_clocks[IMBALANCE_CLOCK] = Some((FULL, p.speed));
    b.enemies[0].locked = true;
    b.enemies[0].speed_bonus += p.haste;
    b.note(format!(
        "Blood-Brain Barrier gains {:.0} shield HP, Toughness locked",
        b.custom[SHIELD]
    ));
}

fn shatter(b: &mut Battle) {
    let p = barrier(b.phase);
    b.custom[SHIELD] = 0.;
    b.custom[CHARGE] = 0.;
    b.event_clocks[IMBALANCE_CLOCK] = None;
    let boss = &mut b.enemies[0];
    boss.locked = false;
    boss.toughness = 0.;
    boss.speed_bonus -= p.haste;
    boss.gauge += FULL * p.delay;
    let loss = (p.break_loss * boss.data.hp).min((boss.hp - 1.).max(0.));
    b.direct_damage(0, loss, -1);
    b.note(format!(
        "Blood-Brain Barrier breaks, Yabuli loses {loss:.0} HP"
    ));
}

fn imbalance(b: &mut Battle) {
    if b.custom[SHIELD] <= 0. {
        b.event_clocks[IMBALANCE_CLOCK] = None;
        return;
    }
    let p = barrier(b.phase);
    let amount = b.enemies[0].data.hp * p.capacity * (p.initial + b.custom[CHARGE] * p.per_germ);
    b.custom[CHARGE] = 0.;
    b.note("Homeostatic Imbalance discharges");
    route_damage(b, amount, Hit::Germ);
}

fn after_boss_hit(b: &mut Battle) {
    if b.phase != 1 {
        return;
    }
    let advance = FULL * skill(503401005).p[0];
    for e in &mut b.enemies {
        if e.data.id == GERM.id && !e.dead() {
            e.gauge = (e.gauge - advance).max(0.);
        }
    }
}

fn summon_germs(b: &mut Battle) {
    // Event 20041 has two KeepOnEdge calls. The actor only inserts below
    // six enemies. Its custom formation raises the usual cap to seven.
    let count = b.live_targets().len();
    if count >= 6 {
        return;
    }
    let mut left = 0;
    let mut right = 0;
    let mut attacking = 0;
    let mut support = 0;
    for j in living(b, GERM.id) {
        if b.enemies[j].custom[POSITION] < 0. {
            left += 1;
        } else {
            right += 1;
        }
        if b.enemies[j].flag == 2 {
            attacking += 1;
        } else {
            support += 1;
        }
    }
    for _ in 0..2 {
        let j = b.spawn(GERM);
        b.enemies[j].custom[POSITION] = if left <= right {
            left += 1;
            -(left as f64)
        } else {
            right += 1;
            right as f64
        };
        b.enemies[j].gauge = if b.phase == 1 { FULL } else { FULL * 0.5 };
        if attacking <= support {
            b.enemies[j].flag = 2;
            attacking += 1;
        } else {
            support += 1;
        }
    }
    b.note("Lysisgenesis summons two Seed Germs");
}

fn reduce_decay(b: &mut Battle, actor: usize) {
    if actor < 4 {
        b.custom[STACKS + actor] = (b.custom[STACKS + actor] - 1.).max(0.);
    }
}

fn essence_devour(b: &mut Battle, actor: usize, ratio: f64) {
    // Monster_W5_Fallen_00_BlackBlood has MaxLayer=5. The status
    // has no CanDispel in the release data.
    b.custom[DIRTY + actor] = (b.custom[DIRTY + actor] + ratio).min(5. * ratio);
    if b.has_party_host() {
        let cap = b.ally_max_hp[actor] * (1. - b.custom[DIRTY + actor]);
        b.ally_hp[actor] = b.ally_hp[actor].min(cap);
    }
}

fn decay(b: &mut Battle, actor: usize, essence: bool) {
    if actor >= 4 {
        return;
    }
    let s = skill(503401007);
    b.custom[STACKS + actor] += 1.;
    b.custom[LIFE + actor] = s.p[2];
    if essence {
        let p = skill(503201001).p;
        essence_devour(b, actor, p[5]);
        b.custom[SLOW + actor] = (b.custom[SLOW + actor] + 1.).min(p[7]);
        b.enemies[0].custom[SLOW_LIFE + actor] = p[6];
    }
    if b.custom[STACKS + actor] >= s.p[0] {
        // A transformed avatar and its summoned entity leave the turn order.
        // Never continue a replay with both the normal kit and the illusion.
        b.interrupt("Three Decay stacks trigger an unmodeled Phantom Illusion");
    }
}

fn avatar_target(b: &mut Battle) -> usize {
    let choices: Vec<_> = b.party().into_iter().filter(|&slot| slot < 4).collect();
    b.roll_target_in(&choices)
}

fn germ_turn(b: &mut Battle, i: usize) {
    if b.enemies[i].flag == 1 {
        let s = skill(503201002);
        b.enemies[i].flag = 2;
        buff_boss(b, s.p[0], s.p[1], s.p[2], s.p[3]);
        b.note("Seed Germ heals Yabuli and raises its damage");
    } else {
        let target = if b.custom[SIGN] >= 0. {
            b.custom[SIGN] as usize
        } else {
            avatar_target(b)
        };
        skill(503201001).attack(b, i, "Nip It in the Bud", Target::Fixed(target));
        if !b.stop.is_empty() {
            return;
        }
        decay(b, target, true);
        if b.phase == 1 || b.random_stream().random() < 0.5 {
            b.enemies[i].flag = 1;
        }
    }
}

fn buff_boss(b: &mut Battle, heal: f64, bonus: f64, life: f64, max_stacks: f64) {
    let boss = &mut b.enemies[0];
    boss.hp = (boss.hp + boss.data.hp * heal).min(boss.data.hp);
    b.custom[BUFF] = (b.custom[BUFF] + bonus).min(bonus * max_stacks);
    b.custom[BUFF_TURNS] = life;
}

fn mark_of_predation(b: &mut Battle, bonus: f64) {
    let target = avatar_target(b);
    let s = skill(503401001);
    b.strike(
        0,
        "Mark of Predation",
        Target::Fixed(target),
        s.p[0] * bonus,
        s.energy,
    );
    if b.stop.is_empty() {
        decay(b, target, false);
    }
}

fn boss_turn(b: &mut Battle) {
    // OneMorePerTurn adds OneMore at Phase1. The one-action modifier
    // expires at ActionPhaseEnd, before the second AI decision.
    for action in 0..2 {
        let bonus = 1. + b.custom[BUFF];
        match b.enemies[0].flag {
            1 => {
                b.enemies[0].flag = 2;
                mark_of_predation(b, bonus);
            }
            2 => {
                b.enemies[0].flag = 3;
                let s = skill(503401002);
                b.strike(0, "Howl of Hunger", Target::All, s.p[0] * bonus, s.energy);
            }
            3 => {
                b.enemies[0].flag = 1;
                let germs: Vec<_> = living(b, GERM.id).collect();
                // Monster_W5_Fallen_00_AI L244–390. If a Germ is alive,
                // consume it. Otherwise OneMore selects Howl on action 1.
                // On action 2 the remaining avatar check selects Mark.
                // Transformations stop the run, so all avatars are eligible.
                if germs.is_empty() && action == 1 {
                    mark_of_predation(b, bonus);
                } else if germs.is_empty() {
                    let s = skill(503401002);
                    b.strike(0, "Howl of Hunger", Target::All, s.p[0] * bonus, s.energy);
                } else {
                    let selected = b.random_stream().choice(&germs);
                    b.enemies[selected].hp = 0.; // Boss order suppresses SpecialPassive.
                    let s = skill(503401003);
                    buff_boss(b, s.p[2], s.p[0], s.p[1], s.p[3]);
                    b.note(
                        "Macroecosystem consumes one Germ, restores 4% HP and grants +10% damage",
                    );
                }
            }
            _ => {
                b.interrupt("Unsupported Eye of Voracity state");
                return;
            }
        }
        if !b.stop.is_empty() {
            return;
        }
        b.custom[EYES] += 1.;
    }
    if b.custom[EYES] >= 6. {
        let s = skill(503401004);
        b.strike(
            0,
            "All Are Within Me",
            Target::All,
            s.p[0] * (1. + b.custom[BUFF]),
            s.energy,
        );
        for a in 0..4 {
            essence_devour(b, a, s.p[1]);
        }
        b.custom[EYES] = 0.;
        b.enemies[0].flag = 1;
    }
    if b.custom[BUFF_TURNS] > 0. {
        b.custom[BUFF_TURNS] -= 1.;
        if b.custom[BUFF_TURNS] == 0. {
            b.custom[BUFF] = 0.;
        }
    }
}
