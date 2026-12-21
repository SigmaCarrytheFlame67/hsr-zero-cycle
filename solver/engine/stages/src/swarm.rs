//! Echo of Darkness, floor 12 side 1, stage 30127121.
//! Actor flags follow Monster_W4_Claymore_02, W4_Griffin_01 and W3_Sam_01.
use super::*;
use hsr_hoolay::Element;

pub(super) struct Swarm(pub usize);

// The wave resets the custom state. During the second wave all Corrosion
// values are HP amounts, not ratios or a second health bar.
const GENE: usize = 0;
const INSTINCT: usize = 1;
const CORROSION: usize = 2;
const ATTACK_HP: usize = 3;
const GENE_END: usize = 4;
const DOT_STACKS: usize = 5;
const DOT_TURNS: usize = 6;
const STINGS_PENDING: usize = 7;
const POSITION: usize = 0;
const VULN_STACKS: usize = 1;
const VULN_TURNS: usize = 2;
const HASTE_TURNS: usize = 3;

// Party Corrosion is separate from the boss's own HP storage. Each
// RallyHP_V2 threshold is the HP a character must reach to fully recover.
const RALLY: usize = 8; // four slots
const STRONG: usize = 12; // next attack after recovery

impl Stage for Swarm {
    fn id(&self) -> u32 {
        30127121
    }
    fn pl_per_ult(&self) -> i32 {
        0
    }
    fn basic_bonus(&self) -> f64 {
        0.5
    }

    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        if wave == 1 {
            &[REBEL, DARK]
        } else {
            &[SWARM]
        }
    }

    fn formation(&self, b: &Battle) -> Vec<usize> {
        if b.wave == 2 {
            by_position(b, |e| e.custom[POSITION] as i32)
        } else {
            normal_order(b)
        }
    }

    fn wave_start(&self, b: &mut Battle) {
        if b.wave == 1 {
            b.custom.fill(0.);
        } else {
            b.custom[..RALLY].fill(0.);
        }
    }

    fn on_aha(&self, b: &mut Battle) {
        if b.wave != 1 {
            return;
        }
        if let Some(i) = first(b, REBEL.id) {
            b.rebel_instant(i);
        }
    }

    fn on_break(&self, b: &mut Battle, i: usize, _: usize, _: Element) {
        let e = &mut b.enemies[i];
        if e.data.id == DARK.id {
            e.flag = 1;
        } else if e.data.id == REBEL.id {
            b.cancel_rehearsal(i);
        } else if e.data.id == SWARM.id {
            e.flag = if b.custom[GENE] != 0. { 3 } else { 1 };
        }
    }

    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        let id = b.enemies[i].data.id;
        if id == REBEL.id {
            let hp = b.ally_hp;
            b.rocking_rebel(i);
            // An already attached controller listens to later hits too.
            rally_hit(b, hp, false);
        } else if id == DARK.id {
            dark_gryphon(b, i);
        } else if id == SWARM.id {
            self.boss_turn(b, i);
        } else if id == STING.id {
            self.sting(b, i);
        } else {
            b.interrupt("An inactive Archer reached an unsupported turn");
        }
        if b.wave == 2 {
            tick_sting_effects(&mut b.enemies[i]);
        }
    }

    fn can_crit(&self, b: &Battle, i: usize, actor: usize) -> bool {
        b.custom[GENE] == 0. || b.enemies[i].data.id != STING.id || unit(actor) == self.0
    }

    fn break_effect_bonus(&self, b: &Battle, actor: usize) -> f64 {
        if b.wave == 2 && b.custom[GENE] != 0. && unit(actor) == self.0 {
            skill(302403004).p[3]
        } else {
            0.
        }
    }

    fn cleanse(&self, b: &mut Battle, actor: usize) -> bool {
        if b.wave == 2 && actor == self.0 && b.custom[DOT_TURNS] > 0. {
            b.custom[DOT_TURNS] = 0.;
            b.custom[DOT_STACKS] = 0.;
            return true;
        }
        false
    }

    fn on_damage(&self, b: &mut Battle, i: usize, actor: i32, damage: f64) -> f64 {
        if i == 0 && b.wave == 2 && actor >= 0 {
            // Shield.OnHPChange preserves up to 1% of max HP per attack
            // as Corrosion and caps the bank at 15% of max HP.
            let s = skill(302403007);
            let allowance = (s.p[0] * SWARM.hp - b.custom[ATTACK_HP]).max(0.);
            let accepted = damage.min(allowance);
            b.custom[ATTACK_HP] += accepted;
            b.custom[CORROSION] = (b.custom[CORROSION] + accepted).min(s.p[2] * SWARM.hp);
        }
        damage
    }

    fn ally_dmg_bonus(&self, b: &Battle, actor: usize) -> f64 {
        if actor < 4 && (b.custom[STRONG + actor] > 0. || recovered(b, actor)) {
            skill(403303001).p[4]
        } else {
            0.
        }
    }

    fn after_attack(&self, b: &mut Battle, actor: usize, targets: &[usize], _: &str) {
        if actor < 4 && b.ally_hp[actor] > 0. && !targets.is_empty() {
            rally_attack(b, actor, targets);
        }
        if b.wave == 2 {
            b.custom[ATTACK_HP] = 0.;
        }
    }

    fn on_player_turn_start(&self, b: &mut Battle, actor: usize, extra: bool) {
        if b.wave != 2 || extra {
            return;
        }
        if actor != self.0 {
            return;
        }
        if b.custom[DOT_TURNS] > 0. {
            let attack = skill(802201201).p[2] * STING.atk * b.custom[DOT_STACKS];
            b.receive_single(actor, attack, 0.);
            b.custom[DOT_TURNS] -= 1.;
            if b.custom[DOT_TURNS] == 0. {
                b.custom[DOT_STACKS] = 0.;
            }
            b.note("Wind Shear on Nemesis");
            stop_if_defeated(b);
        }
    }

    fn on_enemy_death(&self, b: &mut Battle, i: usize, _: i32) {
        let id = b.enemies[i].data.id;
        if id == DARK.id {
            retire(b, ARCHER.id);
        } else if id == ARCHER.id {
            if let Some(owner) = first(b, DARK.id) {
                b.direct_damage(owner, DARK.hp * skill(403303002).p[2], -1);
                b.note("Archer defeated, Dark Sun Gryphon loses 12% max HP");
            }
        } else if id == STING.id && !b.enemies[0].dead() {
            deathrattle(b);
            // All four HP bars can be zero before the first deathrattle.
            // Settle the remaining explosions before the phase-end insert.
            b.custom[STINGS_PENDING] -= 1.;
            if b.custom[STINGS_PENDING] == 0. && !b.enemies[0].dead() {
                end_genes(b);
            }
        }
    }
}

