//! End-to-end contracts exercise the solver without a supplied rotation.
use hsr_pompom::dispatch;
use serde_json::{json, Value};

fn base(stage: &str) -> Value {
    json!({"stage":stage,"team":"evanescia","seed":2,"width":1,"trace":true})
}
fn panel() -> Value {
    serde_json::from_str::<Value>(include_str!("../src/data.json")).unwrap()["units"].clone()
}
fn close(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-7, "{a} != {b}")
}

#[test]
fn entry_uses_the_party_techniques_and_the_actual_stage() {
    let mut job = base("yabuli");
    job["op"] = json!("replay");
    job["path"] = json!([]);
    let r = dispatch(&job).unwrap();
    let log = r["events"].as_array().unwrap();
    assert_eq!(log[0]["health"], json!([2821., 3217., 2897., 2923.]));
    assert_eq!(log[0]["cb"], json!([260., 20., 20., 20.]));
    assert_eq!(log[0]["pl"], 4);
    assert_eq!(log[2]["cb"], json!([290., 20., 20., 30.]));
    close(
        log[2]["energy"][0].as_f64().unwrap(),
        240. + 50. * 1.4023940078,
    );
    let physical = &log[2]["hits"];
    assert_eq!(physical[0]["name"], "Moonlit Pegasus");
    assert_eq!(physical[1]["name"], "Noontide Gryphon");
    // 100% ATK, guaranteed CRIT, CD includes planar and live Keel,
    // level 95 defense, unbroken enemy. E1 supplies 20 points of PEN.
    let hit = 3206. * (1. + 2.77184 + 0.32 + 0.1) * 1000. / 2150. * 0.9;
    close(physical[0]["damage"].as_f64().unwrap(), hit);
    close(physical[1]["damage"].as_f64().unwrap(), hit * 1.2);
    close(physical[0]["tough"].as_f64().unwrap(), 160.);
    close(physical[1]["tough"].as_f64().unwrap(), 140.);
    assert!(!log.iter().any(|e| e["input"] == true));
    let auto: Vec<_> = log
        .iter()
        .filter(|e| e["action"] == "Elation Skill")
        .map(|e| e["actor"].as_str().unwrap())
        .collect();
    assert_eq!(auto, ["Pearl", "Yao Guang", "Evanescia", "Aeon ★ Aha"]);
    assert_eq!(log.last().unwrap()["action"], "E1 Elation Skill");
    assert_eq!(
        r["states"][0]["legal"],
        json!([["ult", 0, 0], ["wait", -1, -1]])
    );
    // Including an AS option cannot turn on King-only buffs.
    for choice in ["banana", "empire", "magic"] {
        job["buff"] = json!(choice);
        job["max_av"] = json!(0);
        assert_eq!(dispatch(&job).unwrap(), r);
    }
}

#[test]
fn stage_metadata_and_turbulence_are_not_global() {
    for (stage, id, per_ult) in [
        ("hoolay", 30126121, 5),
        ("yabuli", 30126122, 5),
        ("swarm-nightmare", 30127121, 0),
        ("lance-of-fury", 30127122, 0),
    ] {
        let mut job = base(stage);
        job["op"] = json!("replay");
        job["path"] = json!([["ult", 0, 0]]);
        let r = dispatch(&job).unwrap();
        assert_eq!(r["used"], 1);
        assert_eq!(r["encounter"]["stage_id"], id);
        let log = r["events"].as_array().unwrap();
        let i = log.iter().position(|e| e["input"] == true).unwrap();
        assert_eq!(
            log[i]["pl"].as_i64().unwrap() - log[i - 1]["pl"].as_i64().unwrap(),
            per_ult
        );
        for event in log {
            assert_eq!(event["wave"], 1);
            assert_eq!(event["phase"], 1);
            assert!(event.get("pommy").is_none() && event.get("stacks").is_none());
        }
    }
}

#[test]
fn two_wave_yabuli_plan_replays_without_hidden_inputs() {
    let mut job = base("yabuli");
    job["verify"] = json!(20);
    job["first"] = json!(101);
    let r = dispatch(&job).unwrap();
    assert_eq!(r["status"], "clear", "{}", r["reason"]);
    assert_eq!(r["waves"].as_array().unwrap().len(), 2);
    assert!(r["waves"]
        .as_array()
        .unwrap()
        .iter()
        .all(|v| v.as_f64().unwrap() < 150.));
    assert_eq!(r["used"], r["path"].as_array().unwrap().len());
    assert!(r["expanded"].as_u64().unwrap() > 0);
    close(r["remaining"].as_f64().unwrap(), 0.);
    let events = r["events"].as_array().unwrap();
    assert_eq!(
        events
            .iter()
            .filter(|e| e["action"] == "Wave 2 begins")
            .count(),
        1
    );
    assert_eq!(
        events
            .iter()
            .filter(|e| e["action"] == "Next phase")
            .count(),
        1
    );
    for phase in [1, 2] {
        assert!(events
            .iter()
            .any(|e| e["wave"] == 2 && e["phase"] == phase && e["barrier"].as_f64().unwrap() > 0.));
    }
    let wave = events
        .iter()
        .find(|e| e["action"] == "Wave 2 begins")
        .unwrap();
    close(wave["av"].as_f64().unwrap(), 0.);
    assert!(wave["stage_notes"][0]
        .as_str()
        .unwrap()
        .contains("Seed Germ"));
    let bar = events.iter().find(|e| e["action"] == "Next phase").unwrap();
    let hp = r["encounter"]["boss_hp"][0].as_f64().unwrap();
    close(wave["enemy_hp"].as_f64().unwrap(), hp);
    close(bar["enemy_hp"].as_f64().unwrap(), 2. * hp * 0.90);
    job["op"] = json!("replay");
    job["path"] = r["path"].clone();
    let played = dispatch(&job).unwrap();
    for k in [
        "status",
        "waves",
        "av",
        "events",
        "verification",
        "packets",
        "states",
        "damage",
    ] {
        assert_eq!(r[k], played[k], "{k}");
    }
    job["op"] = json!("verify");
    assert_eq!(r["verification"], dispatch(&job).unwrap()["verification"]);
    job["op"] = json!("replay");
    job["path"] = json!([["skill", 0, -10]]);
    let invalid = dispatch(&job).unwrap();
    assert_eq!(invalid["status"], "stopped");
    assert_eq!(invalid["used"], 0);
}

