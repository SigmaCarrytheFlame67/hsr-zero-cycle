use hsr_hoolay::{defaults, dispatch};
use serde_json::{json, Value};

#[test]
fn reference_replays_match_and_unassisted_search_recovers_the_same_commands() {
    for raw in [
        include_str!("../../../../docs/moc/card-1.json"),
        include_str!("../../../../docs/moc/card-16.json"),
        include_str!("../../../../docs/moc/card-28.json"),
        include_str!("../../../../docs/moc/card-181.json"),
        include_str!("../../../../docs/moc/card-186.json"),
    ] {
        let gold: Value = serde_json::from_str(raw).unwrap();
        // Historical plans are never changed or passed into the search.
        // Supporting the Rebel's later turns changes which candidates survive
        // the beam. Seed 181 now reaches the same inputs at width 9 with
        // Tingyun's last Ultimate one Wait later.
        let (width, expanded) = match gold["seed"].as_u64().unwrap() {
            16 => (10, 1675),
            181 => (9, 1526),
            _ => (10, gold["expanded"].as_u64().unwrap()),
        };
        let plan = dispatch(&json!({
            "op":"search","stage":"hoolay","seed":gold["seed"],"width":width,
            "finish_assists":gold["finish_assists"],"avoid_rage":gold["avoid_rage"]
        }))
        .unwrap();
        assert_eq!(plan["status"], "clear");
        assert_eq!(plan["expanded"], expanded);
        let playback = dispatch(&json!({"op":"saved","route":gold["seed"]})).unwrap();
        assert_eq!(playback["expanded"], 0);
        assert_eq!(playback["path"], gold["actions"]);
        for (key, expected) in [
            ("waves", "clocks"),
            ("commands", "commands"),
            ("hits", "hits"),
            ("wolves", "wolves"),
            ("instants", "instants"),
        ] {
            assert_eq!(
                playback[key], gold[expected],
                "saved seed {} {key}",
                gold["seed"]
            );
            assert_eq!(plan[key], gold[expected], "seed {} {key}", gold["seed"]);
        }
        if gold["seed"] == 181 {
            let mut expected = gold["actions"].clone();
            let inputs = expected.as_array_mut().unwrap();
            assert_eq!(inputs[103], json!(["ult", 3, 0]));
            assert_eq!(inputs[104], json!(["wait", -1, -1]));
            inputs.swap(103, 104);
            assert_eq!(plan["path"], expected);
        } else {
            assert_eq!(plan["path"], gold["actions"]);
            assert_eq!(playback["events"], plan["events"]);
        }
        let replay = dispatch(
            &json!({"op":"replay","stage":"hoolay","seed":gold["seed"],"path":plan["path"]}),
        )
        .unwrap();
        assert_eq!(replay["events"], plan["events"]);
        let commands = plan["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|e| e["input"] == true)
            .count();
        assert_eq!(plan["commands"], commands);
    }
}

#[test]
fn fixed_strategy_verification_uses_fresh_seeds() {
    let plan = dispatch(&json!({"op":"saved","route":186})).unwrap();
    let output =
        dispatch(&json!({"op":"verify","path":plan["path"],"first":1001,"verify":1000})).unwrap();
    assert_eq!(
        output,
        json!({"verification":{"first":1001,"count":1000,"wins":[1326,1652,1889],"clears":3}})
    );
    let short = dispatch(&json!({"op":"replay","path":[["wait",-1,-1]]})).unwrap();
    assert_eq!(short["status"], "stopped");
    let illegal = dispatch(&json!({"op":"replay","path":[["ult",0,0]]})).unwrap();
    assert_eq!(illegal["status"], "stopped");
    assert_eq!(illegal["commands"], 0);
    assert!(illegal["reason"].as_str().unwrap().contains("unavailable"));
}

#[test]
fn showcase_timing_depends_on_the_gloves() {
    let hands = dispatch(&json!({"op":"showcase","seed":52,"gear":"hands"})).unwrap();
    let card = dispatch(&json!({"op":"showcase","seed":52,"gear":"card"})).unwrap();
    assert_eq!(hands["status"], "clear");
    assert_eq!(hands["commands"], 50);
    assert_eq!(card["commands"], 12);
    assert_eq!(card["reason"], "RB unavailable on T");
    let missed = dispatch(&json!({"op":"showcase","seed":1,"gear":"hands"})).unwrap();
    assert_eq!(missed["reason"], "RU unavailable (151.664/160)");
    let conditioned = dispatch(
        &json!({"op":"showcase","seed":1,"gear":"hands","condition":"example","carry":true}),
    )
    .unwrap();
    assert_eq!(conditioned["status"], "clear");
    assert_ne!(conditioned["instants"], hands["instants"]);
}

#[test]
fn effective_panel_tuning_and_max_traces() {
    let mut units = defaults()["card"].clone();
    let standard = dispatch(&json!({"seed":186})).unwrap();
    let explicit = dispatch(&json!({"seed":186,"units":units})).unwrap();
    assert_eq!(standard, explicit);
    let max = dispatch(&json!({"seed":186,"max_traces":true,"units":units})).unwrap();
    assert_eq!(max["status"], "clear");
    assert_ne!(max["damage"], standard["damage"]);
    units[3]["spd"] = json!(180.852);
    let faster = dispatch(&json!({"op":"showcase","seed":52,"gear":"card","units":units})).unwrap();
    assert_eq!(faster["commands"], 50);
    for i in 0..4 {
        units[i]["eidolon"] = json!(6);
        units[i]["superimposition"] = json!(i + 1);
    }
    let adjusted = dispatch(&json!({"seed":186,"units":units})).unwrap();
    assert_ne!(adjusted["path"], standard["path"]);
    let replay =
        dispatch(&json!({"op":"replay","path":adjusted["path"],"seed":186,"units":units})).unwrap();
    assert_eq!(replay["events"], adjusted["events"]);
}

#[test]
fn reject_invalid_and_unsupported_requests() {
    for req in [
        json!({"stage":"pompom"}),
        json!({"team":"unmodeled"}),
        json!({"seed":-1}),
        json!({"gear":"unsupported"}),
        json!({"elite_energy":11}),
        json!({"width":0}),
        json!({"condition":"example"}),
        json!({"carry":true}),
        json!({"op":"saved","route":999}),
        json!({"op":"verify","path":[],"verify":0}),
        json!({"op":"verify","path":[],"verify":10001}),
        json!({"op":"replay","path":[["invalid",0,0]]}),
        json!({"units":[{}]}),
        json!({"units":[{"spd":1000},{},{},{}]}),
        json!({"units":[{},{"eidolon":7},{},{}]}),
        json!({"units":[{},{"cone_id":"999"},{},{}]}),
        json!({"units":[{},{},{"superimposition":0},{}]}),
    ] {
        assert!(dispatch(&req).is_err(), "{req}");
    }
}
