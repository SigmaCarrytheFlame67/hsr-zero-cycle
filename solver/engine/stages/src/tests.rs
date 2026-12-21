//! Small mechanics fixtures. Explicit wave-two initialization is used only
//! here. The end-to-end tests in tests/replay.rs run both waves from entry.
use super::*;
use hsr_hoolay::Element;
use lance::Lance;
use yabuli::Yabuli;

fn fixture(stage: &'static dyn Stage, wave: u8) -> Battle<'static> {
    let mut b = Battle::for_stage(stage, 1, wave);
    // Isolate stage effects from entry techniques and incidental overkill.
    for e in &mut b.enemies {
        e.hp = e.data.hp;
        e.gauge = FULL;
        e.toughness = e.data.toughness;
    }
    // In particular, Welt's entry packet can already have started a
    // Corrosion ledger. Restore the script as well as each HP bar.
    stage.wave_start(&mut b);
    b.ally_hp = [100_000.; 4];
    b.energy.fill(0.);
    b
}

fn close(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-6, "{a} != {b}");
}

#[test]
fn floor_12_variants_and_events_distinguish_the_two_groups() {
    assert_eq!(SWARMS[0].id(), 30127121);
    assert_eq!(Lance.id(), 30127122);
    assert_eq!(Yabuli.id(), 30126122);
    close(SWARMS[0].wave(1)[0].hp, 4_462_236.7479);
    close(Lance.wave(1)[0].hp, 4_650_781.9626);
    close(Yabuli.wave(1)[0].hp, 3_631_240.0372371334);
    close(SWARMS[0].wave(2)[0].hp, 19_832_163.324);
    close(Lance.wave(2)[0].hp, 15_502_606.542);
    close(Yabuli.wave(2)[0].hp, 5_106_432.898125);
    assert_eq!(Lance.wave(2)[0].id, NIKADOR.id);
    assert!(LANCE.weak.is_empty());
    assert_eq!(YABULI.confine_res, 1.);
    assert_eq!(SWARM.confine_res, 0.5);
    assert_eq!(SWARMS[0].basic_bonus(), 0.5);
    assert_eq!(Lance.pl_per_ult(), 0);
    assert_eq!(Yabuli.pl_per_ult(), 5);
    assert_eq!(skill(503201001).p[0], 2.); // override on 503201002
}

#[test]
fn rebel_distinguishes_weakness_break_from_instant_interrupt() {
    let stage = &SWARMS[0];
    let mut b = fixture(stage, 1);
    b.enemies[0].turns = 1;
    stage.enemy_turn(&mut b, 0);
    assert_eq!(b.enemies[0].flag, 4);
    let mut copy = b.clone();
    stage.on_break(&mut copy, 0, H, Element::Fire);
    stage.on_aha(&mut copy);
    assert_eq!(copy.points, b.points);
    let initial = b.points;
    stage.on_aha(&mut b);
    assert_eq!(b.points, initial + 10);
    close(b.enemies[0].vulnerability, 0.4);
    assert_eq!(b.enemies[0].flag, 2);
}

#[test]
fn dark_sun_archer_is_a_servant_with_a_death_trigger() {
    let stage = &SWARMS[0];
    let mut b = fixture(stage, 1);
    stage.enemy_turn(&mut b, 1);
    let j = first(&b, ARCHER.id).expect("Archer was summoned");
    close(b.enemies[j].hp, ARCHER.hp * 0.7);
    close(b.enemies[j].data.atk, ARCHER.atk * 0.8);
    assert!(b.enemies[j].gauge / b.enemy_speed(j) > 150.);
    b.direct_damage(j, ARCHER.hp, H as i32);
    b.settle_kills();
    close(b.enemies[1].hp, DARK.hp * 0.88);
}

#[test]
fn blacklight_stores_half_real_loss_and_recovers_per_distinct_target() {
    let stage = &SWARMS[0];
    let mut b = fixture(stage, 1);
    let before = b.ally_hp;
    stage.enemy_turn(&mut b, 1);
    let after = b.ally_hp;
    let loss = before[H] - after[H];
    assert!(loss > 0.);
    stage.after_attack(&mut b, H, &[0, 1, 0, 1], "skill");
    close(b.ally_hp[H], after[H] + loss * 0.5 * 0.2 * 2.);
    close(b.ally_hp[T], after[T]);
    close(stage.ally_dmg_bonus(&b, H), 0.);
    b.ally_hp[H] = before[H];
    close(stage.ally_dmg_bonus(&b, H), 0.5);
    stage.after_attack(&mut b, H, &[0], "basic");
    close(stage.ally_dmg_bonus(&b, H), 0.);
}

