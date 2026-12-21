//! Focused behavior tests use the same slot order API as the browser.
use super::*;

const FATE: [&str; 4] = ["1015", "1508", "1403", "1306"];
const DHIL: [&str; 4] = ["1213", "1306", "1106", "1217"];
fn request(ids: [&str; 4]) -> Value {
    json!({"stage":"pompom","team":"party","units":ids.map(|id|json!({"char_id":id}))})
}
fn branch(ids: [&str; 4]) -> State {
    let cfg = Config::new(&request(ids)).unwrap();
    State::new(cfg, 123, false)
}
fn numbers(s: &State, i: usize) -> Value {
    s.role(i).counters(s, i)
}

#[test]
fn reject_bad_squad_and_unbuilt_relics() {
    let duplicate = request(["1015", "1508", "1403", "1015"]);
    assert!(dispatch(&duplicate).unwrap_err().contains("two slots"));
    for (key, val) in [
        ("cone_id", json!("21018")),
        ("auto_spd", json!(true)),
        ("superimposition", json!(0)),
        ("eidolon", json!(7)),
        ("planar_id", json!("missing")),
        ("spd", json!(0)),
    ] {
        let mut req = request(FATE);
        req["units"][0][key] = val;
        assert!(dispatch(&req).is_err(), "{key}");
    }
    let mut req = request(DHIL);
    req["units"][2]["cone_id"] = json!("22000");
    assert!(Config::new(&req).is_ok());
}

#[test]
fn generated_keel_requires_thirty_percent() {
    let mut req = request(FATE);
    req["units"][0]["planar_id"] = json!("310");
    req["units"][0]["res"] = json!(29.99);
    assert_eq!(Config::new(&req).unwrap().keel, 0.);
    req["units"][0]["res"] = json!(30.);
    assert_eq!(Config::new(&req).unwrap().keel, 0.1);
    req["units"][0]["generated"] = json!(false);
    req["units"][0]["res"] = json!(0.);
    assert_eq!(Config::new(&req).unwrap().keel, 0.1);
}

#[test]
fn virtual_sp_updates_sparkle_but_leaves_pool_intact() {
    let mut s = branch(DHIL);
    let mut sibling = s.clone();
    let before = s.sp;
    s.role(0).ult(&mut s, 0, -10);
    assert_eq!(numbers(&s, 0)["squama"], 3);
    assert_eq!(s.gauge[0], 0.);
    s.role(0).act(&mut s, 0, Act("basic3", 0, -10));
    assert_eq!(numbers(&s, 0)["squama"], 0);
    assert_eq!(s.sp, before);
    assert_eq!(numbers(&s, 1)["spent"], 3);
    assert_eq!(numbers(&sibling, 1)["spent"], 0);
    assert_ne!(sibling.gauge[0], 0.);
    let original = branch(DHIL).rng.getrandbits(32);
    assert_eq!(sibling.rng.getrandbits(32), original);
}

#[test]
fn freeform_preserves_archers_segment_in_every_position() {
    for mut ids in [FATE, ["1403", "1015", "1306", "1508"]] {
        for _ in 0..4 {
            let mut s = branch(ids);
            let i = s.find(Role::Archer).unwrap();
            let j = s.find(Role::Rin).unwrap();
            s.sp = 2;
            s.role(i).act(&mut s, i, Act::new("skill", i, -10));
            assert_eq!(s.sp, 0);
            assert_eq!(s.next_segment, Some("circuit"));
            assert_eq!(numbers(&s, j)["pending"], true);
            assert!(s.q.abilities.contains(&Act::new("freeform", j, -1)));
            s.role(j).resolve(&mut s, j, "freeform", -1);
            assert_eq!(numbers(&s, j)["pending"], false);
            assert_eq!(numbers(&s, j)["used"], true);
            assert!(s.sp >= 2);
            ids.rotate_left(1);
        }
    }
}

#[test]
fn tribbie_zone_recomputes_hp_and_limits_follows_per_ally() {
    let mut s = branch(FATE);
    let orig = s.max_hp;
    s.role(2).ult(&mut s, 2, 2);
    assert!(s.max_hp[2] > orig[2]);
    let first = s.max_hp;
    s.refresh();
    assert_eq!(first, s.max_hp);
    let before = s.q.abilities.len();
    for _ in 0..2 {
        s.emit(Event::AfterAction(Act("ult", 0, -10)));
    }
    assert_eq!(s.q.abilities.len(), before + 1);
    assert_eq!(numbers(&s, 2)["used"], 1);
}

