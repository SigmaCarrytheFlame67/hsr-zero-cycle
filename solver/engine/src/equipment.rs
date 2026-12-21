//! Assemble compact local-search neighborhoods of legal six-piece builds.
//! Build each distinct panel once. The worker schedules combinations by
//! index so no piece reports need to be serialized for each RNG seed.
use serde_json::{json, Value};

const SHIFTS: [f64; 6] = [-0.1, 0.1, -0.3, 0.3, -2.3, 2.3];

fn prepared(raw: &Value, gear: &Value, eagle: bool) -> Value {
    let mut unit = raw.clone();
    for k in ["initial_substats", "substat_tier", "speed_tier"] {
        if let Some(v) = gear.get(k) {
            unit[k] = v.clone();
        }
    }
    if eagle {
        unit["cavern_id"] = json!("110");
    }
    unit
}

fn option(raw: &Value, gear: &Value, shift: f64, eagle: bool) -> Result<Value, String> {
    let mut unit = prepared(raw, gear, eagle);
    let speed = unit["spd"]
        .as_f64()
        .ok_or("Specify a target panel speed for each character")?;
    unit["spd_target"] = json!(speed + shift);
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

/// Probe the first reachable speed and the least expensive SPD threshold.
/// Include all Eagle substitutions for each objective. Tests just below a
/// breakpoint vary one slot at a time to keep interactive search bounded.
fn pace_variants(units: &[Value], gear: &Value, active: [bool; 4]) -> Result<Value, String> {
    let goal = &gear["pace"];
    let slots = goal
        .get("slots")
        .map(|xs| {
            xs.as_array()
                .filter(|a| a.len() == 4)
                .ok_or("Choose four action targets")
        })
        .transpose()?;
    let mut pool = Vec::new();
    let mut main = [[0usize; 2]; 4];
    let mut eagle = main;
    let mut slower = [[None; 2]; 4];
    for (i, u) in units.iter().enumerate() {
        if !active[i] {
            let id = pool.len();
            pool.push(json!({"unit":u,"notes":[],"build":null}));
            main[i] = [id; 2];
            eagle[i] = main[i];
            continue;
        }
        for is_eagle in [false, true] {
            if is_eagle && (gear["compare_eagle"] != true || u["cavern_id"] == "110") {
                eagle[i] = main[i];
                break;
            }
            let unit = prepared(u, gear, is_eagle);
            let mut query = json!({"op":"breakpoints","unit":unit});
            if let Some(budget) = gear.get("max_subs") {
                query["max_subs"] = budget.clone()
            }
            for key in ["deadline", "entry"] {
                if let Some(value) = goal.get(key) {
                    query[key] = value.clone()
                }
            }
            if let Some(v) = slots {
                for key in ["turns", "eagle", "bonus"] {
                    if let Some(value) = v[i].get(key) {
                        query[key] = value.clone()
                    }
                }
            }
            let mut report =
                hsr_relics::dispatch(&query).map_err(|err| format!("Slot {}. {err}", i + 1))?;
            let options = report["options"]
                .as_array_mut()
                .filter(|x| !x.is_empty())
                .ok_or("No attainable SPD options")?;
            let mut selected = [0usize; 2];
            for v in options {
                let kind = &v["build"]["pace"]["kind"];
                if kind == "below" {
                    if goal["slower"] == true {
                        slower[i][usize::from(is_eagle)] = Some(alternate(&mut pool, v.take()))
                    }
                } else if kind == "economy" {
                    selected[1] = alternate(&mut pool, v.take());
                } else {
                    selected = [alternate(&mut pool, v.take()); 2];
                }
            }
            if is_eagle {
                eagle[i] = selected
            } else {
                main[i] = selected
            }
        }
    }
    let mut teams = Vec::new();
    let mut keep = |ids: [usize; 4]| {
        if !teams.contains(&ids) {
            teams.push(ids)
        }
    };
    let base = main.map(|s| s[0]);
    keep(base);
    keep(main.map(|s| s[1]));
    for i in 0..4 {
        let mut team = base;
        team[i] = main[i][1];
        keep(team);
    }
    // Four slots allow at most sixteen ways to replace sets. Each mixed
    // lineup is independently re-built for its changed base speed.
    for mask in 1..16 {
        for axis in 0..2 {
            keep(std::array::from_fn(|i| {
                if mask & (1 << i) == 0 {
                    main[i][axis]
                } else {
                    eagle[i][axis]
                }
            }));
        }
    }
    for (i, pair) in slower.iter().enumerate() {
        for &id in pair.iter().flatten() {
            let mut team = base;
            team[i] = id;
            keep(team);
        }
    }
    Ok(json!({"pool":pool,"teams":teams}))
}

/// Build the current panel plus all single-character set changes. Sample
/// eight joint changes to catch interactions without taking the product
/// of all four lists. Each slot keeps its own target and locked mains.
fn set_variants(
    team: &Value,
    units: &[Value],
    gear: &Value,
    active: [bool; 4],
) -> Result<Value, String> {
    let mut pool = Vec::new();
    let mut choices: [Vec<usize>; 4] = Default::default();
    for (i, u) in units.iter().enumerate() {
        if !active[i] {
            choices[i].push(pool.len());
            pool.push(json!({"unit":u,"notes":[],"build":null}));
            continue;
        }
        for pair in crate::investments::set_pairs(team, u, i)? {
            let mut candidate = u.clone();
            for key in ["cavern_id", "planar_id"] {
                candidate[key] = pair[key].clone();
            }
            let panel =
                option(&candidate, gear, 0., false).map_err(|e| format!("Slot {}. {e}", i + 1))?;
            let id = alternate(&mut pool, panel);
            if !choices[i].contains(&id) {
                choices[i].push(id);
            }
        }
        if choices[i].is_empty() {
            return Err(format!("No set options for slot {}", i + 1));
        }
    }
    let base: [usize; 4] = std::array::from_fn(|i| choices[i][0]);
    let mut teams = vec![base];
    // Interleave characters so early exits don't always favor the first slot.
    let depth = choices.iter().map(Vec::len).max().unwrap_or(0);
    for j in 1..depth {
        for (i, ids) in choices.iter().enumerate() {
            if let Some(&id) = ids.get(j) {
                let mut candidate = base;
                candidate[i] = id;
                teams.push(candidate);
            }
        }
    }
    if choices.iter().filter(|v| v.len() > 1).count() > 1 {
        for k in 0..8 {
            let row = std::array::from_fn(|i| {
                let n = choices[i].len() - 1;
                if n == 0 {
                    return base[i];
                }
                // Alternate between halves of each list, staggering the
                // support planars instead of always repeating one party buff.
                let offset = k / 2 + (k % 2) * n.div_ceil(2) + 2 * i;
                choices[i][1 + offset % n]
            });
            if !teams.contains(&row) {
                teams.push(row)
            }
        }
    }
    Ok(json!({"pool":pool,"teams":teams}))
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
        Some("target" | "pace" | "sets") => 0,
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
    if gear["mode"] == "sets" {
        return set_variants(&req["team"], units, gear, active);
    }
    if gear["mode"] == "pace" {
        return pace_variants(units, gear, active);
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
