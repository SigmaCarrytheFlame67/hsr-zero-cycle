//! Exercise the public API. No recorded rotation is a search input.
use hsr_teams::dispatch;
use serde_json::{json, Value};
const SIDES: [(&str, i32, i32); 4] = [
    ("hoolay", 30126121, 5),
    ("yabuli", 30126122, 5),
    ("swarm-nightmare", 30127121, 0),
    ("lance-of-fury", 30127122, 0),
];
const TEAMS: [&str; 3] = ["silver-wolf", "nova", "waveflair"];

fn value(v: &Value) -> f64 {
    v.as_f64().unwrap()
}
fn near(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-7, "{a} != {b}")
}

#[test]
fn stage_overrides_clear_and_replay_have_identical_results() {
    for (team, stage, seed) in [
        ("silver-wolf", "yabuli", 12),
        ("nova", "lance-of-fury", 13),
        ("waveflair", "swarm-nightmare", 1),
    ] {
        let mut req = json!({"op":"search","stage":stage,"team":team,"width":10,"seed":seed,
            "first":seed,"verify":5,"trace":true});
        let result = dispatch(&req).unwrap();
        assert_eq!(result["status"], "clear", "{team}, {stage}");
        let waves = result["waves"].as_array().unwrap();
        assert_eq!(waves.len(), 2);
        assert!(waves.iter().all(|v| value(v) < 150.));
        assert_eq!(result["remaining"], 0.);
        assert_eq!(result["used"], result["path"].as_array().unwrap().len());
        assert!(result["expanded"].as_u64().unwrap() > 0);
        assert_eq!(result["verification"]["wins"][0], seed);
        req["op"] = json!("replay");
        req["path"] = result["path"].clone();
        req["buff"] = json!("banana");
        req["max_av"] = json!(0);
        let replay = dispatch(&req).unwrap();
        for key in [
            "wave",
            "waves",
            "phase",
            "hp",
            "barrier",
            "remaining",
            "events",
            "verification",
            "targets",
            "status",
        ] {
            assert_eq!(result[key], replay[key], "{key} differs on {team} {stage}");
        }
        let events = result["events"].as_array().unwrap();
        let split = events.iter().position(|e| e["wave"] == 2).unwrap();
        near(value(&events[split - 1]["av"]), value(&waves[0]));
        near(value(&events[split]["av"]), 0.);
        assert!(events.iter().all(|e| !e["pommy"].is_number()
            && e["party_hp"]
                .as_array()
                .unwrap()
                .iter()
                .all(|v| value(v) > 0.)));
        for i in 1..events.len() {
            let row = &events[i];
            if row["action"] == "Technique" {
                assert_eq!(row["target"], "All enemies");
            }
            if let Some(id) = row["target_id"].as_u64() {
                let live = events[i - 1]["formation"].as_array().unwrap();
                let index = live.iter().position(|e| e["id"] == id).unwrap();
                let name = live[index]["name"].as_str().unwrap();
                let duplicates = live.iter().filter(|e| e["name"] == name).count();
                let label = if duplicates > 1 {
                    format!("{name} ({} of {} from left)", index + 1, live.len())
                } else {
                    name.to_owned()
                };
                assert_eq!(row["target"], label);
            }
        }
        if team == "silver-wolf" {
            assert_eq!(events[0]["target"], "All enemies");
            let before = value(&events[split - 1]["energy"][1]);
            near(value(&events[split]["energy"][1]), (before + 15.).min(180.));
            let hits = events
                .iter()
                .filter_map(|e| e["hits"].as_array())
                .flatten()
                .filter(|p| p["barrier_loss"].as_f64().unwrap_or(0.) > 0.)
                .collect::<Vec<_>>();
            assert!(!hits.is_empty());
            assert!(hits.iter().all(|p| p["recorded"] == 0.));
        }
        if team == "nova" {
            assert!(events.iter().all(|e| e["actor"] != "Aha"));
            assert!(events.iter().all(|e| e["punchline"] == 0));
        }
        if team == "waveflair" {
            assert!(events.iter().any(|e| e["songbirds_hp_ratio"].is_number()));
        }
        req["op"] = json!("verify");
        let verification = dispatch(&req).unwrap();
        assert_eq!(verification["verification"], result["verification"]);
        assert!(verification.get("events").is_none());
    }
}

#[test]
fn all_sides_and_teams_use_the_selected_board_and_clock() {
    for (stage, id, per_ult) in SIDES {
        for team in TEAMS {
            let mut req = json!({"team":team,"stage":stage,"op":"replay","path":[],"trace":true});
            if team == "nova" {
                req["path"] = json!([["ult", 3, 0]]);
            }
            let result = dispatch(&req).unwrap();
            assert_eq!(result["encounter"]["stage_id"], id);
            assert_eq!(result["wave"], 1);
            let events = result["events"].as_array().unwrap();
            assert!(!events.is_empty());
            for e in events {
                assert_eq!(e["wave"], 1);
                assert_eq!(e["phase"], 1);
                assert!(e.get("pommy").is_none() && e.get("stacks").is_none());
                assert!(e["remaining"].is_number() && e["formation"].is_array());
            }
            if team == "nova" {
                let ult = events.iter().find(|e| e["input"] == true).unwrap();
                assert_eq!(ult["punchline"], per_ult);
                near(value(&ult["energy"][0]), 150.);
            }
            if team == "silver-wolf" {
                let entry = events
                    .iter()
                    .find(|e| e["action"] == "Battle entry")
                    .unwrap();
                near(value(&entry["energy"][1]), 105.);
                assert_eq!(entry["punchline"], 4);
                assert_eq!(entry["cb"], json!([20., 20., 20., 40.]));
            }
        }
    }
}

#[test]
fn invalid_stage_pins_and_nemesis_are_rejected() {
    for bad in [
        json!({"stage":"yabuli","team":"nova","elite_energy":12}),
        json!({"stage":"yabuli","team":"silver-wolf","forced":[0]}),
        json!({"stage":"hoolay","team":"waveflair","nemesis":0}),
        json!({"stage":"swarm-nightmare","team":"waveflair","nemesis":4}),
        json!({"stage":"not-a-boss","team":"nova"}),
    ] {
        assert!(dispatch(&bad).is_err());
    }
    let req = json!({"stage":"hoolay","team":"nova","op":"replay","path":[["basic",0,-500]]});
    let result = dispatch(&req).unwrap();
    assert_eq!(result["status"], "stopped");
    assert_eq!(result["used"], 0);
}