#[test]
fn extra_turn_suspends_and_resumes_active_actor() {
    let mut req = request(FATE);
    req["units"][1]["eidolon"] = json!(6);
    let mut s = State::new(Config::new(&req).unwrap(), 101, false);
    s.opening = 0;
    s.active = Some(Turn {
        i: 0,
        extra: false,
        kind: "circuit",
    });
    s.energy[1] = s.u(1).energy_cap;
    s.step(Act("ult", 1, -10));
    s.settle();
    assert!(s.active.is_some_and(|t| t.extra && t.i == 1));
    assert_eq!(s.suspended.len(), 1);
    assert!(!s.legal().iter().any(|a| a.0 == "ult"));
    s.step(Act("basic", 1, -10));
    s.settle();
    assert!(s
        .active
        .is_some_and(|t| !t.extra && t.i == 0 && t.kind == "circuit"));
    assert!(s.suspended.is_empty());
}

#[test]
fn tingyun_opens_on_two_techniques_and_e6_grants_fixed_energy() {
    let mut req = request(["1217", "1213", "1202", "1106"]);
    let mut s = State::new(Config::new(&req).unwrap(), 1, false);
    assert!(s.ult_ready(2));
    s.energy[1] = 0.;
    s.role(2).ult(&mut s, 2, 1);
    assert_eq!(s.energy[1], 60.);
    req["use_tech"] = json!([true, true, false, true]);
    let s = State::new(Config::new(&req).unwrap(), 1, false);
    assert!(!s.ult_ready(2));
}

#[test]
fn exact_replay_respects_pins_and_rejects_an_unavailable_input() {
    let mut req = request(FATE);
    req["op"] = json!("replay");
    req["path"] = json!([["ult", 4, -10]]);
    req["forced"] = json!([2]);
    req["max_av"] = json!(100);
    req["verify"] = json!(8);
    let r = dispatch(&req).unwrap();
    assert_eq!(r["status"], "stopped");
    assert_eq!(r["executed"], 0);
    assert_eq!(r["targets"][0], 2);
    assert_eq!(r["verification"]["openings"], json!([0, 0, 8, 0]));
}

#[test]
fn search_replays_every_input_with_identical_resources() {
    let req = json!({"seed":4,"max_av":90,"width":4,"verify":5,"first":220});
    let result = dispatch(&req).unwrap();
    assert!(result["expanded"].as_u64().unwrap() > 0);
    let mut again = req;
    again["op"] = json!("replay");
    again["path"] = result["path"].clone();
    let replay = dispatch(&again).unwrap();
    assert_eq!(result["events"], replay["events"]);
    assert_eq!(result["executed"], result["path"].as_array().unwrap().len());
    again["op"] = json!("verify");
    let verified = dispatch(&again).unwrap();
    assert_eq!(result["verification"], verified["verification"]);
    again["op"] = json!("diagnose");
    assert!(dispatch(&again).is_ok());
}

#[test]
fn lushaka_counts_supports_and_uses_leaders_base_attack() {
    let mut req = request(FATE);
    for i in 0..4 {
        req["units"][i]["planar_id"] = json!("mixed");
    }
    req["units"][0]["planar_id"] = json!("317");
    assert_eq!(Config::new(&req).unwrap().lushaka, 0.);
    for i in 1..4 {
        req["units"][i]["planar_id"] = json!("317");
        let cfg = Config::new(&req).unwrap();
        assert_eq!(cfg.lushaka, cfg.actors[0].base_atk * 0.12 * i as f64);
        let amount = cfg.lushaka;
        req["units"][0]["atk"] = json!(4500. + i as f64);
        assert_eq!(Config::new(&req).unwrap().lushaka, amount);
    }
}

#[test]
fn penacony_buffs_other_matching_slots_and_diviner_checks_panel_speed() {
    let mut req = request(["1306", "1015", "1508", "1217"]);
    for i in 0..4 {
        req["units"][i]["planar_id"] = json!(if i < 2 { "312" } else { "mixed" });
        req["units"][i]["dmg_bonus"] = json!(0.);
    }
    req["units"][0]["cavern_id"] = json!("130");
    req["units"][0]["cr"] = json!(10.);
    for (spd, bonus) in [(119.999, 0.), (120., 0.10), (159.999, 0.10), (160., 0.18)] {
        req["units"][0]["spd"] = json!(spd);
        let cfg = Config::new(&req).unwrap();
        assert_eq!(cfg.actors.each_ref().map(|a| a.bonus), [0.1, 0.1, 0.2, 0.]);
        let s = State::new(cfg, 1, false);
        assert_eq!(s.crit_stats(0).0, 0.10 + bonus);
    }
}

