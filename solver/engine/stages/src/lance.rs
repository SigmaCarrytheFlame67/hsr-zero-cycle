//! Echo of Darkness, floor 12 side 2, stage 30127122.
//! The Lance is an unselectable linked actor. Use one shared HP bar,
//! one targetable Nikador body, and a separate action after his turn.
use super::*;
use hsr_hoolay::Element;

pub(super) struct Lance;
const HEARSE: usize = 0;
// Wave 1 party state.
const DEVOUR: usize = 0;
const HITS_LEFT: usize = 1;
const STOLEN: usize = 2;
const RECIPIENT: usize = 3;
const BONUS_LIFE: usize = 4;
const BONUS_ATK: usize = 5;
const DEF_LIFE: usize = 6; // 4 slots
const REVERB: usize = 10; // 4 slots plus Mem
const VULN: usize = 15;
const VULN_LIFE: usize = 16; // 4 slots
                             // Wave 2 party state.
const GLORY: usize = 0; // 4 slots
const TITAN: usize = 4;
const CHARGING: usize = 5;
const NEXT_LANCE: usize = 6;
const FEAR: usize = 7; // 4 slots
                       // Both waves.
const INSTANT_MASK: usize = 22;
// Per-enemy fields.
const ARMOR: usize = 0;
const POSITION: usize = 1;
const OWNER: usize = 2;
const OWNER_BONUS: usize = 3;
const UNSTABLE: usize = 4;

#[derive(Clone, Copy)]
struct Armor {
    stacks: f64,
    reduction: f64,
    delay: f64,
    damage: f64,
    cracked: f64,
    energy: f64,
}

fn armor(id: u32) -> Option<Armor> {
    if id == NIKADOR.id {
        let p = skill(401401211).p;
        return Some(Armor {
            stacks: p[0],
            reduction: p[4],
            delay: p[1],
            damage: p[2],
            cracked: p[5],
            energy: p[3],
        });
    }
    let p = if id == PRAETOR.id {
        skill(401301006).p
    } else if id == WARRIOR.id {
        skill(401201002).p
    } else {
        return None;
    };
    Some(Armor {
        stacks: p[0],
        reduction: p[2],
        delay: p[1],
        damage: p[5],
        cracked: p[3],
        energy: p[4],
    })
}

fn restore_armor(e: &mut Enemy) {
    if let Some(s) = armor(e.data.id) {
        e.custom[ARMOR] = s.stacks;
        e.damage_scale = 1. - s.reduction;
    }
}

fn replenish(b: &mut Battle, actor: usize, ratio: f64) {
    if actor < 4 {
        b.gain_energy(actor, 0., ratio * b.max_energy(actor));
    }
}

fn contact(b: &mut Battle, i: usize, actor: Option<usize>) {
    if b.enemies[i].dead() {
        return;
    }
    let id = b.enemies[i].data.id;
    let Some(s) = armor(id) else {
        return;
    };
    if id == WARRIOR.id && b.enemies[i].custom[UNSTABLE] > 0. {
        b.enemies[i].custom[UNSTABLE] = 0.;
        b.enemies[i].gauge += FULL * skill(401201001).p[3];
    }
    if id == NIKADOR.id && b.custom[TITAN] > 0. {
        let Some(who) = actor else {
            return;
        };
        b.custom[TITAN] = (b.custom[TITAN] - b.custom[GLORY + who]).max(0.);
        if b.custom[TITAN] == 0. {
            b.enemies[i].damage_scale = 1.;
            b.enemies[i].gauge += FULL * s.delay;
            b.direct_damage(i, s.damage * NIKADOR.hp, -1);
            for ally in 0..4 {
                replenish(b, ally, skill(401401209).p[3]);
            }
            b.note("Titanic Corpus breaks. All allies recover 15% max Energy");
        }
        return;
    }
    let e = &mut b.enemies[i];
    if e.custom[ARMOR] > 0. {
        e.custom[ARMOR] -= 1.;
        if e.custom[ARMOR] == 0. {
            e.gauge += FULL * s.delay;
            e.damage_scale = 1.;
            let data = e.data;
            if let Some(who) = actor {
                replenish(b, who, s.energy);
            }
            b.direct_damage(i, s.damage * data.hp, -1);
            b.note(format!(
                "{} loses War Armor, {:.0}% max HP and {:.0}% action progress",
                data.name,
                s.damage * 100.,
                s.delay * 100.
            ));
        }
    } else {
        let loss = s.cracked * e.data.hp;
        b.direct_damage(i, loss, -1);
    }
}

