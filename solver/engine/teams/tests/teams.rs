use hsr_teams::dispatch;
use serde_json::{json, Value};

fn run(req: Value) -> Value {
    dispatch(&req).expect("valid test request")
}

#[test]
fn search_and_fresh_playback_use_same_clock_and_commands() {
    for (team, seed) in [("silver-wolf", 118), ("nova", 32), ("waveflair", 24)] {
        let mut req = json!({"op":"search","stage":"pompom","team":team,"buff":"banana","max_av":300,
                           "seed":seed,"width":48,"first":1001,"verify":12});
        let plan = run(req.clone());
        assert_eq!(plan["status"], "clear");
        assert!(plan["expanded"].as_u64().unwrap() > 0);
        assert!(plan["av"].as_f64().unwrap() < 150.);
        assert_eq!(plan["phase"], 2);
        assert_eq!(plan["hp"], 0.);
        assert!(plan["events"]
            .as_array()
            .unwrap()
            .iter()
            .any(|event| event["input"] == true));
        assert_eq!(
            plan["executed"].as_u64().unwrap() as usize,
            plan["path"].as_array().unwrap().len()
        );
        req["op"] = json!("replay");
        req["path"] = plan["path"].clone();
        let replay = run(req.clone());
        for key in ["av", "events", "targets", "verification", "status"] {
            assert_eq!(plan[key], replay[key]);
        }
        req["op"] = json!("verify");
        let check = run(req);
        assert_eq!(check["verification"], plan["verification"]);
        assert!(check.get("events").is_none());
        let verify = &check["verification"];
        for (row, total) in [
            ("openings", 12),
            ("by_opening", verify["clears"].as_u64().unwrap()),
        ] {
            let sum: u64 = verify[row]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_u64().unwrap())
                .sum();
            assert_eq!(sum, total);
        }
    }
}

#[test]
fn no_positive_time_or_silent_choices_at_zero() {
    let mut req = json!({"op":"search","team":"silver-wolf","seed":1,"width":8,"max_av":0});
    let blocked = run(req.clone());
    assert_eq!(blocked["status"], "none");
    assert_eq!(blocked["expanded"], 0);
    assert_eq!(blocked["av"], 0.);
    req["team"] = json!("nova");
    let trial = run(req.clone());
    assert_eq!(trial["av"], 0.);
    assert_eq!(trial["status"], "incomplete");
    assert!(trial["expanded"].as_u64().unwrap() > 0);
    req["op"] = json!("replay");
    req["path"] = json!([["ult", 0, 0]]);
    let invalid = run(req);
    assert_eq!(invalid["status"], "stopped");
    assert_eq!(invalid["executed"], 0);
}

#[test]
fn first_hit_pins_are_reflected_in_verification() {
    let req = json!({"op":"replay","team":"nova","seed":8,"path":[],"forced":[2,null],"verify":9});
    let replay = run(req);
    assert_eq!(replay["targets"][0], 2);
    assert_eq!(replay["verification"]["openings"], json!([0, 0, 9, 0]));
    assert_eq!(replay["verification"]["clears"], 0);
}

#[test]
fn rejects_unmodeled_compositions_and_invalid_bounds() {
    for bad in [
        json!({"team":"nova","units":[{"char_id":"1506"},{},{},{}]}),
        json!({"team":"nova","units":[{"cone_id":"23057"},{},{},{}]}),
        json!({"team":"silver-wolf","units":[{"eidolon":7},{},{},{}]}),
        json!({"team":"silver-wolf","units":[{},{},{}, {"auto_spd":true}]}),
        json!({"team":"waveflair","active_dim_slot":1}),
        json!({"team":"nova","forced":[4]}),
        json!({"team":"nova","width":0}),
        json!({"team":"nova","op":"verify","verify":0,"path":[]}),
        json!({"team":"nova","op":"verify","verify":10001,"path":[]}),
        json!({"team":"nova","max_av":-0.01}),
        json!({"team":"nova","seed":2147483648_u64}),
    ] {
        assert!(dispatch(&bad).is_err(), "{bad}");
    }
}