#[test]
fn unforced_quartet_search_clears_before_three_hundred() {
    // The fixture provides only panels and controls, never a route.
    let examples: Value =
        serde_json::from_str(include_str!("../examples/party_requests.json")).unwrap();
    let mut req = examples[0]["request"].clone();
    assert!(req["forced"].is_null());
    assert!(req["path"].is_null());
    req["first"] = req["seed"].clone();
    req["verify"] = json!(1);
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "clear");
    assert_eq!(result["phase"], 2);
    assert!(result["av"].as_f64().unwrap() <= 300.);
    assert_eq!(result["verification"]["clears"], 1);
    assert_eq!(result["executed"], result["path"].as_array().unwrap().len());
    let inputs = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|v| v["input"] == true)
        .count();
    let actions = result["path"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|a| a[0] != "wait")
        .count();
    assert_eq!(inputs, actions);
}

fn set_squad(cavern: &str, planar: &str, cr: f64, spd: f64) -> State {
    let mut req = request(FATE);
    let actor = &mut req["units"][0];
    actor["cavern_id"] = json!(cavern);
    actor["planar_id"] = json!(planar);
    actor["cr"] = json!(cr);
    actor["spd"] = json!(spd);
    State::new(Config::new(&req).unwrap(), 5, false)
}
fn packet(s: &State, i: usize, t: usize, tag: &'static str) -> Mods {
    s.mods(Query {
        actor: i,
        target: Some(t),
        tag,
        reading: 0,
    })
}

#[test]
fn city_is_personal_and_the_party_cd_requires_a_defeat() {
    let mut s = set_squad("mixed", "326", 60., 135.);
    let before = s.mods(Query::panel(0)).atk;
    let cd = s.crit_stats(1).1;
    let other = s.mods(Query::panel(1)).atk;
    for _ in 0..4 {
        s.hit(0, KING, Hit::new("fua", 0., 0.));
    }
    assert!((s.mods(Query::panel(0)).atk - before - 0.24).abs() < 1e-9);
    assert_eq!(s.mods(Query::panel(1)).atk, other);
    assert_eq!(s.crit_stats(1).1, cd);
    s.emit(Event::TurnEnd {
        actor: 0,
        extra: true,
    });
    s.emit(Event::TurnEnd {
        actor: 0,
        extra: false,
    });
    assert!((s.mods(Query::panel(0)).atk - before - 0.24).abs() < 1e-9);
    s.emit(Event::TurnEnd {
        actor: 0,
        extra: false,
    });
    assert_eq!(s.mods(Query::panel(0)).atk, before);
    s.converging = true;
    assert!((s.crit_stats(1).1 - cd - 0.12).abs() < 1e-9);
}

#[test]
fn genius_checks_target_and_rutilant_checks_current_crit() {
    let mut s = set_squad("108", "309", 69.99, 140.);
    assert_eq!(packet(&s, 0, KING, "basic").ignore, 0.20);
    assert_eq!(packet(&s, 0, 1, "basic").ignore, 0.10);
    s.debuff(0, 1, Debuff::Quantum, 2, f64::INFINITY);
    assert_eq!(packet(&s, 0, 1, "basic").ignore, 0.20);
    assert_eq!(packet(&s, 0, 1, "basic").dmg, 0.);
    let at = set_squad("108", "309", 70., 140.);
    for tag in ["basic", "skill", "ult", "fua", "additional"] {
        let expected = if matches!(tag, "basic" | "skill") {
            0.20
        } else {
            0.
        };
        assert_eq!(packet(&at, 0, KING, tag).dmg, expected, "{tag}");
    }
    let mut against = set_squad("112", "309", 69.99, 140.);
    against.debuff(0, KING, Debuff::Quantum, 2, f64::INFINITY);
    let conditional = packet(&against, 0, KING, "skill");
    assert_eq!(conditional.crit, 0.10);
    assert_eq!(conditional.dmg, 0.);
    let poet = set_squad("124", "309", 40., 94.);
    assert_eq!(packet(&poet, 0, KING, "skill").dmg, 0.20);
    let slower = set_squad("124", "309", 40., 95.);
    assert_eq!(packet(&slower, 0, KING, "skill").dmg, 0.);
}

#[test]
fn scholar_and_navigator_follow_action_boundaries() {
    let mut s = set_squad("122", "306", 50., 140.);
    assert_eq!(packet(&s, 0, KING, "skill").dmg, 0.20);
    assert_eq!(packet(&s, 0, KING, "ult").dmg, 0.35);
    assert_eq!(packet(&s, 0, KING, "fua").dmg, 0.15);
    s.emit(Event::AfterAction(Act("ult", 0, -10)));
    let saved = s.clone();
    for _ in 0..2 {
        assert_eq!(packet(&s, 0, KING, "skill").dmg, 0.45);
    }
    s.emit(Event::AfterAction(Act("skill", 0, -10)));
    assert_eq!(packet(&s, 0, KING, "skill").dmg, 0.20);
    assert_eq!(packet(&saved, 0, KING, "skill").dmg, 0.45);
    let mut nav = set_squad("131", "mixed", 70., 140.);
    assert_eq!(packet(&nav, 0, KING, "skill").dmg, 0.18);
    nav.emit(Event::TurnStart {
        actor: 0,
        extra: false,
    });
    assert_eq!(packet(&nav, 0, KING, "skill").dmg, 0.);
    for _ in 0..4 {
        nav.emit(Event::BeforeAction(Act("skill", 0, -10)));
    }
    assert_eq!(packet(&nav, 0, KING, "ult").dmg, 0.54);
    nav.emit(Event::AfterAction(Act("ult", 0, -10)));
    assert_eq!(packet(&nav, 0, KING, "skill").dmg, 0.36);
}