impl Stage for Lance {
    fn id(&self) -> u32 {
        30127122
    }
    fn pl_per_ult(&self) -> i32 {
        0
    }
    fn basic_bonus(&self) -> f64 {
        0.5
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        if wave == 1 {
            &[PRAETOR, OFFSPRING]
        } else {
            &[NIKADOR]
        }
    }
    fn formation(&self, b: &Battle) -> Vec<usize> {
        by_position(b, |e| e.custom[POSITION] as i32)
    }

    fn wave_start(&self, b: &mut Battle) {
        b.custom.fill(0.);
        restore_armor(&mut b.enemies[0]);
        if b.wave == 1 {
            b.custom[DEVOUR] = -1.;
            b.custom[RECIPIENT] = -1.;
            b.enemies[1].custom[POSITION] = 4.;
        }
    }

    fn phase_start(&self, b: &mut Battle) {
        retire(b, CONQUEST.id);
        b.custom.fill(0.);
        b.event_clocks[HEARSE] = None;
        b.enemies[0].locked = false;
        restore_armor(&mut b.enemies[0]);
    }

    fn on_break(&self, b: &mut Battle, i: usize, actor: usize, _: Element) {
        let id = b.enemies[i].data.id;
        if id == OFFSPRING.id {
            release(b, Some(actor));
        } else if id == PRAETOR.id && b.enemies[i].flag == 4 {
            b.enemies[i].flag = 1;
        }
    }

    fn on_damage(&self, b: &mut Battle, i: usize, actor: i32, damage: f64) -> f64 {
        // The neutral Instant can contain several hits on one armor target.
        // Count only one attack per distinct enemy.
        if actor == -1 && i < 32 {
            b.custom[INSTANT_MASK] = (b.custom[INSTANT_MASK] as u32 | (1 << i)) as f64;
        }
        damage
    }

    fn after_aha(&self, b: &mut Battle) {
        let hits = b.custom[INSTANT_MASK] as u32;
        b.custom[INSTANT_MASK] = 0.;
        for i in 0..b.enemies.len().min(32) {
            if hits & (1 << i) != 0 {
                contact(b, i, None);
            }
        }
        b.settle_kills();
    }

    fn before_hit(&self, b: &mut Battle, i: usize, actor: usize, _: &str) {
        let e = &mut b.enemies[i];
        if e.data.id == CONQUEST.id && e.custom[OWNER] as usize == unit(actor) {
            e.custom[OWNER_BONUS] = skill(401206001).p[0];
            e.vulnerability += e.custom[OWNER_BONUS];
        }
    }

    fn after_hit(&self, b: &mut Battle, i: usize, _: usize, _: &str, _: f64) {
        let e = &mut b.enemies[i];
        if e.data.id == CONQUEST.id {
            e.vulnerability -= e.custom[OWNER_BONUS];
            e.custom[OWNER_BONUS] = 0.;
        }
    }

    fn after_attack(&self, b: &mut Battle, actor: usize, targets: &[usize], _: &str) {
        let actor = unit(actor);
        for &i in targets {
            if b.enemies[i].data.id == OFFSPRING.id && !b.enemies[i].dead() {
                return_part(b, actor);
            }
            contact(b, i, Some(actor));
        }
        b.settle_kills();
    }

    fn on_enemy_death(&self, b: &mut Battle, i: usize, actor: i32) {
        let e = &b.enemies[i];
        let id = e.data.id;
        if id == PRAETOR.id {
            retire(b, WARRIOR.id);
        } else if id == OFFSPRING.id {
            release(b, (actor >= 0).then_some(actor as usize));
        } else if id == CONQUEST.id && !b.enemies[0].dead() {
            let owner = e.custom[OWNER] as usize;
            b.custom[FEAR + owner] = 0.;
            let ratio = skill(401206001).p[1 + b.phase as usize];
            b.direct_damage(0, NIKADOR.hp * ratio, -1);
            b.note(format!(
                "{}'s spear falls, shared HP decreases by 13.5%",
                b.actor_name(owner, NAMES[owner])
            ));
        }
    }

