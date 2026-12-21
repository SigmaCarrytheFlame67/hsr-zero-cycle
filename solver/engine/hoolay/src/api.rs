//! Request validation and engine protocol. Saved routes are loaded only when
//! the caller explicitly selects playback. Search never opens a saved path.
use super::*;
use playback::*;
use search::{search, Limits};

const MAX_SEED: u64 = 2_147_483_647;

/// The site can use the same metadata as request validation. Panel SPD
/// ranges keep the preset boots and allow at most six SPD rolls per piece.
pub fn defaults() -> Value {
    serde_json::from_str(include_str!("../defaults.json")).expect("valid embedded MoC metadata")
}

fn loadout(req: &Value, gear: &str, config: &mut Config) -> Result<bool, String> {
    if req["units"].is_null() {
        return Ok(false);
    }
    let items = req["units"]
        .as_array()
        .filter(|a| a.len() == 4)
        .ok_or("MoC needs four unit records")?;
    let meta = defaults();
    let mut tuned = false;
    for i in ALL {
        let item = &items[i];
        let base = &meta[gear][i];
        let who = name(i);
        let fields = item
            .as_object()
            .ok_or_else(|| format!("Expected a unit record for {who}"))?;
        for key in fields.keys() {
            if base.get(key).is_none() && !(i == 0 && globals::Options::field(key)) {
                return Err(format!("Unsupported {who} setting {key}"));
            }
        }
        for key in ["char_id", "cone_id"] {
            if let Some(value) = item.get(key) {
                let id = value
                    .as_str()
                    .map(str::to_owned)
                    .unwrap_or_else(|| value.to_string());
                if id != base[key].as_str().unwrap() {
                    return Err(format!(
                        "Keep {who} and their preset Light Cone in slot {}",
                        i + 1
                    ));
                }
            }
        }
        config.e[i] = number(item, "eidolon", config.e[i] as u64, 0, 6)? as u8;
        config.s[i] = number(item, "superimposition", 5, 1, 5)? as usize;
        let u = &mut config.units[i];
        if let Some(value) = item.get("spd") {
            let min = base["min_spd"].as_f64().unwrap();
            let max = base["max_spd"].as_f64().unwrap();
            let speed = value
                .as_f64()
                .filter(|s| (min..=max).contains(s))
                .ok_or_else(|| {
                    format!("{who} panel SPD must be between {min} and {max} with these boots")
                })?;
            tuned |= u.spd != speed;
            u.spd = speed;
        }
        // Holiday Thermae and Fly Into a Pink Tomorrow supply static panel
        // stats in addition to their combat effects. Use reconstructed values.
        match i {
            W => {
                u.dmg = [
                    0.304,
                    0.344,
                    0.384,
                    0.42400000000000004,
                    0.46399999999999997,
                ][config.s[W] - 1]
            }
            R => {
                u.cd = [
                    2.224200004,
                    2.254200004,
                    2.2842000039999997,
                    2.314200004,
                    2.344200004,
                ][config.s[R] - 1]
            }
            _ => {}
        }
    }
    Ok(tuned)
}

fn number(req: &Value, key: &str, default: u64, min: u64, max: u64) -> Result<u64, String> {
    if let Some(value) = req.get(key) {
        value
            .as_u64()
            .filter(|n| (min..=max).contains(n))
            .ok_or_else(|| format!("{key} must be an integer between {min} and {max}"))
    } else {
        Ok(default)
    }
}
fn toggle(req: &Value, key: &str, default: bool) -> Result<bool, String> {
    if let Some(value) = req.get(key) {
        value
            .as_bool()
            .ok_or_else(|| format!("{key} must be true or false"))
    } else {
        Ok(default)
    }
}
fn field<'a>(req: &'a Value, key: &str, default: &'a str) -> Result<&'a str, String> {
    if let Some(value) = req.get(key) {
        value
            .as_str()
            .ok_or_else(|| format!("{key} must be a string"))
    } else {
        Ok(default)
    }
}

