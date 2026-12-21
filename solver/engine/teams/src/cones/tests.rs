use super::*;

fn scene(team: &str, slots: &[(usize, &str, usize)]) -> State {
    let mut units = json!([{}, {}, {}, {}]);
    for &(slot, cone, tier) in slots {
        units[slot] = json!({"cone_id":cone,"superimposition":tier});
    }
    let cfg = Config::new(&json!({"team":team,"units":units,"use_tech":[false,false,false,false]}))
        .unwrap();
    State::new(cfg, 1, false)
}

fn near(actual: f64, expected: f64) {
    assert!((actual - expected).abs() < 1e-8, "{actual} != {expected}");
}

#[test]
fn rejects_unsupported_and_off_path_cones_or_invalid_ranks() {
    for (cone, tier) in [
        ("21018", 1),
        ("23064", 1),
        ("10000", 3),
        ("21065", 0),
        ("23057", 6),
    ] {
        assert!(Config::new(&json!({"team":"silver-wolf",
            "units":[{"cone_id":cone,"superimposition":tier},{},{},{}]}))
        .is_err());
    }
}

#[test]
fn generated_panels_keep_sheet_stats_and_swap_underlying_bases() {
    let cfg = Config::new(&json!({"team":"waveflair","units":[
        {"cone_id":"21065","generated":true,"superimposition":5,"cr":51.2},
        {},{"cone_id":"23050","generated":true,"be":150.},
        {"cone_id":"21066","superimposition":1}]}))
    .unwrap();
    let u = &cfg.actors[WAVE];
    near(u.cr, 0.512);
    near(cfg.actors[DAHLIA].be, 1.5);
    let catalog = catalog();
    near(
        u.base_atk,
        catalog["characters"]["1513"]["atk"].as_f64().unwrap()
            + catalog["cones"]["21065"]["base_stats"]["atk"]
                .as_f64()
                .unwrap(),
    );
    near(cfg.aha_base, 94.);
    near(scene("waveflair", &[(AHA, "23065", 5)]).cfg.aha_base, 114.);
}

#[test]
fn cogs_and_memories_share_a_turn_lock_per_wearer_and_apply_err() {
    let mut s = scene("nova", &[(TING, "20012", 5), (TRI, "21004", 1)]);
    s.energy = [0.; 4];
    s.cone_energy(TING, Some(0.12));
    s.cone_energy(TING, Some(0.12));
    s.cone_energy(TING, None);
    s.cone_energy(TRI, Some(0.));
    near(s.energy[TING], 8. * (s.u(TING).err + 0.12));
    near(s.energy[TRI], 0.);
    s.cone_energy(TRI, None);
    s.cone_energy(TRI, None);
    near(s.energy[TRI], 4. * s.u(TRI).err);
    s.end_turn(Turn {
        i: MARCH,
        extra: false,
        kind: "",
    });
    s.cone_energy(TING, None);
    near(s.energy[TING], 8. * (2. * s.u(TING).err + 0.12));
}

#[test]
fn ddd_is_triggered_only_by_the_equipped_ultimate() {
    let mut s = scene("nova", &[(TING, "21018", 5), (TRI, "20012", 1)]);
    s.gauge = [10000.; 4];
    for a in [
        Act::new("ult", TRI, -1),
        Act::new("skill", TING, HIME as i32),
    ] {
        s.after_cone_cast(a);
        assert_eq!(s.gauge, [10000.; 4]);
    }
    s.dance_advance(TRI);
    assert_eq!(s.gauge, [10000.; 4]);
    s.dance_advance(TING);
    assert_eq!(s.gauge, [7600.; 4]);
}

#[test]
fn nova_support_auras_are_unique_and_only_apply_to_the_right_path() {
    let mut s = scene("nova", &[(TING, "20005", 1), (TRI, "20005", 5)]);
    let mut m = Mods::default();
    s.cone_mods(&mut m, HIME, "ult");
    near(m.atk, 0.12);
    s = scene("nova", &[(TING, "21046", 1), (TRI, "21011", 1)]);
    for i in SLOTS {
        let mut m = Mods::default();
        s.cone_mods(&mut m, i, "basic");
        near(m.cd, if i == TING || i == TRI { 0.16 } else { 0. });
        near(m.dmg, if i == TRI { 0.12 } else { 0. });
    }
}