    fn on_player_turn_end(&self, b: &mut Battle, actor: usize, extra: bool) {
        if b.wave != 1 || actor >= 4 || extra {
            return;
        }
        for slot in [DEF_LIFE + actor, VULN_LIFE + actor, REVERB + actor] {
            b.custom[slot] = (b.custom[slot] - 1.).max(0.);
        }
        if b.custom[RECIPIENT] == actor as f64 {
            b.custom[BONUS_LIFE] = (b.custom[BONUS_LIFE] - 1.).max(0.);
        }
    }

    fn ally_atk_ratio(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 || actor >= 4 {
            return 0.;
        }
        let mut flat = 0.;
        if b.custom[RECIPIENT] == actor as f64 && b.custom[BONUS_LIFE] > 0. {
            flat += b.custom[BONUS_ATK];
        }
        if b.custom[DEVOUR] == actor as f64 {
            flat -= b.custom[STOLEN] * b.custom[HITS_LEFT] / skill(502302002).p[3];
        }
        flat / b.base_atk(actor)
    }

    fn ally_def_ratio(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 1 && actor < 4 && b.custom[DEF_LIFE + actor] > 0. {
            -skill(502302001).p[2]
        } else {
            0.
        }
    }

    fn ally_hp_limit(&self, b: &Battle, actor: usize) -> f64 {
        if actor >= 4 {
            return 1.;
        }
        if b.wave == 1 {
            if b.custom[DEVOUR] == actor as f64 {
                let eat = skill(502302002);
                return 1. - eat.p[0] * b.custom[HITS_LEFT] / eat.p[3];
            }
        } else {
            for i in living(b, CONQUEST.id) {
                let spear = &b.enemies[i];
                if spear.custom[OWNER] as usize == actor {
                    return 1. - skill(401402001).p[0] * spear.hp / spear.data.hp;
                }
            }
        }
        1.
    }
    fn cleanse(&self, b: &mut Battle, actor: usize) -> bool {
        if b.wave == 1 && actor < 4 {
            // No cleanse can remove Devour, Conquered or Strife-Granted Fear.
            for i in [REVERB + actor, DEF_LIFE + actor, VULN_LIFE + actor] {
                if b.custom[i] > 0. {
                    b.custom[i] = 0.;
                    return true;
                }
            }
        }
        false
    }

    fn ally_vulnerability(&self, b: &Battle, actor: usize) -> f64 {
        if actor >= 4 {
            return 0.;
        }
        if b.wave == 2 {
            b.custom[FEAR + actor]
        } else if b.custom[VULN_LIFE + actor] > 0. {
            b.custom[VULN]
        } else {
            0.
        }
    }

    fn ally_dmg_bonus(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 && actor < 4 {
            b.custom[GLORY + actor] * skill(401401212).p[0]
        } else {
            0.
        }
    }

    fn ally_err_bonus(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 && actor < 4 {
            b.custom[GLORY + actor] * skill(401401212).p[2]
        } else {
            0.
        }
    }
    fn on_ultimate(&self, b: &mut Battle, actor: usize) {
        stack_glory(b, actor);
    }
    fn on_skill(&self, b: &mut Battle, actor: usize) {
        stack_glory(b, actor);
    }

    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        let id = b.enemies[i].data.id;
        if id == PRAETOR.id {
            praetor(b, i);
        } else if id == OFFSPRING.id {
            offspring(b, i);
        } else if id == WARRIOR.id {
            warrior(b, i);
        } else if id == NIKADOR.id {
            nikador(b);
        } else {
            b.interrupt("An inactive Conquer or Be Conquered reached a turn");
        }
        if b.wave == 1 && !b.enemies[i].dead() {
            restore_armor(&mut b.enemies[i]);
        }
    }

    fn clock_event(&self, b: &mut Battle, event: usize) {
        if event != HEARSE {
            b.interrupt("Unknown Lance clock");
            return;
        }
        b.event_clocks[HEARSE] = None;
        if b.enemies[0].dead() {
            return;
        }
        if b.phase == 2 && b.custom[NEXT_LANCE] != 0. {
            fury(b);
            b.custom[NEXT_LANCE] = 0.;
        } else {
            conquer(b);
            if b.phase == 2 {
                b.custom[NEXT_LANCE] = 1.;
            }
        }
    }
}

