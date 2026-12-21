//! End-to-end checks through the same dispatch entry point as the Web Worker.
use hsr_engine::dispatch;
use serde_json::{json, Value};

fn run(req: Value) -> Value {
    dispatch(&req).expect("valid request")
}

#[test]
fn investments_enum_is_complete_and_keeps_investments_bounded() {
    use std::collections::BTreeSet;
    let limits = [1, 1, 2, 0];
    let mut job =
        json!({"op":"alternatives","axis":"eidolons","units":limits.map(|e|json!({"eidolon":e}))});
    let list = run(job.clone());
    assert_eq!(list["count"], 11);
    assert_eq!(list["options"][0]["total"], 0);
    let mut seen = BTreeSet::new();
    for item in list["options"].as_array().unwrap() {
        let e: [u8; 4] = serde_json::from_value(item["eidolons"].clone()).unwrap();
        assert!(e.iter().zip(limits).all(|(v, cap)| *v <= cap));
        assert!(seen.insert(e));
    }
    assert!(!seen.contains(&limits));
    job["axis"] = json!("rolls");
    job["gear"] = json!({"max_subs":40,"mode":"fixed","active":[true,true,true,true]});
    job["limit"] = json!(9);
    let a = run(job.clone());
    assert_eq!(a["count"], 41);
    assert_eq!(a["options"][0], json!({"max_subs":40,"mode":"nearby"}));
    assert_eq!(a["options"][1]["max_subs"], 35);
    assert_eq!(a["options"][8]["max_subs"], 0);
    job["start"] = json!(9);
    job["limit"] = json!(64);
    let b = run(job.clone());
    let budgets: BTreeSet<_> = [&a, &b]
        .into_iter()
        .flat_map(|p| p["options"].as_array().unwrap())
        .map(|row| row["max_subs"].as_u64().unwrap())
        .collect();
    assert_eq!(budgets, (0..=40).collect());
    job["gear"]["mode"] = json!("target");
    assert_eq!(run(job.clone())["count"], 40);
    job["gear"]["max_subs"] = json!(55);
    assert!(dispatch(&job).is_err());
    job["axis"] = json!("eidolons");
    job["units"][0]["eidolon"] = json!(7);
    assert!(dispatch(&job).is_err());
}

#[test]
fn blind_evanescia_plan_replays_and_holds_out_combat_rolls() {
    let r = run(
        json!({"stage":"pompom","team":"evanescia","op":"search","seed":21,
        "width":48,"max_av":0,"buff":"banana","first":33,"verify":500,"trace":true}),
    );
    assert_eq!(r["status"], "clear");
    assert_eq!(r["av"], 0.);
    assert_eq!(r["expanded"], 4574);
    assert_eq!(r["used"], 34);
    assert_eq!(r["packets"].as_array().unwrap().len(), 315);
    assert_eq!(r["verification"]["clears"], 13);
    assert_eq!(r["verification"]["by_opening"], json!([0, 13, 0, 0]));
    assert_eq!(r["states"][0]["energy"][0], 452.236275248251);
    let same = run(json!({"op":"replay","seed":21,"path":r["path"]}));
    assert_eq!(same["events"], r["events"]);
    let pinned = run(json!({"op":"verify","path":r["path"],"forced":[1],"first":33,"verify":500}));
    assert_eq!(pinned["verification"]["clears"], 33);
    let miss = run(json!({"op":"replay","seed":1,"path":r["path"]}));
    assert_eq!(miss["status"], "stopped");
}

#[test]
fn opening_energy_and_small_percentage_inputs() {
    let mut data: Value = serde_json::from_str(include_str!("../pompom/src/data.json")).unwrap();
    let units = &mut data["units"];
    units[1]["cone_id"] = json!("23054");
    units[1]["superimposition"] = json!(1);
    units[0]["percent_points"] = json!(true);
    units[0]["cr"] = json!(1.);
    let entry = run(json!({"op":"replay","path":[],"units":units,"seed":21,"trace":true}));
    assert_eq!(entry["events"][0]["energy"][1], 105.);
    units[0]["percent_points"] = json!(false);
    units[0]["cr"] = json!(0.01);
    let legacy = run(json!({"op":"replay","path":[],"units":units,"seed":21,"trace":true}));
    assert_eq!(entry["packets"], legacy["packets"]);
}

#[test]
fn march_squad_cannot_activate_elation_thresholds_from_its_path() {
    let simulate = |planar: &str| {
        run(
            json!({"op":"search","stage":"pompom","team":"nova","seed":1,
            "width":10,"max_av":300,"buff":"empire",
            "units":[{"planar_id":planar},{},{"planar_id":planar},{}]}),
        )
    };
    let baseline = simulate("mixed");
    assert!(!baseline["events"].as_array().unwrap().is_empty());
    for set in ["325", "329"] {
        let actual = simulate(set);
        assert_eq!(actual["events"], baseline["events"]);
        assert_eq!(actual["path"], baseline["path"]);
    }
}

#[test]
fn no_auto_completed_or_illegal_replays() {
    for path in [
        json!([]),
        json!([["ult", 3, 0]]),
        json!([["skill", 0, -10]]),
    ] {
        let r = run(json!({"stage":"pompom","op":"replay","path":path,"seed":21}));
        assert_eq!(r["used"], 0);
        assert_eq!(r["status"], "stopped");
    }
    let limited = run(json!({"op":"search","width":1,"seed":1,"depth":1}));
    assert_eq!(limited["status"], "incomplete");
    let sw = run(json!({"op":"search","team":"silver-wolf","seed":1,"max_av":0}));
    assert_ne!(sw["status"], "clear");
}

#[test]
fn honest_team_and_stage_bounds() {
    for req in [
        json!({"stage":"moc-11"}),
        json!({"stage":"unknown"}),
        json!({"team":"missing"}),
        json!({"op":"verify","path":[],"verify":10001}),
        json!({"op":"replay","path":[["wait",3,0]]}),
        json!({"op":"search","seed":-1}),
        json!({"op":"search","width":0}),
        json!({"op":"search","units":[]}),
        json!({"op":"search","max_av":-1}),
        json!({"op":"search","forced":[4]}),
        json!({"op":"search","stage":"swarm-nightmare","nemesis":4}),
        json!({"op":"search","stage":"lance-of-fury","team":"unknown"}),
    ] {
        assert!(dispatch(&req).is_err(), "{req}")
    }
}

#[test]
fn legal_relic_neighbors_include_different_speed_roll_counts() {
    let data: Value = serde_json::from_str(include_str!("../pompom/src/data.json")).unwrap();
    let response = run(
        json!({"op":"variants","stage":"pompom","units":data["units"],
        "gear":{"mode":"nearby","max_subs":40,"active":[false,true,false,false]}}),
    );
    let pool = response["pool"].as_array().unwrap();
    assert!(pool[0]["build"].is_null());
    assert_eq!(pool[1]["build"]["speed_rolls"], 16);
    assert!(pool
        .iter()
        .any(|v| v["unit"]["spd"] == 176.892 && v["build"]["speed_rolls"] == 14));
    for b in pool.iter().filter(|v| !v["build"].is_null()) {
        let pieces = b["build"]["pieces"].as_array().unwrap();
        assert_eq!(pieces.len(), 6);
        for piece in pieces {
            for line in piece["lines"].as_array().unwrap() {
                assert_ne!(piece["main_key"], line["key"]);
                assert!(line["count"].as_u64().unwrap() <= 6);
            }
        }
    }
}