#[test]
fn messenger_reads_live_speed_and_sacerdos_tracks_the_caster() {
    let mut req = request(["1015", "1202", "1306", "1217"]);
    req["units"][0] = json!({"char_id":"1015","planar_id":"311","spd":140});
    req["units"][1]["cavern_id"] = json!("121");
    req["units"][2]["cavern_id"] = json!("121");
    req["units"][3]["cavern_id"] = json!("114");
    req["units"][3]["eidolon"] = json!(0);
    req["use_tech"] = json!([false, false, false, false]);
    let mut s = State::new(Config::new(&req).unwrap(), 10, false);
    let before = s.spd[0];
    assert_eq!(packet(&s, 0, KING, "basic").dmg, 0.12);
    for _ in 0..2 {
        s.emit(Event::BeforeAction(Act("ult", 3, 3)));
    }
    s.refresh();
    assert_eq!(s.spd[0], before + s.u(0).base_spd * 0.12);
    assert_eq!(packet(&s, 0, KING, "basic").dmg, 0.18);
    for _ in 0..3 {
        s.emit(Event::BeforeAction(Act("skill", 2, 0)));
    }
    s.emit(Event::BeforeAction(Act("ult", 1, 0)));
    assert_eq!(s.mods(Query::panel(0)).cd, 0.54);
    s.emit(Event::TurnEnd {
        actor: 0,
        extra: true,
    });
    s.refresh();
    assert!(s.spd[0] > before);
    for _ in 0..2 {
        s.emit(Event::TurnEnd {
            actor: 0,
            extra: false,
        });
    }
    s.refresh();
    assert_eq!(s.spd[0], before);
    assert_eq!(s.mods(Query::panel(0)).cd, 0.);
}

#[test]
fn exclusive_dimension_follows_slot_order_and_can_be_pinned() {
    for ids in [
        ["1004", "1509", "1014", "1303"],
        ["1509", "1004", "1303", "1014"],
    ] {
        let mut req = request(ids);
        req["op"] = json!("replay");
        req["path"] = json!([]);
        assert_eq!(dispatch(&req).unwrap()["active_dim_slot"], 0);
        req["active_dim_slot"] = json!(1);
        assert_eq!(dispatch(&req).unwrap()["active_dim_slot"], 1);
        req["use_tech"] = json!([true, false, true, true]);
        assert!(dispatch(&req).is_err());
        req["active_dim_slot"] = json!(-1);
        req["use_tech"] = json!([false, true, true, true]);
        assert_eq!(dispatch(&req).unwrap()["active_dim_slot"], 1);
        req["use_tech"] = json!([false, false, true, true]);
        assert!(dispatch(&req).unwrap().get("active_dim_slot").is_none());
    }
    let mut req = request(FATE);
    req["active_dim_slot"] = json!(0);
    assert!(Config::new(&req).is_err());
}

#[test]
fn saber_overflow_survives_payment_and_joint_follow_has_two_owners() {
    let mut s = branch(["1014", "1509", "1303", "1217"]);
    let cap = s.u(0).energy_cap;
    s.energy(0, 0., cap * 2.);
    assert_eq!(numbers(&s, 0)["overflow"], 120.);
    assert_eq!(s.gauge[0], 0.);
    s.role(0).ult(&mut s, 0, 0);
    assert_eq!(numbers(&s, 0)["overflow"], 0.);
    assert_eq!(s.energy[0], 125.);
    assert_eq!(numbers(&s, 0)["enhanced"], true);
    let mut choices = vec![];
    s.role(0).actions(&s, 0, &mut choices);
    assert_eq!(choices, [Act("basic", 0, -1)]);
    let cap = s.p(1, 5, 4) as usize;
    for _ in 1..cap {
        s.emit(Event::Attack {
            actor: 1,
            targets: &[KING],
            tag: "skill",
            spent: false,
            is_summon: false,
        });
    }
    assert_eq!(numbers(&s, 1)["pending"], true);
    assert_eq!(
        s.q.abilities.iter().filter(|a| a.0 == "permission").count(),
        1
    );
    s.role(1).resolve(&mut s, 1, "permission", -1);
    assert_eq!(numbers(&s, 1)["pending"], false);
    assert_eq!(numbers(&s, 1)["tally"], 0);
    assert_eq!(numbers(&s, 0)["next"], 2.);
    assert_eq!(s.energy[0], 245.);
}