#[test]
fn entry_energy_does_not_retrigger_on_novas_second_wave() {
    let mut s = scene("nova", &[(HIME, "21013", 1), (MARCH, "20000", 1)]);
    let baseline = scene("nova", &[(HIME, "20006", 1)]);
    near(s.energy[HIME] - baseline.energy[HIME], 20. * s.u(HIME).err);
    assert_eq!(s.gear.arrows, 3);
    s.gear.end_turn(MARCH);
    s.energy[HIME] = 0.;
    s.nova_wave();
    near(s.energy[HIME], 0.);
    assert_eq!(s.gear.arrows, 2);
    let mut basic = Mods::default();
    let mut ult = Mods::default();
    s.cone_mods(&mut basic, HIME, "basic");
    s.cone_mods(&mut ult, HIME, "ult");
    near(basic.dmg, 0.);
    near(ult.dmg, 0.32);
}

#[test]
fn silver_wolf_and_yao_signature_effects_follow_their_cones() {
    let mut a = scene("silver-wolf", &[(SW, "23057", 1), (YG, "23054", 1)]);
    let mut b = scene("silver-wolf", &[(SW, "21064", 1), (YG, "21065", 1)]);
    near(a.cone_ignore(SW), 0.20);
    near(b.cone_ignore(SW), 0.);
    assert_eq!(a.revel.fortune, 3);
    assert_eq!(b.revel.fortune, 0);
    for s in [&mut a, &mut b] {
        s.energy[YG] = 0.;
        s.fortune_energy();
    }
    near(a.energy[YG], 15.);
    near(b.energy[YG], 0.);
}

#[test]
fn sparxie_counts_real_and_virtual_sp_without_refund_and_caps_at_four() {
    let mut s = scene("silver-wolf", &[(SPARX, "23053", 1)]);
    s.sp = 8;
    assert_eq!(s.cfg.sp_cap, 8);
    s.spend(SPARX, -1, false);
    s.spend(SPARX, -2, true);
    s.spend(SPARX, 1, false);
    near(s.cone_ignore(SPARX), 0.15);
    near(s.cone_elation(SW), 0.);
    s.spend(SPARX, -2, true);
    assert_eq!(s.sp, 8);
    near(s.cone_ignore(SPARX), 0.20);
    near(s.cone_elation(SW), 0.2);
    assert_eq!(scene("silver-wolf", &[(SPARX, "21064", 1)]).cfg.sp_cap, 5);
}

#[test]
fn pearl_signature_is_one_team_heal_fixed_energy_and_per_target_vulnerability() {
    let mut s = scene("silver-wolf", &[(PE, "23055", 1)]);
    s.hp = [1.; 4];
    s.energy[PE] = 0.;
    s.elation_cone(PE);
    assert!(s.hp[PE] > 1.);
    assert!(s.hp.iter().all(|hp| *hp == s.hp[PE]));
    near(s.energy[PE], 10.);
    for t in s.live() {
        assert_eq!(s.gear.ink[t], 3);
    }
}

#[test]
fn wearer_only_elation_counters_are_separate_from_party_auras() {
    let mut s = scene(
        "silver-wolf",
        &[
            (SW, "21066", 1),
            (YG, "21065", 1),
            (SPARX, "20023", 1),
            (PE, "21064", 1),
        ],
    );
    near(s.cone_ignore(SW), 0.);
    s.elation_cone(SW);
    near(s.cone_ignore(SW), 0.08);
    s.elation_cone(PE);
    near(s.cone_ignore(SW), 0.);
    near(s.mushy_bonus(KING), 0.06);
    for expected in [0.12, 0.24, 0.24] {
        s.elation_cone(YG);
        near(s.cone_elation(YG), expected);
    }
    near(s.cone_elation(SPARX), 0.);
    s.gear.instant = true;
    near(s.cone_elation(SPARX), 0.16);
}

