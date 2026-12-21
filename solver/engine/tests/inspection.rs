//! A trace must explain the exact route without consuming any additional RNG.
use hsr_engine::dispatch;
use serde_json::{json, Value};

fn n(v: &Value) -> f64 {
    v.as_f64().unwrap_or_default()
}

#[test]
fn all_five_encounters_reconcile_to_event_damage() {
    for stage in [
        "pompom",
        "hoolay",
        "yabuli",
        "swarm-nightmare",
        "lance-of-fury",
    ] {
        let as_mode = stage == "pompom";
        let mut job = json!({"stage":stage,"team":"evanescia","op":"search","trace":true,
            "seed":if as_mode {21} else {1}, "width":if as_mode {48} else {10},"max_av":0});
        let r = dispatch(&job).unwrap();
        assert_eq!(r["status"], "clear");
        job["op"] = json!("replay");
        job["trace"] = json!(false);
        job["path"] = r["path"].clone();
        let replay = dispatch(&job).unwrap();
        let events = r["events"].as_array().unwrap();
        let details = r["details"].as_array().unwrap();
        assert_eq!(replay["events"].as_array().unwrap().len(), events.len());
        assert_eq!(details.len(), events.len());
        let mut packets = 0;
        for (i, (e, d)) in events.iter().zip(details).enumerate() {
            for k in [
                "actor", "action", "target", "av", "energy", "hp", "damage", "fox", "party", "sp",
                "cb", "pl", "overflow", "wish",
            ] {
                assert_eq!(e[k], replay["events"][i][k], "{stage} {i} {k}");
            }
            let mut total = 0.;
            for h in d["hits"].as_array().into_iter().flatten() {
                let raw = n(&h["damage"]);
                let b = n(&h["barrier_loss"]);
                total += if as_mode {
                    raw
                } else if b > 0. {
                    b
                } else {
                    raw + n(&h["break_damage"])
                };
                if h["actor"] != 4 {
                    packets += 1;
                }
                if let Some(f) = h["factors"].as_object() {
                    let factor = if let Some(p) = f.get("points") {
                        (1. + n(&f["elation"]))
                            * (1. + 5. * n(p) / (n(p) + 240.))
                            * (1. + n(&f["merry"]))
                    } else {
                        1. + n(&f["boost"])
                    };
                    let calc = n(&f["base"])
                        * n(&h["coef"])
                        * n(&f["mult"])
                        * n(&h["crit_mult"])
                        * factor
                        * n(&h["def_mult"])
                        * (1. - (n(&h["res"]) - n(&h["pen"])))
                        * (1. + n(&h["vuln"]))
                        * (1. - n(&h["reduction"]))
                        * n(&h["stance"]);
                    assert!((calc - raw).abs() < 1e-6, "{stage} hit {i}");
                }
            }
            for tick in e["ticks"].as_array().into_iter().flatten() {
                total += n(&tick[2]);
            }
            assert!((n(&e["damage"]) - total).abs() < 1e-5, "{stage} event {i}");
            for g in d["energy"].as_array().into_iter().flatten() {
                let gain = n(&g["gained"]);
                let attempted = n(&g["base"]) * n(&g["err"]) + n(&g["fixed"]);
                assert!((n(&g["before"]) + gain - n(&g["after"])).abs() < 1e-6);
                assert!(gain + n(&g["stored"]) <= attempted + 1e-6);
            }
        }
        assert_eq!(packets, r["packets"].as_array().unwrap().len());
        if as_mode {
            assert_eq!(packets, 315);
            assert_eq!(details[14]["bounces"].as_array().unwrap().len(), 6);
            assert_eq!(details[14]["bounces"][0]["name"], "King Pom-Pom");
            assert!(details.iter().any(|d| d["enhancements"].is_array()));
            assert!(details.iter().any(|d| d["transfers"].is_array()));
        }
    }
}
