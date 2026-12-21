use super::*;

const FATE: [&str; 4] = ["1015", "1508", "1403", "1306"];
const DHIL: [&str; 4] = ["1213", "1202", "1106", "1217"];
const STAGES: [&str; 4] = ["hoolay", "yabuli", "swarm-nightmare", "lance-of-fury"];
fn request(stage: &str, ids: [&str; 4]) -> Value {
    json!({"op":"search","team":"party","stage":stage,"width":2,"seed":1,"trace":true,
        "units":ids.map(|id|json!({"char_id":id}))})
}
fn branch(req: &Value) -> State {
    State::new(
        Config::new(req).unwrap(),
        req["seed"].as_u64().unwrap(),
        true,
    )
}
fn close(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-6, "{a} != {b}");
}

#[test]
fn moc_has_no_shadow_panel_stats_tactics_or_pommy() {
    let mut req = request("lance-of-fury", FATE);
    req["use_tech"] = json!([false, false, false, false]);
    let mut s = branch(&req);
    close(s.max_hp[0], s.u(0).hp);
    close(s.spd[0], s.u(0).spd);
    assert_eq!(s.board().unwrap().level(), 95);
    assert_eq!(s.board().unwrap().basic_bonus(), 0.5);
    assert_eq!(s.live(), vec![0, 1]);
    let mut as_req = req.clone();
    as_req["stage"] = json!("pompom");
    let a = branch(&as_req);
    close(a.max_hp[0] - s.max_hp[0], 600.);
    close(a.spd[0] - s.spd[0], 12.);
    close(a.crit_stats(0).1 - s.crit_stats(0).1, 0.3);
    s.pl(80);
    assert_eq!((s.pommy, s.pending_pommy), (0, false));
    assert!(s
        .events
        .as_ref()
        .unwrap()
        .iter()
        .all(|e| e.get("pommy").is_none()));
}

#[test]
fn waves_reset_gauges_but_bars_keep_time_and_resources() {
    let req = request("hoolay", DHIL);
    let mut s = branch(&req);
    let sibling = s.clone();
    s.moc.as_mut().unwrap().board.as_mut().unwrap().advance(37.);
    s.av = 37.;
    s.energy[0] = 0.;
    s.sp = 4;
    for t in [0, 1] {
        s.hit(
            0,
            t,
            Hit {
                true_damage: Some(1e9),
                ..Hit::new("true", 0., 0.)
            },
        );
    }
    s.finish_action();
    assert_eq!(s.phase_change, Some(37.));
    assert_eq!(s.av, 0.);
    assert_eq!(s.gauge, [10000.; 4]);
    close(s.energy[0], 30. * s.u(0).err);
    assert_eq!(s.sp, 4);
    assert_eq!(s.board().unwrap().wave(), 2);
    assert_eq!(s.live().len(), 2); // Wolf spawned before the first input.
    assert_eq!(sibling.board().unwrap().wave(), 1);
    assert!(sibling.enemy_hp(0) > 0.);
    let energy = s.energy;
    s.moc.as_mut().unwrap().board.as_mut().unwrap().advance(5.);
    s.av = 5.;
    s.hit(
        0,
        0,
        Hit {
            true_damage: Some(1e9),
            ..Hit::new("true", 0., 0.)
        },
    );
    s.finish_action();
    assert_eq!(s.board().unwrap().phase(), 2);
    assert_eq!(s.av, 5.);
    assert_eq!(s.energy, energy); // no kill Energy on bar change
}

#[test]
fn each_stage_accepts_reordered_kits_and_replays_the_full_trace() {
    for (k, stage) in STAGES.into_iter().enumerate() {
        for mut ids in [
            DHIL,
            FATE,
            ["1102", "1004", "1303", "1412"],
            ["1014", "1509", "1303", "1412"],
        ] {
            ids.rotate_left(k);
            let mut req = request(stage, ids);
            req["tech_starter"] = json!((4 - k) % 4);
            req["global_aha"] = json!(true);
            req["global_sw"] = json!(true);
            req["global_castorice"] = json!(true);
            if stage == "swarm-nightmare" {
                req["nemesis"] = json!(2);
            }
            let plan = dispatch(&req).unwrap();
            assert!(plan["expanded"].as_u64().unwrap() > 0);
            assert!(plan["events"].as_array().unwrap().len() > 5);
            assert_eq!(plan["encounter"]["floor"], 12);
            assert_eq!(plan["executed"], plan["path"].as_array().unwrap().len());
            for e in plan["events"].as_array().unwrap() {
                assert!(e["formation"].is_array());
                assert!(e["av"].as_f64().unwrap() <= 150.);
                assert_ne!(e["actor"], "Alloy Pommy");
                if k >= 2 {
                    assert_ne!(e["actor"], "Aha");
                }
            }
            req["op"] = json!("replay");
            req["path"] = plan["path"].clone();
            let replay = dispatch(&req).unwrap();
            assert_eq!(replay["events"], plan["events"]);
            assert_eq!(replay["waves"], plan["waves"]);
            assert_eq!(replay["remaining"], plan["remaining"]);
            assert_eq!(replay["expanded"], 0);
        }
    }
}

