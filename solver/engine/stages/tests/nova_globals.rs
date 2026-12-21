use hsr_hoolay::run_stage;
use hsr_stages::stage_for_party;
use serde_json::json;

#[test]
fn decaying_shadow_imprisons_before_silver_wolf_protects() {
    let stage = stage_for_party("hoolay", None).unwrap();
    for enabled in [false, true] {
        let mut req = json!({"stage":"hoolay","team":"nova-moc","op":"search","seed":2,"width":1,"shared_shadow":true,"global_sw":enabled,"global_castorice":true});
        let result = run_stage(&req, stage).unwrap();
        let events = result["events"].as_array().unwrap();
        let applied = events
            .iter()
            .position(|e| {
                e["action"]
                    .as_str()
                    .unwrap()
                    .starts_with("Imprisonment delays Trailblazer")
            })
            .unwrap();
        assert_eq!(
            events[applied]["firewall"],
            json!([false, false, false, false])
        );
        let triggered = events
            .iter()
            .position(|e| e["action"].as_str().unwrap().starts_with("Silver Wolf"));
        assert_eq!(triggered.is_some(), enabled);
        if let Some(i) = triggered {
            assert!(i > applied);
            assert_eq!(events[i]["firewall"], json!([true, true, true, true]));
            assert_eq!(events[i]["av"], events[applied]["av"]);
        }
        req["op"] = json!("replay");
        req["path"] = result["path"].clone();
        assert_eq!(run_stage(&req, stage).unwrap()["events"], result["events"]);
    }
}

#[test]
fn mooncocoon_keeps_welt_alive_for_a_natural_hoolay_clear() {
    let stage = stage_for_party("hoolay", None).unwrap();
    let mut req = json!({"stage":"hoolay","team":"nova-moc","op":"search","seed":16,"width":24,"max_traces":true,
        "shared_shadow":true,"global_sw":true,"global_castorice":true,"global_aha":true,"global_aha_base_spd":106});
    let found = run_stage(&req, stage).unwrap();
    assert_eq!(found["status"], "clear");
    let save = found["events"]
        .as_array()
        .unwrap()
        .iter()
        .find(|e| {
            e["action"]
                .as_str()
                .unwrap()
                .starts_with("Castorice saves Welt")
        })
        .unwrap();
    assert_eq!(save["party_hp"][hsr_hoolay::W], 1.);
    assert_eq!(save["moon_cocoon"][hsr_hoolay::W], 2);
    req["op"] = json!("replay");
    req["path"] = found["path"].clone();
    assert_eq!(run_stage(&req, stage).unwrap()["events"], found["events"]);
    req["global_castorice"] = json!(false);
    let down = run_stage(&req, stage).unwrap();
    assert_eq!(down["reason"], "Ally defeated");
    assert_eq!(down["waves"][1], save["av"]);
    req["global_castorice"] = json!(true);
    req["global_aha"] = json!(false);
    assert_eq!(run_stage(&req, stage).unwrap()["reason"], "Cycle expired");
}