#[test]
fn carol_with_fully_recovered_party_deals_one_attack_and_ten_energy() {
    let stage = &SWARMS[0];
    let mut b = fixture(stage, 1);
    let before = b.ally_hp;
    stage.enemy_turn(&mut b, 1);
    let archer = first(&b, ARCHER.id).unwrap();
    b.direct_damage(archer, ARCHER.hp, -1);
    b.settle_kills();
    let loss = before[H] - b.ally_hp[H];
    stage.enemy_turn(&mut b, 1);
    assert_eq!(b.enemies[1].flag, 5);

    b.ally_hp = before;
    b.energy.fill(0.);
    stage.enemy_turn(&mut b, 1);
    assert!(b.stop.is_empty(), "{}", b.stop);
    assert_eq!(b.enemies[1].flag, 1);
    close(before[H] - b.ally_hp[H], loss * 4.5 / 3.);
    assert!(b.energy[H] >= 10. && b.energy[H] < 15.);
    close(stage.ally_dmg_bonus(&b, H), 0.5);
}

#[test]
fn carol_converts_each_remaining_reserve_once_before_defense() {
    let stage = &SWARMS[0];
    let mut b = fixture(stage, 1);
    let start = b.ally_hp;
    stage.enemy_turn(&mut b, 1);
    let archer = first(&b, ARCHER.id).unwrap();
    b.direct_damage(archer, ARCHER.hp, -1);
    b.settle_kills();
    stage.enemy_turn(&mut b, 1);
    let after = b.ally_hp;
    // Two Blacklight Emissions dealt 600% ATK. Use actual HP loss to
    // isolate each slot's defense, then partially recover one of them.
    stage.after_attack(&mut b, W, &[0, 1, 0], "skill");
    b.ally_hp[T] = start[T];
    b.energy.fill(0.);
    let before = b.ally_hp;
    stage.enemy_turn(&mut b, 1);
    assert!(b.stop.is_empty(), "{}", b.stop);
    for slot in [H, W, R, T] {
        let loss = start[slot] - after[slot];
        let defense = loss / (6. * DARK.atk);
        let reserve = loss * [0.5, 0.3, 0.5, 0.][slot];
        close(
            before[slot] - b.ally_hp[slot],
            (4.5 * DARK.atk + reserve) * defense,
        );
        assert!((10.0..15.0).contains(&b.energy[slot]));
        // No Archer survived. There is nothing left to heal from Carol.
        let hp = b.ally_hp[slot];
        stage.after_attack(&mut b, slot, &[0, 1], "skill");
        close(hp, b.ally_hp[slot]);
    }
}

#[test]
fn nemesis_changes_crit_eligibility_advance_and_break_effect() {
    for who in 0..4 {
        let stage = &SWARMS[who];
        let mut b = fixture(stage, 2);
        b.gauge.fill(FULL);
        stage.enemy_turn(&mut b, 0);
        assert_eq!(b.live_targets(), vec![3, 1, 0, 2, 4]);
        assert_eq!(b.gauge[who], 0.);
        close(b.enemies[0].speed_bonus, 0.5);
        for j in 1..=4 {
            close(b.enemies[j].gauge, FULL * (0.5 + 0.25 * j as f64));
            assert!(stage.can_crit(&b, j, who));
            assert!(!stage.can_crit(&b, j, (who + 1) % 4));
            assert_eq!(stage.can_crit(&b, j, MEM), who == R);
        }
        assert_eq!(stage.break_effect_bonus(&b, who), 2.);
        assert_eq!(stage.break_effect_bonus(&b, (who + 1) % 4), 0.);
        for j in 1..=4 {
            b.direct_damage(j, STING.hp, who as i32);
        }
        b.settle_kills();
        assert_eq!(b.live_targets(), vec![0]);
        close(b.enemies[0].vulnerability, 0.9);
        assert!(b.enemies[0].broken());
        assert!(b.enemies[0].gauge >= 2. * FULL);
        assert_eq!(stage.break_effect_bonus(&b, who), 0.);
        close(b.enemies[0].speed_bonus, 0.);
    }
}