fn recovered(b: &Battle, slot: usize) -> bool {
    let threshold = b.custom[RALLY + slot];
    threshold > 0. && b.ally_hp[slot] >= threshold
}

fn rally_hit(b: &mut Battle, before: [f64; 4], apply: bool) {
    let transfer = skill(403303001).p[1];
    for (slot, hp) in before.into_iter().enumerate() {
        let mut threshold = b.custom[RALLY + slot];
        if threshold > 0. && hp >= threshold {
            // A direct heal can finish recovery between attacks.
            threshold = 0.;
            b.custom[STRONG + slot] = 1.;
        }
        let loss = hp - b.ally_hp[slot];
        if b.ally_hp[slot] <= 0. {
            threshold = 0.;
            b.custom[STRONG + slot] = 0.;
        } else if loss > 0. && (apply || threshold > 0.) {
            // Actual HP loss, after defense. Retain any unrecovered amount.
            threshold = threshold.max(hp) - (1. - transfer) * loss;
        }
        b.custom[RALLY + slot] = threshold;
    }
}

fn rally_attack(b: &mut Battle, actor: usize, targets: &[usize]) {
    let target_hp = b.custom[RALLY + actor];
    b.custom[STRONG + actor] = 0.;
    if target_hp == 0. {
        return;
    }
    if recovered(b, actor) {
        b.custom[RALLY + actor] = 0.;
        return;
    }
    // HealMark counts each enemy once, including lethal hits. A bounce
    // returning to the same enemy does not increase the healing fraction.
    let count = targets
        .iter()
        .enumerate()
        .filter(|(n, t)| !targets[..*n].contains(t))
        .count();
    let fraction = (count as f64 * skill(403303001).p[2]).min(1.);
    let amount = (target_hp - b.ally_hp[actor]) * fraction;
    b.ally_hp[actor] += amount;
    if recovered(b, actor) {
        b.custom[RALLY + actor] = 0.;
        b.custom[STRONG + actor] = 1.;
    }
}