#[test]
fn unassisted_lance_plan_is_legal_and_seed_verification_replays_it() {
    let mut req = request("lance-of-fury", FATE);
    req["width"] = json!(10);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "clear");
    assert_eq!(result["waves"].as_array().unwrap().len(), 2);
    assert!(result["waves"]
        .as_array()
        .unwrap()
        .iter()
        .all(|x| x.as_f64().unwrap() < 150.));
    req["op"] = json!("verify");
    req["path"] = result["path"].clone();
    req["verify"] = json!(6);
    req["first"] = json!(1);
    let verified = dispatch(&req).unwrap();
    assert_eq!(verified["verification"]["wins"][0], 1);
    req["op"] = json!("replay");
    req["verify"] = json!(0);
    for seed in 1..=6 {
        req["seed"] = json!(seed);
        let replay = dispatch(&req).unwrap();
        assert_eq!(
            replay["status"] == "clear",
            verified["verification"]["wins"]
                .as_array()
                .unwrap()
                .contains(&json!(seed))
        );
    }
}

#[test]
fn reject_forced_targets_wrong_nemesis_and_unknown_stages() {
    for extra in [
        json!({"forced":[2]}),
        json!({"elite_energy":9}),
        json!({"nemesis":1}),
        json!({"stage":"swarm-nightmare","nemesis":4}),
        json!({"stage":"floor-11"}),
        json!({"global_aha_base_spd":101}),
    ] {
        let mut q = request("hoolay", FATE);
        q.as_object_mut()
            .unwrap()
            .extend(extra.as_object().unwrap().clone());
        assert!(dispatch(&q).is_err());
    }
}

fn force_wave_two(s: &mut State) {
    for t in s.live() {
        s.hit(
            0,
            t,
            Hit {
                true_damage: Some(1e9),
                ..Hit::new("true", 0., 0.)
            },
        );
    }
    s.finish_action();
    assert_eq!(s.board().unwrap().wave(), 2);
}

#[test]
fn dimension_selection_and_enemy_clocks_use_welt_statuses() {
    let mut req = request("hoolay", ["1004", "1509", "1014", "1303"]);
    req["active_dim_slot"] = json!(1);
    let mut s = branch(&req);
    assert_eq!(s.cfg.dimension, Some(1));
    assert_eq!(dispatch(&req).unwrap()["active_dim_slot"], 1);
    req["active_dim_slot"] = json!(2);
    assert!(dispatch(&req).is_err());
    for t in s.live() {
        assert!(!s.has(t, Debuff::Gravity));
    }
    let clock = s.board().unwrap().next_event().unwrap();
    let t = clock.enemy.unwrap();
    let gauge = s.board().unwrap().enemies()[t].gauge;
    let speed = s.board().unwrap().enemies()[t].data.spd;
    assert!(s.debuff(0, t, Debuff::Weightless, 2, f64::INFINITY));
    assert!(s.debuff(0, t, Debuff::Slow, 1, f64::INFINITY));
    s.delay(t, 0.12);
    let b = s.moc.as_mut().unwrap().board.as_mut().unwrap();
    b.advance(1.);
    close(b.enemies()[t].gauge, gauge + 1200. - 0.85 * speed);
    s.enemy_end(t);
    close(s.enemy_modifier(t), -0.05);
    s.enemy_end(t);
    close(s.enemy_modifier(t), 0.);
    force_wave_two(&mut s);
    for key in [Debuff::Weightless, Debuff::Slow] {
        assert!(s.debuff(0, 0, key, 2, f64::INFINITY));
    }
    s.hit(
        0,
        0,
        Hit {
            true_damage: Some(1e9),
            ..Hit::new("true", 0., 0.)
        },
    );
    s.finish_action();
    assert_eq!(s.board().unwrap().phase(), 2);
    assert!(!s.has(0, Debuff::Slow));
    assert!(s.has(0, Debuff::Weightless));
    close(s.enemy_modifier(0), -0.05);
}