#[test]
fn tomorrow_stacks_by_caster_and_brimming_only_targets_one_ally() {
    let mut s = scene(
        "silver-wolf",
        &[(SW, "22007", 1), (YG, "22007", 1), (PE, "24006", 1)],
    );
    for i in [YG, YG, SW] {
        s.after_cone_cast(Act::new("ult", i, -1));
    }
    s.after_cone_cast(Act::new("ult", PE, SW as i32));
    near(s.cone_elation(SW), 0.28);
    near(s.cone_elation(YG), 0.16);
    s.gear.end_turn(SW);
    near(s.cone_elation(SW), 0.28);
    s.gear.expire();
    near(s.cone_elation(SW), 0.12);
    near(s.cone_elation(YG), 0.16);
    s.gear.end_turn(SW);
    s.gear.expire();
    near(s.cone_elation(SW), 0.);
}

#[test]
fn shadowburn_restores_one_sp_and_scaled_energy_on_first_summon_only() {
    let mut a = scene("waveflair", &[(ROBIN, "20021", 1)]);
    let mut b = scene("waveflair", &[(ROBIN, "21052", 1)]);
    for first in [true, false] {
        for s in [&mut a, &mut b] {
            s.sp = 2;
            s.energy[ROBIN] = 0.;
            s.summer.robin.present = false;
            s.summer_act(Act::new("skill", ROBIN, -1));
            assert!(s.summer.robin.present);
        }
        assert_eq!(a.sp - b.sp, i32::from(first));
        near(
            a.energy[ROBIN] - b.energy[ROBIN],
            if first { 12. * a.u(ROBIN).err } else { 0. },
        );
    }
    let mut m = Mods::default();
    b.cone_mods(&mut m, ROBIN, "summon");
    near(m.dmg, 0.24);
    b.summer.robin.present = false;
    b.cone_mods(&mut m, ROBIN, "summon");
    near(m.dmg, 0.24);
}

#[test]
fn dahlia_cones_apply_before_hit_or_after_attack_and_expire_per_enemy() {
    for (cone, when_hit, duration) in [("21015", true, 1), ("21061", false, 2)] {
        let cfg = Config::new(&json!({"team":"waveflair","units":[{},{},
            {"cone_id":cone,"superimposition":1,"ehr":400.},{}]}))
        .unwrap();
        let mut s = State::new(cfg, 1, false);
        let before = s.mods(WAVE, Some(KING), "break");
        s.dahlia_cone_hit(KING);
        let immediate = s.mods(WAVE, Some(KING), "break");
        near(
            immediate.ignore - before.ignore,
            if when_hit { 0.12 } else { 0. },
        );
        near(immediate.vuln, before.vuln);
        s.dahlia_cone_attack(&[KING, KING]);
        let after = s.mods(WAVE, Some(KING), "break");
        near(after.vuln - before.vuln, if when_hit { 0. } else { 0.10 });
        for _ in 0..duration {
            s.summer_enemy_end(KING);
        }
        let reset = s.mods(WAVE, Some(KING), "break");
        near(reset.vuln, before.vuln);
        near(reset.ignore, before.ignore);
    }
}

#[test]
fn aha_signature_only_on_skill_and_respects_cooldown() {
    let mut s = scene("waveflair", &[(AHA, "23065", 1)]);
    let mut b = scene("waveflair", &[(AHA, "24006", 1)]);
    let skill = Act::new("skill", AHA, WAVE as i32);
    let before = s.points;
    s.summer_act(skill);
    b.summer_act(skill);
    assert_eq!(s.points - b.points, 10);
    assert_eq!(s.points - before, 10);
    s.summer_act(skill);
    assert_eq!(s.points - before, 10);
    b.after_cone_cast(skill);
    near(b.cone_elation(WAVE), 0.12);
    near(b.cone_elation(AHA), 0.);
}
