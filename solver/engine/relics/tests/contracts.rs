use hsr_relics::dispatch;
use serde_json::{json, Value};
use std::collections::BTreeSet;

fn eva() -> Value {
    json!({"char_id":"1505","eidolon":1,"cone_id":"23058","superimposition":1,
        "cavern_id":"110","planar_id":"325","spd":111.,"cr":70.356,"cd":277.184,
        "atk":3206.,"defense":1020.,"hp":2821.,"dmg_bonus":0.,"err":140.23940078})
}
fn inspect(build: &Value) {
    let pieces = build["pieces"].as_array().unwrap();
    assert_eq!(pieces.len(), 6);
    let mut speed = 0;
    let mut total = 0;
    let mut useful = 0;
    let mut reconstructed = build["speed_base"].as_f64().unwrap();
    for p in pieces {
        let initial = p["initial"].as_u64().unwrap();
        assert!(matches!(initial, 3 | 4));
        let mut names = BTreeSet::new();
        let mut rolls = 0;
        if p["main_key"] == "SpeedDelta" {
            reconstructed += p["main_value"].as_f64().unwrap();
        }
        for line in p["lines"].as_array().unwrap() {
            assert!(names.insert(line["key"].as_str().unwrap()));
            assert_ne!(p["main_key"], line["key"]);
            let n = line["count"].as_u64().unwrap();
            assert!((1..=initial + 2).contains(&n));
            rolls += n;
            if line["counted"] == true {
                useful += n;
            }
            let tiers = line["tiers"].as_array().unwrap();
            assert_eq!(tiers.len(), n as usize);
            assert!(tiers.iter().all(|t| t.as_u64().unwrap() <= 2));
            if line["key"] == "SpeedDelta" {
                speed += n;
                for t in tiers {
                    reconstructed += 2. + 0.3 * t.as_f64().unwrap();
                }
            }
        }
        assert_eq!(names.len(), 4);
        assert_eq!(rolls, initial + 5);
        total += rolls;
    }
    assert!((reconstructed - build["spd"].as_f64().unwrap()).abs() < 1e-8);
    assert_eq!(speed, build["speed_rolls"]);
    assert_eq!(total, build["total"]);
    assert_eq!(useful, build["useful"]);
    assert!(useful <= build["budget"].as_u64().unwrap());
}

#[test]
fn reference_panel_uses_rebuilt_stats() {
    let result = dispatch(&json!({"op":"build","units":[eva()],"grid":true})).unwrap();
    let b = &result["builds"][0];
    inspect(b);
    assert_eq!(b["spd"], 111.);
    assert_eq!(b["speed_rolls"], 1);
    assert_eq!(b["useful"], 40);
    assert_eq!(b["speed_base"], 109.);
    assert_eq!(b["panel"]["atk"], 3128.1701883495048);
    assert_eq!(b["panel"]["err"], 1.402394015);
    assert_eq!(b["panel"]["cd"], 2.7394400068);
    assert_eq!(result["units"][0]["cr"], 100. * 0.7035600032);
    assert_eq!(result["units"][0]["generated"], true);
    let grid = b["speed_grid"].as_array().unwrap();
    assert!(grid.windows(2).all(|ab| ab[0].as_f64() < ab[1].as_f64()));
}

#[test]
fn boots_exclude_speed_and_starting_lines_limit_rolls() {
    for (initial, boots, expected) in [
        (4, "speed", 30),
        (3, "SPD", 25),
        (4, "atk", 36),
        (3, "ATK%", 30),
    ] {
        let mut unit = eva();
        unit["spd_target"] = json!(300);
        unit["initial_substats"] = json!(initial);
        unit["relic_mains"] = json!({"boots":boots});
        let res = dispatch(&json!({"op":"tune","units":[unit],"max_subs":54})).unwrap();
        let b = &res["builds"][0];
        inspect(b);
        assert_eq!(b["speed_rolls"], expected);
        assert_eq!(b["speed_bounds"][1], b["spd"]);
    }
}

#[test]
fn strict_budget_and_tier_locks() {
    for budget in [0, 1, 5, 15, 27, 40, 48, 54] {
        for tier in [0, 1, 2] {
            let mut unit = eva();
            unit["speed_tier"] = json!(tier);
            unit["substat_tier"] = json!(tier);
            unit["spd_target"] = json!(188.4);
            unit["max_subs"] = json!(budget);
            let res = dispatch(&json!({"op":"build","units":[unit]})).unwrap();
            let b = &res["builds"][0];
            inspect(b);
            for p in b["pieces"].as_array().unwrap() {
                for line in p["lines"].as_array().unwrap() {
                    let expected = if line["counted"] == true { tier } else { 0 };
                    assert!(line["tiers"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .all(|t| t == expected));
                }
            }
        }
    }
}

#[test]
fn base_speed_passive_precedes_percentage_bonus() {
    let aha = json!({"char_id":1511,"cone_id":23065,"cavern_id":133,"planar_id":329,
        "superimposition":1,"spd":162.});
    let res = dispatch(&json!({"op":"build","units":[aha]})).unwrap();
    assert_eq!(res["builds"][0]["speed_base"], 123.72);
    assert_eq!(res["units"][0]["spd"], 162.02);
    let compact = dispatch(&json!({"op":"tune","units":[aha],"compact":true})).unwrap();
    assert_eq!(compact["units"], res["units"]);
    assert!(compact["builds"][0].get("pieces").is_none());
}

#[test]
fn rejects_impossible_requests() {
    for (key, bad) in [
        ("initial_substats", json!(5)),
        ("max_subs", json!(55)),
        ("speed_tier", json!(3)),
        ("substat_tier", json!(-1)),
        ("spd_target", json!("NaN")),
        ("char_id", json!(123456)),
        ("cavern_id", json!("308")),
        ("planar_id", json!("110")),
        ("eidolon", json!(7)),
        ("relic_mains", json!({"head":"speed"})),
        ("relic_mains", json!({"body":"ERR"})),
        ("relic_mains", json!({"feet":"ATK%","boots":"SPD"})),
    ] {
        let mut item = eva();
        item[key] = bad;
        assert!(
            dispatch(&json!({"op":"build","units":[item]})).is_err(),
            "{key}"
        );
    }
    assert!(dispatch(&json!({"op":"build","units":[]})).is_err());
}