fn release(b: &mut Battle, who: Option<usize>) {
    if b.custom[DEVOUR] < 0. {
        return;
    }
    let target = b.custom[DEVOUR] as usize;
    let s = skill(502302002);
    let heal = b.ally_max_hp[target] * s.p[0] * b.custom[HITS_LEFT] / s.p[3];
    b.ally_hp[target] = (b.ally_hp[target] + heal).min(b.ally_max_hp[target]);
    b.custom[DEVOUR] = -1.;
    b.custom[HITS_LEFT] = 0.;
    if let Some(actor) = who.filter(|&who| who < 4) {
        let reward = skill(502302003);
        b.custom[RECIPIENT] = actor as f64;
        b.custom[BONUS_LIFE] = reward.p[1];
        b.custom[BONUS_ATK] = reward.p[0] * b.custom[STOLEN];
        b.note(format!(
            "Devour ends. {} gains {:.0} ATK",
            b.actor_name(actor, NAMES[actor]),
            b.custom[BONUS_ATK]
        ));
    }
}

fn return_part(b: &mut Battle, actor: usize) {
    if b.custom[DEVOUR] < 0. {
        return;
    }
    let target = b.custom[DEVOUR] as usize;
    let s = skill(502302002);
    b.custom[HITS_LEFT] -= 1.;
    let slice = s.p[0] / s.p[3];
    let cap = (1. - slice * b.custom[HITS_LEFT]) * b.ally_max_hp[target];
    b.ally_hp[target] = (b.ally_hp[target] + slice * b.ally_max_hp[target]).min(cap);
    if b.custom[HITS_LEFT] <= 0. {
        release(b, Some(actor));
    }
}

fn offspring(b: &mut Battle, i: usize) {
    let s = skill(502302001);
    let eat = skill(502302002);
    let boost = 1. + eat.p[4] * b.custom[HITS_LEFT] / eat.p[3];
    let slot = b.roll_target();
    b.strike(
        i,
        "Rite of Gorging",
        Target::Fixed(slot),
        s.p[0] * boost,
        s.energy,
    );
    if !b.stop.is_empty() {
        return;
    }
    if slot < 4 && status_roll(b, slot, s.p[1]) {
        b.custom[DEF_LIFE + slot] = s.p[3];
    }
    if b.custom[DEVOUR] >= 0. {
        let s = skill(502302004);
        b.strike(
            i,
            "Banquet of Beasts",
            Target::All,
            boost * s.p[0],
            s.energy,
        );
    } else {
        let target = b.roll_target_in(&[H, W, R, T]);
        b.custom[DEVOUR] = target as f64;
        b.custom[HITS_LEFT] = eat.p[3];
        b.custom[STOLEN] = (b.base_atk(target) * eat.p[1]).min(eat.p[2]);
        b.ally_hp[target] = b.ally_hp[target].min((1. - eat.p[0]) * b.ally_max_hp[target]);
        b.note(format!(
            "Feast of the Living Offering steals {:.0} ATK from {}",
            b.custom[STOLEN],
            b.actor_name(target, NAMES[target])
        ));
    }
}

