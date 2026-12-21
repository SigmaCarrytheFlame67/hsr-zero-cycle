//! Assemble compact local-search neighborhoods of legal six-piece builds.
//! Build each distinct panel once. The worker schedules combinations by
//! index so no piece reports need to be serialized for each RNG seed.
use serde_json::{json, Value};

const SHIFTS: [f64; 6] = [-0.1, 0.1, -0.3, 0.3, -2.3, 2.3];

fn option(raw: &Value, gear: &Value, shift: f64, eagle: bool) -> Result<Value, String> {
    let mut unit = raw.clone();
    for k in ["initial_substats", "substat_tier", "speed_tier"] {
        if let Some(v) = gear.get(k) {
            unit[k] = v.clone();
        }
    }
    let speed = unit["spd"]
        .as_f64()
        .ok_or("Specify a target panel speed for each character")?;
    unit["spd_target"] = json!(speed + shift);
    if eagle {
        unit["cavern_id"] = json!("110");
    }
    let budget = gear.get("max_subs").cloned().unwrap_or(json!(40));
    let mut report = hsr_relics::dispatch(&json!({
        "op":"build", "max_subs":budget, "units":[unit]
    }))?;
    Ok(json!({
        "unit":report["units"][0].take(),
        "build":report["builds"][0].take(),
        "notes":report["notes"].take()
    }))
}

fn alternate(pool: &mut Vec<Value>, candidate: Value) -> usize {
    if let Some(i) = pool.iter().position(|x| x["unit"] == candidate["unit"]) {
        return i;
    }
    let i = pool.len();
    pool.push(candidate);
    i
}

pub fn variants(req: &Value) -> Result<Value, String> {
    let moc = matches!(
        req["stage"].as_str(),
        Some("hoolay" | "yabuli" | "swarm-nightmare" | "lance-of-fury")
    );
    let can_build = matches!(
        req["team"].as_str(),
        Some("evanescia" | "silver-wolf" | "nova" | "waveflair" | "party")
    );
    if req["stage"] != "pompom" && !(moc && can_build) {
        return Err("This encounter and team do not support relic tuning.".into());
    }
    let units = req["units"]
        .as_array()
        .filter(|xs| xs.len() == 4)
        .ok_or("Expected a party of four")?;
    let gear = &req["gear"];
    let shifts = match gear["mode"].as_str() {
        Some("target") => 0,
        Some("nearby") => 2,
        Some("wide") => SHIFTS.len(),
        _ => return Err("Choose a relic search size.".into()),
    };
    let active: [bool; 4] = if let Some(v) = gear.get("active") {
        serde_json::from_value(v.clone()).map_err(|_| "Choose which slots need relics")?
    } else {
        [true; 4]
    };
    if !active.contains(&true) {
        return Err("Select a character for relic tuning.".into());
    }
    let mut pool = Vec::new();
    for (i, u) in units.iter().enumerate() {
        pool.push(if active[i] {
            option(u, gear, 0., false)?
        } else {
            json!({"unit":u,"notes":[],"build":null})
        });
    }
    let base = [0, 1, 2, 3];
    let mut teams = vec![base];
    let mut neighbors = [[0; 2]; 4];
    for (i, u) in units.iter().enumerate() {
        neighbors[i] = [i, i];
        if !active[i] {
            continue;
        }
        for (j, &shift) in SHIFTS[..shifts].iter().enumerate() {
            let id = alternate(&mut pool, option(u, gear, shift, false)?);
            if j < 2 {
                neighbors[i][j] = id
            }
            let mut team = base;
            team[i] = id;
            if !teams.contains(&team) {
                teams.push(team)
            }
        }
        if gear["compare_eagle"] == true && u["cavern_id"] != "110" {
            let mut team = base;
            team[i] = alternate(&mut pool, option(u, gear, 0., true)?);
            if !teams.contains(&team) {
                teams.push(team)
            }
        }
    }
    if shifts == SHIFTS.len() {
        // Probe pairs of opposite SPD changes. Do not silently manufacture
        // a fractional SPD roll or keep the previous offensive stats.
        for i in 0..4 {
            for j in i + 1..4 {
                for dir in 0..2 {
                    let mut team = base;
                    team[i] = neighbors[i][dir];
                    team[j] = neighbors[j][1 - dir];
                    if !teams.contains(&team) {
                        teams.push(team)
                    }
                }
            }
        }
    }
    Ok(json!({"pool":pool,"teams":teams}))
}