fn dark_attack(b: &mut Battle, i: usize) {
    let hp = b.ally_hp;
    skill(403303001).attack(b, i, "Blacklight Emission", Target::All);
    rally_hit(b, hp, true);
}

fn carol_attack(b: &mut Battle, i: usize) {
    // Settle any full heals first. The controller stores the recovery HP
    // threshold, so each ally has its own outstanding amount at cast time.
    rally_hit(b, b.ally_hp, false);
    let s = skill(403303004);
    let attack = b.enemies[i].data.atk * s.p[0];
    let mut names = Vec::with_capacity(4);
    for slot in b.party() {
        let outstanding = (b.custom[RALLY + slot] - b.ally_hp[slot]).max(0.);
        // The 55/15/15/15 split partitions ATK. Hit one has the only
        // DamageValue, already per hit (see the Blade E1 check in STAGES_47).
        // Aggregate as one attack so Energy and hit triggers fire once.
        b.receive_single(slot, attack + s.p[1] * outstanding, s.energy);
        names.push(b.actor_name(slot, NAMES[slot]));
    }
    // Both RallyHP modifiers are removed before the Archer's next attack.
    // Only Carol's attack subtracts HP.
    b.custom[RALLY..RALLY + 4].fill(0.);
    b.note(format!(
        "Dark Sun Gryphon Carol of Heat Death -> {}",
        names.join(" ")
    ));
    stop_if_defeated(b);
}

fn dark_gryphon(b: &mut Battle, i: usize) {
    if b.enemies[i].custom[6] > 0. {
        b.enemies[i].custom[6] -= 1.;
        b.note("Dark Sun Gryphon loses its turn to Revelry");
        return;
    }
    let carol = b.enemies[i].flag == 5;
    if carol {
        // Get Hyped! can bring the third action inside the first cycle.
        if b.mem_present() {
            b.interrupt("Carol of Heat Death requires summon Corrosion");
            return;
        }
        carol_attack(b, i);
        b.enemies[i].flag = 1;
    } else {
        dark_attack(b, i);
    }
    if !b.stop.is_empty() {
        return;
    }
    for j in living(b, ARCHER.id).collect::<Vec<_>>() {
        if !b.enemies[j].broken() && !b.enemies[j].imprisoned() && b.enemies[j].custom[6] == 0. {
            let hp = b.ally_hp;
            skill(403205001).attack(b, j, "Arrow of the Foul Tide", Target::All);
            rally_hit(b, hp, true);
            if !b.stop.is_empty() {
                return;
            }
        }
    }
    if carol {
        b.expire_rebel_speed(i);
        return;
    }
    if b.enemies[i].flag == 1 {
        if b.live_targets().len() < 5 {
            let s = skill(403303002);
            let j = b.spawn(EnemyDef {
                hp: ARCHER.hp * s.p[0],
                atk: ARCHER.atk * s.p[1],
                ..ARCHER
            });
            b.enemies[j].gauge = DORMANT;
            b.note("Icon of Evernight summons an Archer of the Dark Sun");
        } else {
            dark_attack(b, i);
        }
        b.enemies[i].flag = 3;
    } else {
        b.enemies[i].flag = 5;
        b.note("Prophecy of the Eclipse charges Carol of Heat Death");
    }
    b.expire_rebel_speed(i);
}