#[test]
fn full_search_and_exact_seed_accounting_for_each_encounter() {
    for stage in ["hoolay", "yabuli", "swarm-nightmare", "lance-of-fury"] {
        let mut job = base(stage);
        job["seed"] = json!(1);
        job["width"] = json!(10);
        job["verify"] = json!(24);
        job["first"] = json!(1001);
        let plan = dispatch(&job).unwrap();
        assert_eq!(plan["status"], "clear", "{stage}: {}", plan["reason"]);
        assert!(plan["waves"]
            .as_array()
            .unwrap()
            .iter()
            .all(|t| t.as_f64().unwrap() < 150.));
        close(plan["remaining"].as_f64().unwrap(), 0.);
        job["path"] = plan["path"].clone();
        job["op"] = json!("replay");
        job["verify"] = json!(0);
        let replay = dispatch(&job).unwrap();
        assert_eq!(plan["events"], replay["events"]);
        assert_eq!(plan["states"], replay["states"]);
        job["trace"] = json!(false);
        let mut wins = vec![];
        for seed in 1001..1025 {
            job["seed"] = json!(seed);
            let r = dispatch(&job).unwrap();
            if r["status"] == "clear" {
                wins.push(seed)
            }
        }
        assert_eq!(plan["verification"]["wins"], json!(wins));
    }
}

#[test]
fn single_block_never_feeds_aha_true_damage() {
    let mut job = base("yabuli");
    job["seed"] = json!(1);
    job["width"] = json!(10);
    let r = dispatch(&job).unwrap();
    let mut shield_hits = 0;
    let mut true_on_shield = 0;
    for event in r["events"].as_array().unwrap() {
        for h in event["hits"].as_array().into_iter().flatten() {
            let blocked = h["barrier_loss"].as_f64().unwrap();
            if blocked > 0. {
                close(h["instant_credit"].as_f64().unwrap(), 0.);
                if h["kind"] == "aha" {
                    shield_hits += 1;
                }
                if h["kind"] == "true" && event["barrier"].as_f64().unwrap() > 0. {
                    true_on_shield += 1;
                    close(h["damage"].as_f64().unwrap(), blocked);
                }
            }
        }
    }
    assert!(shield_hits > 0);
    assert!(true_on_shield > 0);
}

#[test]
fn eidolons_set_aha_debt_only_when_active() {
    let mut job = base("yabuli");
    job["op"] = json!("replay");
    job["path"] = json!([]);
    let original = dispatch(&job).unwrap();
    let hp = original["events"][0]["hp"].as_f64().unwrap();
    job["units"] = panel();
    for (e, factor) in [(0, 1.), (2, 1.), (5, 1.), (6, 0.8)] {
        job["units"][2]["eidolon"] = json!(e);
        let result = dispatch(&job).unwrap();
        close(result["events"][0]["hp"].as_f64().unwrap(), hp * factor);
    }
}

#[test]
fn no_fake_king_clear_or_mixed_request() {
    let mut job = base("yabuli");
    job["depth"] = json!(1);
    assert_eq!(dispatch(&job).unwrap()["status"], "incomplete");
    for (key, value) in [
        ("forced", json!([0])),
        ("nemesis", json!(1)),
        ("elite_energy", json!(12)),
        ("stage", json!("unknown")),
    ] {
        let mut bad = job.clone();
        bad[key] = value;
        assert!(dispatch(&bad).is_err());
    }
    job["stage"] = json!("swarm-nightmare");
    job["nemesis"] = json!(4);
    assert!(dispatch(&job).is_err());
    job["nemesis"] = json!(3);
    assert!(dispatch(&job).is_ok());
}

#[test]
fn king_reference_still_searches_and_replays() {
    let mut job = base("pompom");
    job["seed"] = json!(21);
    job["width"] = json!(48);
    let r = dispatch(&job).unwrap();
    assert_eq!(r["status"], "clear");
    close(r["av"].as_f64().unwrap(), 0.);
    assert!(r["events"]
        .as_array()
        .unwrap()
        .iter()
        .any(|e| e["actor"] == "Alloy Pommy"));
    job["path"] = r["path"].clone();
    job["op"] = json!("replay");
    let replay = dispatch(&job).unwrap();
    assert_eq!(r["events"], replay["events"]);
}