#[test]
fn mortal_instinct_starts_at_one_and_uses_per_attack_corrosion() {
    let stage = &SWARMS[W];
    let mut b = fixture(stage, 2);
    stage.enemy_turn(&mut b, 0);
    for _ in 0..2 {
        for _ in 0..3 {
            let loss = stage.on_damage(&mut b, 0, H as i32, SWARM.hp * 0.02);
            b.direct_damage(0, loss, H as i32);
        }
        stage.after_attack(&mut b, H, &[0], "skill");
    }
    for j in 1..=4 {
        stage.enemy_turn(&mut b, j);
    }
    assert_eq!(b.enemies[0].flag, 7);
    close(b.enemies[0].gauge, 0.);
    let hp = b.enemies[0].hp;
    stage.enemy_turn(&mut b, 0);
    close(b.enemies[0].hp - hp, 0.02 * SWARM.hp);
}

#[test]
fn war_armor_counts_attacks_not_individual_hit_packets() {
    let mut b = fixture(&Lance, 1);
    close(b.enemies[0].damage_scale, 0.9);
    for _ in 0..6 {
        for _ in 0..10 {
            Lance.after_hit(&mut b, 0, H, "ult", 100.);
        }
        Lance.after_attack(&mut b, H, &[0], "ult");
    }
    close(b.enemies[0].gauge, 12_000.);
    close(b.enemies[0].hp, PRAETOR.hp * 0.85);
    close(b.enemies[0].damage_scale, 1.);
    close(b.energy[H], b.max_energy(H) * 0.15);
    Lance.after_attack(&mut b, H, &[0], "skill");
    close(b.enemies[0].hp, PRAETOR.hp * 0.82);
    Lance.enemy_turn(&mut b, 0);
    close(b.enemies[0].damage_scale, 0.9);
    assert_eq!(living(&b, WARRIOR.id).count(), 2);
}

#[test]
fn devour_returns_attack_one_sixth_at_a_time_or_on_break() {
    let mut b = fixture(&Lance, 1);
    b.ally_hp = b.ally_max_hp;
    Lance.enemy_turn(&mut b, 1);
    let victim = (0..4).find(|&j| Lance.ally_atk_ratio(&b, j) < 0.).unwrap();
    let loss = b.base_atk(victim).min(1000.);
    close(-Lance.ally_atk_ratio(&b, victim) * b.base_atk(victim), loss);
    let rescuer = (victim + 1) % 4;
    Lance.after_attack(&mut b, rescuer, &[1], "basic");
    close(
        -Lance.ally_atk_ratio(&b, victim) * b.base_atk(victim),
        loss * 5. / 6.,
    );
    let mut alt = b.clone();
    for _ in 0..5 {
        Lance.after_attack(&mut alt, rescuer, &[1], "basic");
    }
    Lance.on_break(&mut b, 1, rescuer, Element::Fire);
    for state in [&b, &alt] {
        close(Lance.ally_atk_ratio(state, victim), 0.);
        close(
            Lance.ally_atk_ratio(state, rescuer) * state.base_atk(rescuer),
            loss * 0.5,
        );
    }
}

#[test]
fn lance_links_one_spear_per_avatar_and_never_appears_as_a_target() {
    let mut b = fixture(&Lance, 2);
    b.enemies[0].turns = 1;
    Lance.enemy_turn(&mut b, 0);
    assert_eq!(b.event_clocks[0], Some((0., LANCE.spd)));
    Lance.clock_event(&mut b, 0);
    assert_eq!(b.live_targets(), vec![1, 2, 0, 3, 4]);
    assert_eq!(living(&b, LANCE.id).count(), 0);
    assert_eq!(living(&b, CONQUEST.id).count(), 4);
    for (index, owner) in [(1, T), (2, R), (3, W), (4, H)] {
        Lance.before_hit(&mut b, index, owner, "basic");
        close(b.enemies[index].vulnerability, 1.);
        Lance.after_hit(&mut b, index, owner, "basic", 1.);
        close(b.enemies[index].vulnerability, 0.);
        Lance.before_hit(&mut b, index, (owner + 1) % 4, "basic");
        close(b.enemies[index].vulnerability, 0.);
        b.direct_damage(index, CONQUEST.hp, owner as i32);
        b.settle_kills();
    }
    close(b.enemies[0].hp, NIKADOR.hp * (1. - 4. * 0.135));
}