impl Swarm {
    fn boss_turn(&self, b: &mut Battle, i: usize) {
        if b.custom[GENE_END] > 0. {
            b.custom[GENE_END] = 0.;
            b.enemies[i].vulnerability -= skill(302403004).p[1];
        }
        let adds = living(b, STING.id).count() as f64;
        match b.enemies[i].flag {
            1 => {
                // Skill01Pre shares Skill01's attack parameter.
                skill(302403001).attack(b, i, "Malignform Elytra", Target::Single);
                if b.stop.is_empty() {
                    self.genes(b);
                }
            }
            3 => {
                let s = skill(302403003);
                let target = if b.custom[GENE] != 0. {
                    // Sam01CommandCaster prefers targets without Nemesis.
                    let choices: Vec<_> = b
                        .party()
                        .into_iter()
                        .filter(|&who| who != self.0 && (who != MEM || b.summon_owner() != self.0))
                        .collect();
                    if choices.is_empty() {
                        Target::Single
                    } else {
                        Target::Fixed(b.roll_target_in(&choices))
                    }
                } else {
                    Target::Single
                };
                b.strike(
                    i,
                    "Encroach, Mangle, Sate",
                    target,
                    s.p[0] + adds * s.p[1],
                    s.energy,
                );
                if !b.stop.is_empty() {
                    return;
                }
                let haste = skill(302403006);
                for j in living(b, STING.id).collect::<Vec<_>>() {
                    b.enemies[j].speed_bonus = haste.p[0] / STING.spd;
                    b.enemies[j].custom[HASTE_TURNS] = haste.p[1];
                }
                b.enemies[i].flag = 5;
                b.note("Primal Hunger grants Juvenile Stings +20 SPD for two turns");
            }
            5 => {
                let s = skill(302403001);
                b.strike(
                    i,
                    "Malignform Elytra",
                    Target::Single,
                    s.p[0] + adds * s.p[1],
                    s.energy,
                );
                if !b.stop.is_empty() {
                    return;
                }
                let s = skill(302403002);
                let bonus = adds * s.p[2];
                b.strike(
                    i,
                    "Rapacious Appendages",
                    Target::Blast(s.p[1] + bonus),
                    s.p[0] + bonus,
                    s.energy,
                );
                b.enemies[i].flag = 3;
            }
            7 => {
                let heal = b.custom[CORROSION].min(skill(302403007).p[1] * SWARM.hp);
                b.enemies[0].hp = (b.enemies[0].hp + heal).min(SWARM.hp);
                b.custom[CORROSION] -= heal;
                b.custom[INSTINCT] = 0.;
                b.enemies[i].flag = 5;
                let s = skill(302403005);
                b.strike(
                    i,
                    "Primordial Tide, Swarm of Death",
                    Target::All,
                    s.p[0] + adds * s.p[1],
                    s.energy,
                );
            }
            _ => b.interrupt("Unsupported Swarm Nightmare decision"),
        }
    }

    fn genes(&self, b: &mut Battle) {
        if b.custom[GENE] != 0. || b.live_targets().len() != 1 {
            b.interrupt("Unexpected Gene Duplication while Stings are still present");
            return;
        }
        let s = skill(302403004);
        let passive = skill(302403009);
        b.custom[GENE] = 1.;
        b.custom[STINGS_PENDING] = 4.;
        b.custom[INSTINCT] = passive.p[0];
        b.enemies[0].speed_bonus += s.p[0];
        b.enemies[0].flag = 3;
        // Before caster, after caster, first and last. Array order remains
        // stable for path replay even when a middle target dies.
        for (n, pos) in [-1., 1., -2., 2.].into_iter().enumerate() {
            let j = b.spawn(STING);
            b.enemies[j].custom[POSITION] = pos;
            b.enemies[j].gauge = FULL * (passive.p[2] + n as f64 * passive.p[3]);
        }
        b.adv_gauge(self.0, FULL * 10.);
        if self.0 == b.summon_owner() && b.mem_present() {
            b.adv_gauge(MEM, FULL * 10.);
        }
        b.note(format!(
            "Gene Duplication summons four Stings. Choose {} for Nemesis (+200% Break Effect)",
            b.actor_name(self.0, NAMES[self.0])
        ));
    }