fn praetor(b: &mut Battle, i: usize) {
    let flag = b.enemies[i].flag;
    let party = b.party();
    if party.len() < 2 {
        b.interrupt("Too few allies for a Praetor sweep");
        return;
    }
    if flag == 4 {
        let count = living(b, WARRIOR.id).count();
        retire(b, WARRIOR.id);
        let s = skill(401301004);
        let targets = party.len() as f64;
        let ratio = (s.p[0] + s.p[2] * count as f64) / targets;
        b.strike(
            i,
            "Drowned in the Crimson Sea",
            Target::All,
            ratio,
            s.energy,
        );
        b.custom[VULN] = s.p[1] / targets;
        b.custom[VULN_LIFE..VULN_LIFE + 4].fill(s.p[3]);
        b.enemies[i].flag = 1;
        return;
    }
    if flag == 1 {
        let s = skill(401301001);
        s.attack(
            b,
            i,
            "From Skyveil to Dawn",
            Target::FixedBlast(party[party.len() - 2], s.p[0]),
        );
        if !b.stop.is_empty() {
            return;
        }
        let n = b.live_targets().len();
        let count = if n <= 3 {
            2
        } else if n == 4 {
            1
        } else {
            0
        };
        for j in 0..count {
            let index = b.spawn(WARRIOR);
            restore_armor(&mut b.enemies[index]);
            b.enemies[index].custom[POSITION] = [-1., 1.][j];
        }
        b.enemies[i].flag = 2;
        b.note(format!(
            "Rise from the Grave summons {count} Furiae Warriors"
        ));
    } else {
        let s = skill(401301002);
        s.attack(
            b,
            i,
            "From Dawn to Skyveil",
            Target::FixedBlast(party[1], s.p[0]),
        );
        b.enemies[i].flag = 4;
        b.note("Resembling Furious Lion charges an all-target attack");
    }
}

fn warrior(b: &mut Battle, i: usize) {
    let s = skill(401201001);
    let slot = b.roll_target();
    s.attack(b, i, "Collision of the Third Orbit", Target::Fixed(slot));
    if !b.stop.is_empty() {
        return;
    }
    if b.enemies[i].custom[ARMOR] == 0. {
        b.enemies[i].custom[UNSTABLE] = 1.;
    } else if status_roll(b, slot, s.p[1]) {
        let n = REVERB + if slot == MEM { 4 } else { slot };
        if b.custom[n] > 0. {
            b.interrupt("A second Reverberation hit requires an unavailable control turn");
        } else {
            b.custom[n] = s.p[2];
            b.note(format!(
                "Reverberation applied to {}",
                b.actor_name(unit(slot), NAMES[unit(slot)])
            ));
        }
    }
}

fn stack_glory(b: &mut Battle, actor: usize) {
    if b.wave == 2 && actor < 4 && b.custom[GLORY + actor] > 0. {
        b.custom[GLORY + actor] = (b.custom[GLORY + actor] + 1.).min(skill(401401212).p[1]);
    }
}

fn status_roll(b: &mut Battle, slot: usize, base: f64) -> bool {
    let chance = base * 1.36 * (1. - b.effect_res(slot));
    // The original Nova RNG consumes an enemy roll even on a guaranteed hit.
    if b.has_party_host() && (chance <= 0. || chance >= 1.) {
        return chance >= 1.;
    }
    b.random_stream().random() < chance
}

fn ruin(b: &mut Battle) {
    let hits = skill(401401207);
    let count = hits.p[2] as usize;
    let mut last = MEM + 1;
    for n in 0..count {
        let allowed: Vec<_> = b.party().into_iter().filter(|&slot| slot != last).collect();
        if allowed.is_empty() {
            b.interrupt("No new target for Ruination of Night and Light");
            return;
        }
        let target = if n == 0 {
            b.roll_target_in(&allowed)
        } else {
            b.random_stream().choice(&allowed)
        };
        b.strike(
            0,
            "Ruination of Night and Light",
            Target::Fixed(target),
            hits.p[0],
            skill(401401208).energy,
        );
        if !b.stop.is_empty() {
            return;
        }
        last = target;
    }
}

fn calamity(b: &mut Battle) {
    let s = skill(401401209);
    s.attack(b, 0, "Calamity Eternal", Target::All);
    if !b.stop.is_empty() {
        return;
    }
    b.custom[GLORY..GLORY + 4].fill(1.);
    b.custom[TITAN] = s.p[1];
    b.custom[CHARGING] = 1.;
    b.enemies[0].custom[ARMOR] = 0.;
    b.enemies[0].damage_scale = 1. - s.p[2];
    b.enemies[0].gauge = FULL * s.delay;
    b.note("Titanic Corpus has 12 stacks. All allies gain Glory");
}