#[test]
fn glory_is_capped_and_breaking_titanic_corpus_pays_the_party() {
    let mut b = fixture(&Lance, 2);
    b.enemies[0].turns = 2;
    Lance.enemy_turn(&mut b, 0);
    close(b.enemies[0].damage_scale, 0.7);
    close(Lance.ally_dmg_bonus(&b, W), 0.30);
    Lance.on_skill(&mut b, W);
    Lance.on_ultimate(&mut b, W);
    close(Lance.ally_dmg_bonus(&b, W), 0.60);
    close(Lance.ally_err_bonus(&b, W), 0.20);
    b.energy.fill(0.);
    for _ in 0..6 {
        Lance.after_attack(&mut b, W, &[0], "skill");
    }
    close(b.enemies[0].hp, NIKADOR.hp * 0.9);
    close(b.enemies[0].damage_scale, 1.);
    for j in 0..4 {
        close(b.energy[j], b.max_energy(j) * 0.15);
    }
}

#[test]
fn first_yabuli_wave_summons_staggered_eagles_before_despawn() {
    let mut b = fixture(&Yabuli, 1);
    Yabuli.enemy_turn(&mut b, 1);
    assert_eq!(living(&b, EAGLE.id).count(), 3);
    for (j, delay) in [(2, 0.5), (3, 0.8), (4, 1.1)] {
        close(b.enemies[j].gauge, delay * FULL);
    }
    b.direct_damage(1, NOONTIDE.hp, W as i32);
    b.settle_kills();
    assert_eq!(b.live_targets(), vec![0]);
}

#[test]
fn barrier_is_inserted_after_attack_and_distinguishes_elation() {
    let mut b = fixture(&Yabuli, 2);
    let hp = b.enemies[0].data.hp;
    let allowed = Yabuli.on_damage(&mut b, 0, H as i32, hp);
    close(allowed, hp * 0.7);
    b.direct_damage(0, allowed, H as i32);
    close(Yabuli.barrier(&b), 0.);
    close(Yabuli.on_damage(&mut b, 0, H as i32, hp), 0.);
    Yabuli.after_attack(&mut b, H, &[0], "ult");
    assert!(b.enemies[0].locked);
    close(Yabuli.barrier(&b), hp * 0.65);
    assert_eq!(b.event_clocks[2], Some((FULL, 66.)));
    close(Yabuli.on_damage(&mut b, 0, H as i32, 100.), 0.);
    close(Yabuli.on_damage(&mut b, 0, -1, 100.), 0.);
    close(Yabuli.barrier(&b), hp * 0.65 - 125.);
    close(Yabuli.on_damage(&mut b, 0, -1, hp), 0.);
    close(b.enemies[0].hp, 1.);
    assert!(!b.enemies[0].locked && b.enemies[0].broken());
    close(Yabuli.barrier(&b), 0.);
    assert!(b.event_clocks[2].is_none());
    b.phase = 2;
    Yabuli.phase_start(&mut b);
    close(b.enemies[0].hp, 2. * hp);
    close(Yabuli.remaining(&b), 2. * hp * 1.65);
    let hit = Yabuli.on_damage(&mut b, 0, W as i32, hp);
    b.direct_damage(0, hit, W as i32);
    Yabuli.after_attack(&mut b, W, &[0], "skill");
    close(Yabuli.barrier(&b), hp * 1.3);
    close(b.enemies[0].speed_bonus, 0.5);
    assert_eq!(b.event_clocks[2], Some((FULL, 40.)));
}

#[test]
fn germ_death_bypasses_non_elation_reduction_and_charges_imbalance() {
    let mut b = fixture(&Yabuli, 2);
    Yabuli.clock_event(&mut b, 0);
    let hp = b.enemies[0].data.hp;
    assert_eq!(living(&b, GERM.id).count(), 2);
    let hit = Yabuli.on_damage(&mut b, 0, W as i32, hp * 0.40);
    b.direct_damage(0, hit, W as i32);
    Yabuli.after_attack(&mut b, W, &[0], "skill");
    close(b.enemies[1].gauge, FULL * 0.92);
    let shield = Yabuli.barrier(&b);
    b.direct_damage(1, GERM.hp, H as i32);
    b.settle_kills();
    close(Yabuli.barrier(&b), shield - hp * 0.02);
    Yabuli.clock_event(&mut b, 2);
    close(Yabuli.barrier(&b), shield - hp * 0.02 - shield * 0.15);
}