pub fn dispatch(req: &Value) -> Result<Value, String> {
    if field(req, "stage", "hoolay")? != "hoolay" {
        return Err("Unknown Hoolay stage".into());
    }
    if req["shared_shadow"] == true {
        return Err("The shared Shadow model needs the complete floor 12 engine".into());
    }
    run_stage(req, &Hoolay)
}

pub fn run_stage(req: &Value, stage: &'static dyn Stage) -> Result<Value, String> {
    if !req.is_object() {
        return Err("Expected a MoC request".into());
    }
    let hoolay = stage.id() == Hoolay.id();
    let op = field(req, "op", "search")?;
    if !matches!(op, "search" | "resume" | "verify" | "replay" | "diagnose")
        && !(hoolay && matches!(op, "saved" | "showcase"))
    {
        return Err(format!(
            "Unsupported operation {op} on MoC stage {}",
            stage.id()
        ));
    }
    if field(req, "team", "nova-moc")? != "nova-moc" {
        return Err(
            "This encounter requires the Himeko Nova, Welt, Trailblazer and Tingyun preset".into(),
        );
    }
    if !req["forced"].is_null() && !req["forced"].as_array().is_some_and(Vec::is_empty) {
        return Err("Use natural targets in MoC search. Target assumptions are available in Hoolay showcase playback".into());
    }
    let route = if op == "saved" {
        number(req, "route", 186, 1, MAX_SEED)?
    } else {
        1
    };
    let initial = match op {
        "showcase" => 52,
        "search" if hoolay => 186,
        _ => route,
    };
    let seed = number(req, "seed", initial, 0, MAX_SEED)?;
    let first = number(req, "first", 1001, 0, MAX_SEED)?;
    let count = number(req, "verify", 0, 0, 10000)?;
    if matches!(op, "verify" | "diagnose") && count == 0 {
        return Err("Choose 1–10000 verification trials".into());
    }
    if first + count > MAX_SEED + 1 {
        return Err("Verification range exceeds the seed limit".into());
    }
    let gear = field(req, "gear", if op == "showcase" { "hands" } else { "card" })?;
    let units = match gear {
        "card" => CARD,
        "hands" => HANDS,
        _ => return Err("Use gear card or hands".into()),
    };
    let elite = number(req, "elite_energy", 15, 10, 15)?;
    if !matches!(elite, 10 | 15) {
        return Err("Use 10 or 15 base Energy per elite kill".into());
    }
    let carry = toggle(req, "carry", false)?;
    let condition = field(req, "condition", "none")?;
    if op != "showcase" && (carry || condition != "none") {
        return Err("Target conditioning and phase carry apply only to showcase playback".into());
    }
    if op == "showcase" && count > 0 {
        return Err("Verify a fixed path with natural rolls, outside showcase mode".into());
    }
    let max_traces = toggle(req, "max_traces", false)?;
    let mut config = Config {
        globals: globals::Options::read(req, hoolay, op)?,
        units,
        max_traces,
        elite_energy: elite as f64,
        carry_break: carry,
        limbo_stance: carry,
        pins: pins(condition)?,
        ..Config::default()
    };
    let tuned = loadout(req, gear, &mut config)?;
    let limits = Limits {
        width: number(req, "width", 10, 1, 256)? as usize,
        depth: number(req, "depth", 75, 1, 150)? as usize,
        wide: toggle(req, "wide", false)?,
        refine: toggle(req, "refine", true)?,
        finish_assists: toggle(req, "finish_assists", true)?,
        avoid_rage: toggle(req, "avoid_rage", true)?,
    };
    let debug = toggle(req, "trace", false)?;
    let mut notes = vec![];
    config.globals.notes(&mut notes, hoolay);
    if tuned {
        notes.push(
            "Fixed panel SPD is a timing experiment. Other relic stats stay unchanged.".into(),
        );
    }
    let mut path = match op {
        "saved" => saved(route)?,
        "resume" | "replay" | "verify" | "diagnose" => parse_path(&req["path"])?,
        _ => vec![],
    };
    if op == "diagnose" {
        return Ok(diagnose(stage, config, &path, first, count));
    }
    if op == "verify" {
        return Ok(json!({"verification":verify(stage,config,&path,first,count)}));
    }
    let mut expanded = 0;
    let mut starts = 0;
    let mut exits = std::collections::BTreeMap::new();
    let mut reason = String::new();
    let mut b = match op {
        "search" | "resume" => {
            let result = search(stage, config, seed, limits, path)?;
            expanded = result.expanded;
            starts = result.starts;
            exits = result.exits;
            path = result.node.path;
            if path.len() > 1024 {
                return Err("The resulting plan exceeds 1024 actions".into());
            }
            checked_replay(&result.node.b, &path, limits)?
        }
        "showcase" => {
            let mut b = Battle::new(stage, config, seed, true);
            reason = showcase(&mut b, &mut path);
            notes.push("Showcase playback follows the recorded player's inputs.".to_string());
            if condition != "none" {
                notes.push(
                    "Incoming targets and wolf types are conditioned for this playback.".into(),
                );
            }
            if condition == "example" {
                notes.push("Aha bounces follow one hypothetical split.".into());
            }
            if carry {
                notes.push("Late Toughness damage and inherited Break are experimental.".into());
            }
            b
        }
        _ => {
            let (b, rejected) = follow(Battle::new(stage, config, seed, true), &path);
            if let Some(action) = rejected {
                let n = b
                    .log
                    .trace
                    .iter()
                    .filter(|r| r.get("command").is_some())
                    .count();
                reason = format!(
                    "After {n} inputs, {} is unavailable on wave {} at {:.3} AV",
                    json!(action),
                    b.wave,
                    b.av
                );
            }
            b
        }
    };
    let status = if b.victory {
        reason = "Both waves cleared".into();
        "clear"
    } else if matches!(op, "search" | "resume") {
        reason = "No clear found within the search limits".into();
        if !b.stop.is_empty() {
            reason.push_str(&format!(". Best attempt ended with {}", b.stop));
        }
        "incomplete"
    } else {
        if reason.is_empty() {
            reason = if b.stop.is_empty() {
                "Inputs exhausted".into()
            } else {
                b.stop.clone()
            };
        }
        "stopped"
    };
    if hoolay {
        notes.push(format!(
            "Experimental Hoolay model with {elite} base Energy per elite kill."
        ));
        if b.moon_entries > 0 {
            notes.push("This replay enters Moon Rage.".into());
        }
    }
    let waves = if let Some(w1) = b.first_av {
        vec![w1, b.av]
    } else {
        vec![b.av]
    };
    let commands = b
        .log
        .trace
        .iter()
        .filter(|r| r.get("command").is_some())
        .count();
    let mut output = json!({
        "status":status,"reason":reason,"seed":seed,"av":b.av,"waves":waves,
        "path":path,"expanded":expanded,"starts":starts,"commands":commands,"exits":exits,
        "events":report::events(&b),"verification":verify(stage,config,&path,first,count),"notes":notes,
        "hits":b.hit_seq,"wolves":b.wolves,"instants":b.instants,"moon_entries":b.moon_entries,
        "damage":b.dealt,"remaining":stage.remaining(&b),"stage_id":stage.id(),"gear":gear,"elite_energy":elite,
        "barrier":stage.barrier(&b),"enemy_hp":stage.enemy_hp(&b),
        "spd":config.units.map(|u|u.spd),"eidolons":config.e,"superimpositions":config.s,"max_traces":max_traces
    });
    if hoolay {
        output["encounter"] = json!({
            "group":1036,"stage_id":stage.id(),"floor":12,"side":1,
            "title":"Borisin Warhead: Hoolay","level":stage.level(),"experimental":true,
            "turbulence":"+5 Punchline per Ultimate"
        });
    }
    if config.globals.active() {
        output["globals"] = json!({
            "global_aha":config.globals.aha.is_some(),
            "instant_spd":config.globals.instant_speed(),
            "global_sw":config.globals.sw,
            "global_castorice":config.globals.castorice,
            "shared_shadow":config.globals.shared_shadow
        });
    }
    if debug {
        output["trace"] = Value::Array(std::mem::take(&mut b.log.trace));
    }
    Ok(output)
}