fn leveled(b: &mut Battle) {
    let s = skill(401401210);
    let armored = b.custom[TITAN] > 0.;
    let boost = if armored {
        1. + skill(401401212).p[3]
    } else {
        1.
    };
    let ratio = boost * s.p[0] / b.party().len().max(1) as f64;
    b.strike(
        0,
        "All Realms Leveled, All Legions to Dust",
        Target::All,
        ratio,
        s.energy,
    );
    if armored && b.stop.is_empty() {
        b.interrupt("Titanic Corpus survived. The next Imprisonment roll is outside the model");
    }
    b.custom[GLORY..GLORY + 4].fill(0.);
    b.custom[TITAN] = 0.;
    b.custom[CHARGING] = 0.;
}

fn nikador(b: &mut Battle) {
    let turn = b.enemies[0].turns;
    if b.phase == 1 && turn == 1 {
        skill(401401204).attack(b, 0, "Survivors Unto Dead Waters", Target::Single);
        if !b.stop.is_empty() {
            return;
        }
        let s = skill(401401206);
        b.strike(
            0,
            "Pyre of High Graves",
            Target::All,
            skill(401401205).p[1],
            s.energy,
        );
    } else if b.custom[CHARGING] > 0. {
        leveled(b);
        if !b.stop.is_empty() {
            return;
        }
        let s = skill(401401202);
        s.attack(b, 0, "Worldsplitting Spine", Target::Blast(s.p[1]));
    } else {
        ruin(b);
        if b.stop.is_empty() {
            calamity(b);
        }
    }
    if !b.stop.is_empty() {
        return;
    }
    if b.custom[CHARGING] == 0. {
        restore_armor(&mut b.enemies[0]);
    }
    // SetupActionDelayLink puts the unselectable Giver behind the body.
    // It acts initially and is re-linked on alternate Nikador turns.
    if turn % 2 == 1 {
        b.event_clocks[HEARSE] = Some((0., LANCE.spd));
    }
}

fn conquer(b: &mut Battle) {
    retire(b, CONQUEST.id);
    let p = skill(401206001).p;
    let s = skill(401402001);
    let hp = if b.phase == 1 {
        CONQUEST.hp
    } else {
        CONQUEST.hp * p[4]
    };
    // LeftToRightLightTeamTarget.RemoveServant assigns one spear per avatar.
    for (position, owner) in [-2., -1., 1., 2.].into_iter().zip([T, R, W, H]) {
        let j = b.spawn(EnemyDef { hp, ..CONQUEST });
        b.enemies[j].gauge = DORMANT;
        b.enemies[j].custom[POSITION] = position;
        b.enemies[j].custom[OWNER] = owner as f64;
        b.ally_hp[owner] = b.ally_hp[owner].min(b.ally_max_hp[owner] * (1. - s.p[0]));
        if b.phase == 2 {
            b.custom[FEAR + owner] = skill(401402002).p[0];
        }
    }
    b.note("The Vanquished Behold Woe summons four spears. Each takes +100% damage from its owner");
    if b.phase == 2 {
        b.note("Glory to All Honorable Dead applies Strife-Granted Fear");
    }
}

fn fury(b: &mut Battle) {
    let count = living(b, CONQUEST.id).count();
    retire(b, CONQUEST.id);
    b.enemies[0].locked = true;
    let s = skill(401402003);
    let ratio = s.p[0] - (4 - count.min(4)) as f64 * s.p[3] + if count == 4 { s.p[4] } else { 0. };
    for actor in 0..4 {
        b.gain_energy(actor, s.energy, 0.);
        let damage = b.ally_max_hp[actor] * ratio * (1. + b.custom[FEAR + actor]);
        b.ally_hp[actor] = (b.ally_hp[actor] - damage).max(0.);
    }
    b.note(format!(
        "Fury Falls, and All Bows to Strife consumes {count} spears"
    ));
    stop_if_defeated(b);
    if b.stop.is_empty() {
        b.interrupt(
            "The Lance's imprisonment and linked recovery are outside this first-cycle model",
        );
    }
}
