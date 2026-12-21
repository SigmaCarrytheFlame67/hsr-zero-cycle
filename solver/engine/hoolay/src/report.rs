//! Compact instructions derive their timing from the actual preceding event.
use super::*;
fn automatic(label: &str) -> (&str, String) {
    match label {
        "nova_entry" => (name(H), "Free Skill".into()),
        "nova_decimation" => (name(H), "Auto Decimation".into()),
        "nova_verdict" => (name(H), "Auto Verdict".into()),
        "nova_restart" => (name(H), "Resume Starblazer".into()),
        "Mem attack" => ("Mem", "Attack".into()),
        "Mem ready" => ("Mem", "Support ready".into()),
        _ if label.starts_with("nova_manual via ") => {
            let who = "HWRT".find(&label[16..]).unwrap_or(H);
            (
                name(H),
                if who == H {
                    "Assist".into()
                } else {
                    format!("Assist via {}", name(who))
                },
            )
        }
        _ => {
            for a in ALL {
                if let Some(rest) = label
                    .strip_prefix(short(a))
                    .and_then(|s| s.strip_prefix(' '))
                {
                    return (
                        name(a),
                        match rest {
                            "turn" => "Turn".into(),
                            "extra" => "Extra turn".into(),
                            _ => rest.into(),
                        },
                    );
                }
            }
            let (who, what) = label.split_once(' ').unwrap_or(("Stage", label));
            if matches!(
                who,
                "Rebel" | "Shadow" | "Hoolay" | "Sableclaw" | "Eclipse" | "Aha"
            ) {
                (who, what.replace(" -> ", " → "))
            } else {
                ("Stage", label.replace(" -> ", " → "))
            }
        }
    }
}
fn timing(row: &Value) -> String {
    if row["command"][0] != "ult" {
        return String::new();
    }
    match row["pending"].as_str().unwrap_or("") {
        "kit_auto:nova_manual" => return "before Assist damage".into(),
        "kit_auto:nova_entry" => return "before Nova’s free Skill".into(),
        "kit_auto:nova_decimation" => return "before auto Decimation".into(),
        "kit_auto:nova_verdict" => return "before auto Verdict".into(),
        "kit_auto:nova_restart" => return "before Starblazer resumes".into(),
        _ => {}
    }
    if let Some(i) = row["reserved"].as_u64() {
        let turn = if row["extra"] == "" {
            "turn"
        } else {
            "extra turn"
        };
        return format!("on {}’s {turn}", name(i as usize));
    }
    let prev = row["prior"].as_str().unwrap_or("");
    if prev.starts_with("Aha ") {
        return "after Aha".into();
    }
    if prev.starts_with("Sableclaw Skill01") || prev.starts_with("Eclipse Skill01") {
        return "after the wolf attacks".into();
    }
    if prev.starts_with("Summon ") {
        return "after the summons arrive".into();
    }
    if prev.starts_with("Mem support") {
        return "after Mem Support".into();
    }
    if prev.starts_with("nova_manual") {
        return "after Assist damage".into();
    }
    if prev.starts_with("Enter wave") {
        return "on wave entry".into();
    }
    let (actor, action) = automatic(prev);
    let action = action.split(" → ").next().unwrap_or(&action);
    format!("after {actor} {action}")
}

pub(super) fn events(b: &Battle) -> Vec<Value> {
    b.log.trace.iter().map(|row|{
        let label=row["label"].as_str().unwrap_or("");
        let mut target=String::new();
        let input=row.get("command").is_some();
        let (actor,action)=if input {
            let Action(kind,a,arg)=Action::parse(&row["command"]).unwrap();
            let a=a as usize;
            if arg<=-10 {
                let idx=index(arg);
                target=row["enemies"][idx][0].as_str().unwrap_or("?").to_owned();
                if idx>0 && row["wave"]==2 {target.push_str(&format!(" #{idx}"));}
            } else if kind==Support || (a==T && matches!(kind,Skill|Ult)){
                target=name(arg as usize).into();
            }
            let title=match kind {
                Ult=>"Ultimate",
                Skill=>"Skill",
                Basic if a==R && arg==-1=>"Joint Basic with Mem",
                Basic=>"Basic",
                Assist if a==H=>"Self Assist",
                Assist=>"Call Nova",
                Support=>"Support",
                Wait=>unreachable!()
            };
            let cue=timing(row);
            let action=if cue.is_empty(){title.into()}else{format!("{title} ({cue})")};
            (if kind==Support {name(MEM)}else{name(a)},action)
        } else {automatic(label)};
        let hp=row["enemies"].as_array().unwrap().iter().map(|t|t[1].as_f64().unwrap()).sum::<f64>();
        let mut out=json!({"wave":row["wave"],"phase":row["phase"],"av":row["av"],"actor":actor,
            "action":action,"input":input,"energy":row["energy"],"sp":row["sp"],"damage":row["dmg"],
            "hp":hp,"mem":row["mem"],"points":row["points"],"uses":row["uses"],
            "barrier":row["barrier"],"remaining":row["remaining"],"enemy_hp":row["enemy_hp"],
            "protocol":row["protocol"],"dec":row["dec"],"verdict":row["verdict"]});
        if !target.is_empty(){out["target"]=json!(target);}
        if let Some(instant)=row.get("instant") {
            out["instant"]=instant.clone();
            out["party_hp"]=row["hp"].clone();
            out["moon_cocoon"]=row["moon_cocoon"].clone();
            out["firewall"]=row["firewall"].clone();
        }
        out
    }).collect()
}