#[test]
fn rebloom_consumes_the_mark_once_and_uses_a_noncrit_flat_packet() {
    let mut req = request("lance-of-fury", ["1303", "1004", "1014", "1412"]);
    req["use_tech"] = json!([false, false, false, false]);
    let mut s = branch(&req);
    let mut delay = 0.;
    let t = 0;
    assert!(s.debuff(0, t, Debuff::Rebloom, u16::MAX, f64::INFINITY));
    let hp = s.enemy_hp(t);
    let expected = s.p(0, 3, 2) * s.current_be(0) + s.p(0, 3, 3);
    s.emit(Event::BeforeRecovery {
        target: t,
        delay: &mut delay,
    });
    close(delay, expected);
    assert!(!s.has(t, Debuff::Rebloom));
    let after = s.enemy_hp(t);
    assert!(hp - after > 1000.);
    let last = s.events.as_ref().unwrap().last().unwrap();
    assert_eq!(last["hits"][0]["kind"], "break");
    assert_eq!(last["hits"][0]["crit"], false);
    s.emit(Event::BeforeRecovery {
        target: t,
        delay: &mut delay,
    });
    close(delay, expected);
    close(after, s.enemy_hp(t));
}

#[test]
fn enemy_triggered_mana_burst_keeps_its_moc_snapshot() {
    let mut req = request("lance-of-fury", ["1015", "1403", "1014", "1106"]);
    req["width"] = json!(1);
    req["seed"] = json!(196);
    let result = dispatch(&req).unwrap();
    let burst = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .find(|row| row["action"] == "Mana Burst")
        .unwrap();
    assert!(burst.get("pommy").is_none());
    assert_eq!(burst["enemy_hp"], burst["hp"]);
    assert_eq!(burst["phase"], 1);
    assert!(burst["formation"].is_array());
}

#[test]
fn only_yabuli_barrier_loses_hp_and_new_shield_damage_is_not_recorded() {
    let mut s = branch(&request("yabuli", FATE));
    force_wave_two(&mut s);
    s.hit(
        0,
        0,
        Hit {
            true_damage: Some(1e9),
            ..Hit::new("true", 0., 0.)
        },
    );
    assert_eq!(s.board().unwrap().barrier(), 0.);
    s.on_board(|b| b.after_attack(0, &[0], "ult"));
    s.moc.as_mut().unwrap().hits.clear();
    let hp = s.enemy_hp(0);
    let shield = s.board().unwrap().barrier();
    assert!(shield > 1234.);
    s.hit(
        0,
        0,
        Hit {
            true_damage: Some(1234.),
            ..Hit::new("true", 0., 0.)
        },
    );
    close(s.enemy_hp(0), hp);
    close(s.board().unwrap().barrier(), shield - 1234.);
    s.hit(0, 0, Hit::new("basic", 1., 10.));
    close(s.enemy_hp(0), hp);
    let hits = &s.moc.as_ref().unwrap().hits;
    assert_eq!(hits.len(), 2);
    assert_eq!(hits[1]["recorded"], 0.);
    assert!(hits[1]["barrier_loss"].as_f64().unwrap() > 0.);
}

#[test]
fn unsupported_transition_is_identified_separately_from_deadline() {
    let mut req = request("swarm-nightmare", ["1015", "1403", "1213", "1217"]);
    req["seed"] = json!(117);
    req["width"] = json!(1);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "incomplete");
    assert_eq!(result["av"], 150.);

    let mut req = request("swarm-nightmare", ["1015", "1509", "1213", "1217"]);
    req["seed"] = json!(226);
    req["width"] = json!(1);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "incomplete");
    assert_eq!(result["av"], 150.);
    let carol = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .find(|e| {
            e["action"]
                .as_str()
                .is_some_and(|name| name.starts_with("Carol of Heat Death"))
        })
        .unwrap();
    close(carol["av"].as_f64().unwrap(), 148.26293235384);

    let mut req = request("yabuli", ["1106", "1004", "1217", "1306"]);
    req["width"] = json!(1);
    req["units"][1]["eidolon"] = json!(0);
    req["units"][2]["eidolon"] = json!(0);
    req["use_tech"] = json!([true, false, true, true]);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "unsupported");
    assert!(result["reason"].as_str().unwrap().contains("Entanglement"));
    assert!(result["remaining"].as_f64().unwrap() > 0.);

    let mut req = request("yabuli", FATE);
    req["width"] = json!(10);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "incomplete");
    assert_eq!(result["wave"], 2);
    assert_eq!(result["av"], 150.);
    assert!(result["barrier"].as_f64().unwrap() > 0.);
}

