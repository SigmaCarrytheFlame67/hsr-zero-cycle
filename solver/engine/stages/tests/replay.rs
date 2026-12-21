use hsr_stages::dispatch;
use serde_json::{json, Value};

fn request(slug: &str) -> Value {
    json!({
        "op":"search", "stage":slug, "team":"nova-moc", "seed":1,
        "width":24, "max_traces":true, "units":vec![json!({"eidolon":6});4],
    })
}

#[test]
fn two_wave_search_replay_and_independent_verification_agree() {
    for slug in ["hoolay", "swarm-nightmare", "lance-of-fury", "yabuli"] {
        let dispatch = if slug == "hoolay" {
            hsr_hoolay::dispatch
        } else {
            hsr_stages::dispatch
        };
        let mut req = request(slug);
        let planned = dispatch(&req).unwrap();
        assert!(planned["expanded"].as_u64().unwrap() > 0);
        if slug == "hoolay" {
            assert_eq!(planned["stage_id"], 30126121);
        } else {
            assert_eq!(planned["encounter"]["floor"], 12);
        }
        assert_eq!(planned["waves"].as_array().unwrap().len(), 2);
        let events = planned["events"].as_array().unwrap();
        if matches!(slug, "swarm-nightmare" | "lance-of-fury") {
            assert_eq!(planned["instants"], json!([]), "1037 supplies no Punchline");
        }
        assert!(events.iter().any(|e| e["wave"] == 2));
        for e in events {
            for key in ["enemy_hp", "barrier", "remaining"] {
                assert!(
                    e[key].as_f64().is_some_and(|f| f >= 0.),
                    "missing {key} on {slug}"
                );
            }
        }
        if slug == "yabuli" {
            assert!(events
                .iter()
                .any(|e| e["barrier_damage"].as_f64().unwrap_or(0.) > 0.));
            assert!(events.iter().any(|e| e["phase"] == 2));
            let bars = &planned["encounter"]["boss_hp"];
            assert_eq!(bars[0].as_f64().unwrap().round(), 5_106_433.);
            assert_eq!(bars[1].as_f64().unwrap(), 2. * bars[0].as_f64().unwrap());
        } else {
            assert_eq!(planned["status"], "clear", "{slug} lost its example route");
        }
        let clear = planned["status"] == "clear";
        if clear {
            assert_eq!(planned["remaining"], 0.);
            assert!(planned["waves"]
                .as_array()
                .unwrap()
                .iter()
                .all(|x| x.as_f64().unwrap() < 150.));
        } else {
            assert_eq!(planned["status"], "incomplete");
            assert!(planned["remaining"].as_f64().unwrap() > 0.);
        }

        req["op"] = json!("replay");
        req["path"] = planned["path"].clone();
        let replay = dispatch(&req).unwrap();
        assert_eq!(replay["expanded"], 0);
        assert_eq!(replay["status"] == "clear", clear);
        assert_eq!(replay["events"], planned["events"]);
        assert_eq!(replay["remaining"], planned["remaining"]);

        req["op"] = json!("verify");
        req["first"] = json!(1);
        req["verify"] = json!(3);
        let verified = dispatch(&req).unwrap();
        let wins = verified["verification"]["wins"].as_array().unwrap();
        assert_eq!(wins.contains(&json!(1)), clear);
        assert_eq!(verified["verification"]["clears"], wins.len());
        assert!(verified.get("events").is_none());
        req["op"] = json!("replay");
        req["verify"] = json!(0);
        for seed in 2..=3 {
            req["seed"] = json!(seed);
            let replay = dispatch(&req).unwrap();
            assert_eq!(wins.contains(&json!(seed)), replay["status"] == "clear");
        }
    }
}

#[test]
fn malformed_or_inapplicable_requests_never_pick_another_stage() {
    for bad in [
        json!({"op":"search","stage":"hoolay"}),
        json!({"op":"search","stage":"true-sting"}),
        json!({"op":"showcase","stage":"swarm-nightmare"}),
        json!({"op":"saved","stage":"yabuli"}),
        json!({"op":"search","stage":"yabuli","nemesis":0}),
        json!({"op":"search","stage":"swarm-nightmare","nemesis":4}),
        json!({"op":"search","stage":"swarm-nightmare","nemesis":-1}),
        json!({"op":"search","stage":"swarm-nightmare","nemesis":"Himeko"}),
        json!({"op":"search","stage":"lance-of-fury","team":"evanescia"}),
        json!({"op":"search","stage":"lance-of-fury","width":0}),
        json!({"op":"verify","stage":"yabuli","path":[],"verify":0}),
    ] {
        assert!(dispatch(&bad).is_err(), "{bad}");
    }
}

#[test]
fn nemesis_selection_is_part_of_the_replay_settings() {
    let mut req = request("swarm-nightmare");
    req["units"] = Value::Null;
    req["nemesis"] = json!(1);
    let result = dispatch(&req).unwrap();
    assert!(result["notes"]
        .as_array()
        .unwrap()
        .iter()
        .any(|n| n.as_str().unwrap().contains("Welt for Nemesis")));
    req["op"] = json!("replay");
    req["path"] = result["path"].clone();
    let replay = dispatch(&req).unwrap();
    assert_eq!(result["events"], replay["events"]);
}

#[test]
fn mem_records_real_damage_on_germs_but_not_yabulis_active_barrier() {
    let mut req = request("yabuli");
    req["trace"] = json!(true);
    let result = dispatch(&req).unwrap();
    let trace = result["trace"].as_array().unwrap();
    let mut exposed = false;
    let mut shielded_with_add = false;
    for pair in trace.windows(2) {
        let (prior, e) = (&pair[0], &pair[1]);
        if e["wave"] != 2 || prior["wave"] != 2 || e["phase"] != prior["phase"] {
            continue;
        }
        let packets = e["packets"].as_array().unwrap();
        let copied_boss = packets.iter().any(|p| p[1] == 0 && p[2] == "true");
        let copied_add = packets.iter().any(|p| p[1] != 0 && p[2] == "true");
        if prior["barrier"].as_f64().unwrap() == 0. {
            exposed |= copied_boss;
        } else if e["barrier"].as_f64().unwrap() > 0. {
            assert!(!copied_boss, "Mem recorded damage absorbed by the barrier");
            shielded_with_add |= copied_add && packets.iter().any(|p| p[1] == 0);
        }
    }
    assert!(exposed && shielded_with_add);
}