#[test]
fn ruan_mei_rebloom_extends_each_enemy_only_once_until_its_next_break() {
    let mut s = branch(["1303", "1004", "1217", "1202"]);
    s.role(0).ult(&mut s, 0, 0);
    let attack = |s: &mut State| {
        s.emit(Event::Attack {
            actor: 2,
            targets: &[KING, 1],
            tag: "basic",
            spent: false,
            is_summon: false,
        })
    };
    attack(&mut s);
    assert!(s.has(KING, Debuff::Rebloom));
    assert!(s.has(1, Debuff::Rebloom));
    let mut delay = 0.;
    s.emit(Event::BeforeRecovery {
        target: KING,
        delay: &mut delay,
    });
    assert!(delay > 0.);
    assert!(!s.has(KING, Debuff::Rebloom));
    assert!(s.has(1, Debuff::Rebloom));
    attack(&mut s);
    assert!(!s.has(KING, Debuff::Rebloom));
    s.emit(Event::Break {
        actor: 1,
        target: KING,
    });
    attack(&mut s);
    assert!(s.has(KING, Debuff::Rebloom));
}

#[test]
fn welt_stacks_delays_once_per_target_per_attack_and_ticks_slow() {
    let mut req = request(["1004", "1303", "1217", "1202"]);
    req["use_tech"] = json!([false, false, false, false]);
    let mut s = State::new(Config::new(&req).unwrap(), 1, false);
    let start = s.boss.gauge;
    assert_eq!(s.enemy_modifier(KING), 0.);
    assert!(s.debuff(0, KING, Debuff::Weightless, 1, f64::INFINITY));
    assert!(s.enemy_modifier(KING) < 0.);
    for _ in 0..3 {
        s.hit(2, KING, Hit::new("basic", 0., 0.));
    }
    assert_eq!(numbers(&s, 0)["stacks"][2], 1);
    assert_eq!(s.boss.gauge, start + 400.);
    s.finish(2, &[KING], "basic", false);
    s.hit(2, KING, Hit::new("basic", 0., 0.));
    assert_eq!(numbers(&s, 0)["stacks"][2], 2);
    assert_eq!(s.boss.gauge, start + 800.);
    s.enemy_end(KING);
    assert_eq!(numbers(&s, 0)["delays"][KING], 0);
    assert_eq!(s.enemy_modifier(KING), 0.);
}

fn peerage() -> State {
    let mut s = branch(["1015", "1412", "1303", "1217"]);
    for _ in 0..5 {
        s.sp = 5;
        s.role(1).act(&mut s, 1, Act("skill", 1, 0));
    }
    assert_eq!(numbers(&s, 1)["charge"], 6);
    s.sp = 5;
    s.energy[0] = 0.;
    s.active = Some(Turn {
        i: 0,
        extra: false,
        kind: "",
    });
    s
}

#[test]
fn cerydra_copy_gives_one_archer_segment_and_only_one_resource_payment() {
    let mut s = peerage();
    s.step(Act("skill", 0, -10));
    assert_eq!(s.sp, 3);
    assert_eq!(s.energy[0], 30. * s.u(0).err);
    assert_eq!(numbers(&s, 0)["casts"], 1);
    assert_eq!(numbers(&s, 0)["turn_casts"], 2);
    assert_eq!(numbers(&s, 1)["charge"], 0);
    assert_eq!(s.active.unwrap().kind, "circuit");
    assert!(!s.repeating);
}

#[test]
fn cerydra_copy_ending_the_wave_prevents_original_cost() {
    let mut s = peerage();
    for add in &mut s.adds {
        add.dead = true;
    }
    s.boss.hp = 1.;
    s.step(Act("skill", 0, -10));
    assert_eq!(s.phase, 2);
    assert_eq!(s.sp, 5);
    assert_eq!(s.energy[0], 0.);
    assert_eq!(numbers(&s, 1)["charge"], 0);
    assert!(!s.repeating);
}