fn welt_wave_triggers(s: &State) -> usize {
    s.events
        .as_ref()
        .unwrap()
        .iter()
        .filter(|e| e["action"] == "Gravitational Imprisonment" && e["wave"] == 2)
        .count()
}

#[test]
fn welt_dimension_rolls_against_the_new_wave_without_repeating_entry_energy() {
    let mut req = request("hoolay", ["1213", "1004", "1509", "1014"]);
    req["use_tech"] = json!([false, true, false, false]);
    let mut original = branch(&req);
    original.energy[1] = 0.;
    for (seed, success) in [(1, true), (2, false)] {
        let mut s = original.clone();
        // First draws 0.134 and 0.956 bracket this Welt's chance against
        // Hoolay, who has 75% Imprisonment RES in addition to Effect RES.
        s.rng = PyRng::new(seed);
        force_wave_two(&mut s);
        assert_eq!(welt_wave_triggers(&s), 1);
        close(s.energy[1], 0.);
        assert_eq!(s.has(0, Debuff::Gravity), success);
        let enemies = s.board().unwrap().enemies();
        close(enemies[0].gauge, if success { 12000. } else { 10000. });
        close(s.enemy_modifier(0), if success { -0.10 } else { 0. });
        assert_eq!(enemies.len(), 2);
        assert!(!s.has(1, Debuff::Gravity)); // Sableclaw summoned afterwards.
        let mut next_turn = s.clone();
        next_turn.enemy_end(0);
        close(next_turn.enemy_modifier(0), 0.);

        s.hit(
            0,
            0,
            Hit {
                true_damage: Some(1e9),
                ..Hit::new("true", 0., 0.)
            },
        );
        s.finish_action();
        assert_eq!(s.board().unwrap().phase(), 2);
        assert!(!s.has(0, Debuff::Gravity));
        assert_eq!(welt_wave_triggers(&s), 1);
    }
}

#[test]
fn only_the_active_welt_dimension_applies_on_each_floor_twelve_side() {
    for stage in STAGES {
        for (enabled, selected, expected) in [(true, 1, 1), (true, 2, 0), (false, -1, 0)] {
            let mut req = request(stage, ["1213", "1004", "1509", "1014"]);
            req["use_tech"] = json!([false, enabled, enabled, false]);
            req["active_dim_slot"] = json!(selected);
            let mut s = branch(&req);
            force_wave_two(&mut s);
            assert_eq!(welt_wave_triggers(&s), expected);
            if expected == 0 {
                assert!(s.live().iter().all(|&t| !s.has(t, Debuff::Gravity)));
            }
        }
    }
}

#[path = "../../../stages/tests/support/terror.rs"]
mod terror;
#[test]
fn terrified_turn_does_not_emit_an_action_or_use_sp() {
    let mut req = request("hoolay", FATE);
    req["global_sw"] = json!(true);
    let mut s = branch(&req);
    s.moc.as_mut().unwrap().board = Some(terror::marked(0));
    s.refresh();
    let sp = s.sp;
    s.start_turn(Turn {
        i: 0,
        extra: false,
        kind: "",
    });
    assert!(s.active.is_none());
    assert_eq!(s.normal_owner, NO_ACTOR);
    assert_eq!(s.gauge[0], 10000.);
    assert_eq!(s.sp, sp);
    assert!(!s.board().unwrap().can_act(0));
    assert!(s.moc.as_ref().unwrap().guard.protected(1));
    let skipped = s.events.as_ref().unwrap().last().unwrap();
    assert_eq!(skipped["action"], "Turn skipped");
    assert_eq!(skipped["input"], false);
}

#[test]
fn huohuo_phase_one_can_remove_terrified_before_it_costs_a_turn() {
    let mut req = request("hoolay", DHIL);
    req["global_sw"] = json!(true);
    let mut s = branch(&req);
    s.moc.as_mut().unwrap().board = Some(terror::marked(0));
    s.start_turn(Turn {
        i: 0,
        extra: false,
        kind: "",
    });
    assert!(s.active.is_some_and(|turn| turn.i == 0));
    assert!(s.board().unwrap().can_act(0));
    assert!(!s.moc.as_mut().unwrap().guard.finish_action());
    assert!(s
        .events
        .as_ref()
        .unwrap()
        .iter()
        .all(|row| row["action"] != "Turn skipped"));
}