    fn sting(&self, b: &mut Battle, i: usize) {
        let s = skill(802201201);
        s.attack(b, i, "Wingflap", Target::Fixed(self.0));
        if !b.stop.is_empty() {
            return;
        }
        // 100% base chance, level 95 Effect Hit Rate +36%.
        let chance = 1.36 * (1. - b.effect_res(self.0));
        if chance >= 1. || (chance > 0. && b.random_stream().random() < chance) {
            b.custom[DOT_STACKS] = (b.custom[DOT_STACKS] + s.p[1]).min(s.p[4]);
            b.custom[DOT_TURNS] = s.p[3];
        }
        let limit = skill(302403009).p[1];
        b.custom[INSTINCT] = (b.custom[INSTINCT] + 1.).min(limit);
        if b.custom[INSTINCT] >= limit && !b.enemies[0].dead() {
            b.enemies[0].gauge = 0.;
            b.enemies[0].flag = 7;
            b.note("Mortal Instinct reaches five and advances the boss");
        }
    }
}

fn end_genes(b: &mut Battle) {
    b.custom[GENE] = 0.;
    b.custom[INSTINCT] = 0.;
    b.custom[CORROSION] = 0.;
    b.custom[GENE_END] = 1.;
    let s = skill(302403004);
    let boss = &mut b.enemies[0];
    boss.speed_bonus -= s.p[0];
    boss.vulnerability += s.p[1];
    boss.flag = 1;
    boss.toughness = 0.;
    boss.gauge += FULL * s.p[2];
    b.note("All Stings defeated. Gene Duplication and Corrosion end, boss Breaks and takes +50% damage");
}

fn monster_damage(b: &Battle, target: usize, base: f64, element: Element) -> f64 {
    let enemy = &b.enemies[target];
    let def = b.defense_constant();
    base * def / (def + enemy.data.defense)
        * (1. - enemy.data.res[element as usize])
        * (1. + enemy.vulnerability)
        * enemy.stance_factor()
}

fn deathrattle(b: &mut Battle) {
    let s = skill(802201204);
    for j in b.live_targets() {
        let amount = monster_damage(b, j, STING.hp * s.p[0], Element::Wind);
        b.direct_damage(j, amount, -1);
        let t = &mut b.enemies[j];
        if t.dead() {
            continue;
        }
        if t.data.weak.contains(&Element::Wind) && !t.broken() && !t.locked {
            t.toughness = (t.toughness - s.p[5] / 3.).max(0.);
            if t.broken() {
                t.gauge += 0.25 * FULL;
            }
        }
        let stacks = (t.custom[VULN_STACKS] + s.p[1]).min(s.p[4]);
        t.vulnerability += s.p[2] * (stacks - t.custom[VULN_STACKS]);
        t.custom[VULN_STACKS] = stacks;
        t.custom[VULN_TURNS] = s.p[3];
    }
    b.note("Entomon Eulogy deals Wind damage and adds 10% vulnerability");
}

fn tick_sting_effects(e: &mut Enemy) {
    if e.custom[VULN_TURNS] > 0. {
        e.custom[VULN_TURNS] -= 1.;
        if e.custom[VULN_TURNS] == 0. {
            e.vulnerability -= skill(802201204).p[2] * e.custom[VULN_STACKS];
            e.custom[VULN_STACKS] = 0.;
        }
    }
    if e.custom[HASTE_TURNS] > 0. {
        e.custom[HASTE_TURNS] -= 1.;
        if e.custom[HASTE_TURNS] == 0. {
            e.speed_bonus = 0.;
        }
    }
}