#[test]
fn seele_queues_auto_and_resurgence_as_actions_not_abilities() {
    let mut s = branch(["1102", "1303", "1217", "1202"]);
    s.adds[0].hp = 1.;
    s.role(0).act(&mut s, 0, Act("skill", 0, -11));
    assert_eq!(numbers(&s, 0)["nightshade"], 1);
    assert_eq!(numbers(&s, 0)["pending"], true);
    // The death fills Pommy first and opens the Ultimate input window.
    assert!(s.q.actions.is_empty());
    assert!(s.q.abilities.is_empty());
    let after = s.q.after.iter().map(|a| a.0).collect::<Vec<_>>();
    assert_eq!(after, ["pommy", "sheathed_blade", "resurgence"]);
    s.q.close();
    s.opening = 0;
    let sp = s.sp;
    s.settle();
    assert_eq!(s.sp, sp);
    assert_eq!(numbers(&s, 0)["ready"], false);
    assert_eq!(numbers(&s, 0)["bonus"], true);
    assert!(s
        .active
        .is_some_and(|turn| turn.i == 0 && turn.extra && turn.kind == "resurgence"));
    assert!(!s.legal().iter().any(|a| a.0 == "ult"));
}

#[test]
fn quantum_force_field_checks_element_before_true_damage() {
    let mut s = branch(["1102", "1403", "1303", "1217"]);
    s.phase = 2;
    s.spawn_adds();
    let t = s.adds.iter().position(|a| a.elem == Elem::Quantum).unwrap() + 1;
    let before = s.enemy_hp(t);
    let mark = Hit {
        true_damage: Some(42.),
        ..Hit::new("true", 0., 0.)
    };
    // Seele's mark keeps Quantum. Tribbie uses the explicit True element.
    s.hit(0, t, mark);
    assert_eq!(s.enemy_hp(t), before);
    s.hit(
        1,
        t,
        Hit {
            elementless: true,
            ..mark
        },
    );
    assert_eq!(s.enemy_hp(t), before - 42.);
}

const STRIKERS: [&str; 4] = ["1308", "1504", "1509", "1217"];
fn strikers(e: u8, record: bool) -> State {
    let mut req = request(STRIKERS);
    req["units"][0]["eidolon"] = json!(e);
    req["use_tech"] = json!([false, false, false, false]);
    req["all_targets"] = json!(true);
    State::new(Config::new(&req).unwrap(), 7, record)
}

#[test]
fn dream_rejects_energy_relocates_once_and_skips_gilgamesh_refund() {
    let mut s = strikers(4, false);
    assert_eq!(s.energy[0], 5.);
    assert!(s.has(0, Debuff::ShrinedFire));
    s.energy(0, 50., 30.);
    assert_eq!(s.energy[0], 5.);
    s.emit(Event::TurnStart {
        actor: 0,
        extra: false,
    });
    assert_eq!(s.energy[0], 6.);
    s.emit(Event::BeforeAction(Act("skill", 1, -11)));
    for target in [1, 0, 2] {
        assert!(s.debuff(1, target, Debuff::Bait, 2, f64::INFINITY));
    }
    assert_eq!(s.energy[0], 7.);
    assert_eq!(numbers(&s, 0)["knots"], json!([7, 0, 0, 0, 0]));
    s.energy[2] = 0.;
    let interest = numbers(&s, 2)["interest"].as_u64().unwrap();
    s.emit(Event::BeforeUltimate(Act("ult", 0, -10)));
    assert_eq!(s.energy[2], 0.);
    assert!(numbers(&s, 2)["interest"].as_u64().unwrap() > interest);
}

#[test]
fn mirage_is_a_before_hit_mark_once_per_attack_and_target() {
    let mut s = strikers(0, false);
    assert_eq!(s.energy[0], 5.);
    for t in [0, 0, 1, 2, 1] {
        s.hit(0, t, Hit::new("skill", 0., 0.));
        assert!(s.has(t, Debuff::Mirage0));
    }
    assert_eq!(s.mirage_seen[0], 0b111);
    assert_eq!(s.energy[0], 6.);
    s.finish(0, &[0, 1, 2], "skill", true);
    assert_eq!(s.mirage_seen[0], 0);
    assert!(s.has(0, Debuff::Mirage0));
    s.hit(0, 0, Hit::new("skill", 0., 0.));
    assert_eq!(s.energy[0], 7.);
    s.enemy_end(0);
    assert!(!s.has(0, Debuff::Mirage0));
    assert!(s.has(1, Debuff::Mirage0));
}

#[test]
fn rainblades_resolve_explicit_aims_and_defer_mid_ult_break_refill() {
    let mut s = strikers(0, true);
    s.role(0).refill(&mut s, 0);
    let targets = s.role(0).ult_targets(&s, 0);
    assert_eq!(targets.len(), 27);
    assert!(targets.contains(&-1102));
    s.boss.tough = 1.;
    s.boss.steam = false;
    for a in &mut s.adds {
        a.field = false;
    }
    s.step(Act("ult", 0, -1102));
    let row = s
        .events
        .as_ref()
        .unwrap()
        .iter()
        .find(|r| r["action"] == "Ultimate" && r["actor"] == "Acheron")
        .unwrap();
    assert_eq!(row["rainblades"], json!([-11, -10, -12]));
    assert!(s.boss.broken);
    assert_eq!(s.energy[0], 9.);
    assert_eq!(numbers(&s, 0)["knots"][0], 9);
    assert_eq!(numbers(&s, 0)["reserve"], 0);
}

#[test]
fn e6_acheron_converts_skill_to_ultimate_and_ignores_weakness() {
    for e in [5, 6] {
        let s = strikers(e, false);
        let q = Query {
            actor: 0,
            target: Some(0),
            tag: "skill",
            ..Query::panel(0)
        };
        let m = s.mods(q);
        assert_eq!(m.is_ult, e == 6);
        assert_eq!(m.ignore_weakness, e == 6);
    }
}

#[test]
fn bait_refunds_sp_and_fixed_energy_then_rancor_consumes_a_charge() {
    let mut s = strikers(0, false);
    let sp = s.sp;
    assert_eq!(numbers(&s, 1)["bait"], -10);
    s.role(1).act(&mut s, 1, Act("skill", 1, -10));
    assert_eq!(s.sp, sp);
    assert!(numbers(&s, 1)["gluttony"].as_u64().unwrap() > 0);
    let charges = numbers(&s, 1)["charges"].as_u64().unwrap();
    s.energy[1] = 0.;
    s.finish(0, &[0], "skill", true);
    assert_eq!(s.energy[1], s.p(1, 4, 6));
    assert_eq!(numbers(&s, 1)["pending"], true);
    s.role(1).resolve(&mut s, 1, "rancor", -1);
    assert_eq!(numbers(&s, 1)["charges"], charges - 1);
    assert_eq!(numbers(&s, 1)["pending"], false);
}

#[test]
fn umbra_expires_and_refreshes_before_the_fourth_follow_up() {
    let mut s = strikers(0, false);
    let before = s.mods(Query::panel(1)).atk;
    assert!(s.has(2, Debuff::Umbra));
    for _ in 0..3 {
        s.emit(Event::TurnEnd {
            actor: 1,
            extra: false,
        });
    }
    assert!(!s.has(2, Debuff::Umbra));
    assert!((before - s.mods(Query::panel(1)).atk - 0.40).abs() < 1e-9);
    for j in 1..=4 {
        for _ in 0..10 {
            s.hit(1, 0, Hit::new("fua", 0., 0.));
            assert_eq!(s.has(0, Debuff::Umbra), j == 4);
        }
        s.finish(1, &[0], "fua", false);
    }
    assert_eq!(s.mods(Query::panel(1)).atk, before);
}

fn permansor(rank: u8, cone: &str, cavern: &str, tech: bool) -> State {
    let mut req = request(["1414", "1015", "1508", "1306"]);
    req["units"][0] = json!({"char_id":"1414","eidolon":rank,"cone_id":cone,"cavern_id":cavern});
    req["tech_starter"] = json!(1);
    req["use_tech"] = json!([tech, false, false, false]);
    State::new(Config::new(&req).unwrap(), 11, true)
}

#[test]
fn automatic_bond_counts_as_one_single_target_sacerdos_skill() {
    let mut s = permansor(0, "23051", "121", true);
    let baseline = permansor(0, "23051", "mixed", true);
    let before = baseline.mods(Query::panel(1)).cd;
    assert!((s.mods(Query::panel(1)).cd - before - 0.18).abs() < 1e-9);
    s.emit(Event::BeforeAction(Act("skill", 0, 1)));
    s.role(0).act(&mut s, 0, Act("skill", 0, 1));
    assert!((s.mods(Query::panel(1)).cd - before - 0.36).abs() < 1e-9);
    assert_eq!(
        s.mods(Query::panel(2)).cd,
        baseline.mods(Query::panel(2)).cd
    );
}

#[test]
fn dragon_keeps_elapsed_time_when_bondmate_changes() {
    let mut s = permansor(0, "23051", "mixed", false);
    assert_eq!(s.gauge[0], 6000.);
    assert!(s.summons.is_empty());
    s.energy[0] = 0.;
    s.role(0).act(&mut s, 0, Act("skill", 0, 1));
    assert_eq!(s.summons[0].spd, 165.);
    s.finish(1, &[KING], "basic", false);
    assert_eq!(s.summons[0].gauge, 8500.);
    assert!((s.energy[0] - 36. * s.u(0).err).abs() < 1e-8);
    s.role(0).act(&mut s, 0, Act("skill", 0, 2));
    s.finish(1, &[KING], "basic", false);
    assert_eq!(s.summons.len(), 1);
    assert_eq!(s.summons[0].gauge, 8500.);
    s.finish(2, &[KING], "basic", false);
    assert_eq!(s.summons[0].gauge, 7000.);
    let mut child = s.clone();
    child.elapse_summons(10.);
    assert_eq!(child.summons[0].gauge, 5350.);
    assert_eq!(s.summons[0].gauge, 7000.);
    child.hp[2] = 0.;
    child.emit(Event::Attacked {
        actor: 2,
        target: KING,
        damage: 1.,
    });
    assert!(child.summons.is_empty());
    assert!(numbers(&child, 0)["bond"].is_null());
}

#[test]
fn dragon_preserves_old_charges_and_cannot_charge_its_own_follow_up() {
    let mut s = permansor(2, "23051", "128", true);
    assert_eq!(numbers(&s, 0)["bond"], 1);
    s.role(0).act(&mut s, 0, Act("skill", 0, 0));
    let sp = s.sp;
    s.role(0).ult(&mut s, 0, 0);
    assert_eq!(s.sp, sp + 1);
    assert_eq!(numbers(&s, 0)["enhanced"], 4);
    assert_eq!(s.summons[0].gauge, 0.);
    let before = s.energy[0];
    s.summon_turn(s.summons[0].id);
    assert_eq!(s.energy[0], before);
    assert_eq!(s.summons[0].gauge, 10000.);
    assert_eq!(numbers(&s, 0)["enhanced"], 3);
    s.role(0).ult(&mut s, 0, 0);
    assert_eq!(numbers(&s, 0)["enhanced"], 7);
}

#[test]
fn dragon_shield_caps_by_recipient_and_expires_independently() {
    for (set, ratio) in [("103", 1.20), ("128", 1.22), ("mixed", 1.)] {
        let mut s = permansor(0, "23051", set, true);
        let expected = (0.2 * numbers(&s, 0)["source_atk"].as_f64().unwrap() + 400.) * ratio;
        assert!((s.shield[1] - expected).abs() < 1e-7);
        s.sp = 5;
        for _ in 0..3 {
            s.role(0).act(&mut s, 0, Act("skill", 0, 1));
        }
        assert!((s.shield[1] - 3. * expected).abs() < 1e-7);
        s.emit(Event::TurnEnd {
            actor: 1,
            extra: true,
        });
        assert_eq!(numbers(&s, 0)["turns"][1], 3);
        for _ in 0..3 {
            s.emit(Event::TurnEnd {
                actor: 1,
                extra: false,
            });
        }
        assert_eq!(s.shield[1], 0.);
        assert!(s.shield[2] > 0.);
    }
}

#[test]
fn concert_and_recluse_count_only_unbroken_shields() {
    let mut s = permansor(0, "21043", "128", true);
    let before = s.mods(Query::panel(0)).dmg;
    let cd = s.mods(Query::panel(2)).cd;
    let old = s.hp[2];
    s.take_hit(2, KING, s.shield[2] + 100.);
    assert_eq!(s.shield[2], 0.);
    assert!((s.hp[2] - old + 100.).abs() < 1e-8);
    assert!((before - s.mods(Query::panel(0)).dmg - 0.04).abs() < 1e-8);
    assert!((cd - s.mods(Query::panel(2)).cd - 0.15).abs() < 1e-8);
}

#[test]
fn redoubt_uses_lowest_current_hp_and_snapshots_summon_ownership() {
    let mut s = permansor(1, "23051", "128", true);
    s.hp = [1000., 500., 1500., 1000.];
    let heal = 0.10 * numbers(&s, 0)["source_atk"].as_f64().unwrap();
    s.emit(Event::BeforeUltimate(Act("ult", 0, 0)));
    assert!((s.hp[0] - 1000. - heal).abs() < 1e-7);
    assert!((s.hp[1] - 500. - heal * 2.).abs() < 1e-7);
    s.role(0).act(&mut s, 0, Act("skill", 0, 2));
    assert_eq!(
        numbers(&s, 0)["redoubt_dmg"],
        json!([0.24, 0.36, 0.24, 0.24])
    );
    for _ in 0..3 {
        s.emit(Event::TurnEnd {
            actor: 1,
            extra: false,
        });
    }
    assert_eq!(numbers(&s, 0)["redoubt_dmg"], json!([0.24, 0., 0.24, 0.24]));
}

#[test]
fn dragon_e6_aura_and_defense_ignore_follow_the_bond() {
    let mut s = permansor(6, "23051", "128", true);
    let base = s.mods(Query::panel(2));
    assert!(s.has(KING, Debuff::Souldragon));
    s.role(0).act(&mut s, 0, Act("skill", 0, 2));
    let m = s.mods(Query::panel(2));
    assert!((m.ignore - base.ignore - 0.12).abs() < 1e-8);
    assert!((m.dr - base.dr - 0.20).abs() < 1e-8);
    assert!(m.vuln >= 0.2);
    s.role(0).ult(&mut s, 0, 0);
    assert!((s.mods(Query::panel(2)).pen - m.pen - 0.18).abs() < 1e-8);
}
