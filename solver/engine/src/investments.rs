//! Small deterministic lists of investment changes. No hero power curve,
//! combat outcomes or winning paths enter this enumeration. A lower budget
//! can produce a better turn order, so no candidate prunes a later one.
use serde_json::{json, Value};

pub fn alternatives(req: &Value) -> Result<Value, String> {
    let units = req["units"]
        .as_array()
        .filter(|x| x.len() == 4)
        .ok_or("Choose four characters")?;
    let mut current = [0u8; 4];
    for (i, u) in units.iter().enumerate() {
        current[i] = u["eidolon"]
            .as_u64()
            .filter(|&v| v <= 6)
            .ok_or("Eidolon must be 0 through 6")? as u8;
    }
    let page = |key: &str, default: usize, lo: usize, hi: usize| {
        req.get(key).map_or(Ok(default), |v| {
            v.as_u64()
                .filter(|&n| (lo as u64..=hi as u64).contains(&n))
                .map(|n| n as usize)
                .ok_or_else(|| format!("Invalid {key}"))
        })
    };
    let start = page("start", 0, 0, 2400)?;
    let limit = page("limit", 12, 1, 64)?;
    let mut changes = Vec::new();
    match req["axis"].as_str() {
        Some("eidolons") => {
            let mut ranks = vec![current];
            for (i, &ceiling) in current.iter().enumerate() {
                let size = ranks.len();
                for v in 0..ceiling {
                    for k in 0..size {
                        let mut entry = ranks[k];
                        entry[i] = v;
                        ranks.push(entry);
                    }
                }
            }
            // Probe one-rank reductions first on large grids. Then visit the
            // lowest totals in a stable order. A page is only a sample.
            ranks.remove(0);
            let total = |row: &[u8; 4]| row.iter().sum::<u8>();
            let large = ranks.len() > 12;
            ranks
                .sort_unstable_by_key(|r| (large && total(r) + 1 != total(&current), total(r), *r));
            for r in ranks {
                changes.push(json!({"eidolons":r,"total":total(&r)}));
            }
        }
        Some("rolls") => {
            let gear = &req["gear"];
            let cap = gear["max_subs"]
                .as_u64()
                .filter(|&v| v <= 54)
                .ok_or("Roll budget must be 0 through 54")?;
            let rebuild = match gear["mode"].as_str() {
                Some("fixed") => true,
                Some("target" | "nearby" | "wide" | "pace") => false,
                _ => return Err("Unknown build mode".into()),
            };
            if !gear["active"].as_array().is_some_and(|a| {
                a.len() == 4 && a.iter().all(Value::is_boolean) && a.iter().any(|x| x == true)
            }) {
                return Err("Select at least one build to generate".into());
            }
            // Include the cap when converting a manual panel to legal pieces.
            // First cover five-roll intervals and zero. Then fill in gaps.
            let mut budgets: Vec<_> = (0..=cap).rev().filter(|&n| n < cap || rebuild).collect();
            budgets.sort_by_key(|&n| n != 0 && (cap - n) % 5 != 0);
            for n in budgets {
                changes.push(json!({"max_subs":n,"mode":if rebuild { "nearby" }else { gear["mode"].as_str().unwrap() }}));
            }
        }
        Some("sets") => {
            let slot = req["slot"]
                .as_u64()
                .filter(|&i| i < 4)
                .ok_or("Choose a relic slot from 0 to 3")? as usize;
            let group = match req["team"].as_str() {
                Some("party") => "party",
                Some("evanescia" | "nova" | "silver-wolf" | "waveflair") => "featured",
                _ => return Err("This team has no set comparison".into()),
            };
            let u = &units[slot];
            let id = u["char_id"].as_str().ok_or("Missing character ID")?;
            let db: Value = serde_json::from_str(include_str!("../preferred_sets.json"))
                .map_err(|e| e.to_string())?;
            let row = &db[group][id];
            let caverns = row[0]
                .as_array()
                .ok_or("No set shortlist for this character")?;
            let planars = if row[1] == "support" {
                &db["support"]
            } else {
                &row[1]
            };
            let planars = planars.as_array().ok_or("Missing planar shortlist")?;
            let mut push = |c: &Value, p: &Value| {
                let pair = json!({"slot":slot,"cavern_id":c,"planar_id":p,
                    "current":*c==u["cavern_id"]&&*p==u["planar_id"]});
                if !changes.contains(&pair) {
                    changes.push(pair)
                }
            };
            // Always include the player's current pair, including an explicitly
            // selected off-list option. The comparison rebuilds that panel too.
            if u["cavern_id"].is_string() && u["planar_id"].is_string() {
                push(&u["cavern_id"], &u["planar_id"]);
            }
            for c in caverns {
                for p in planars {
                    push(c, p)
                }
            }
        }
        _ => return Err("Choose eidolons, rolls or sets".into()),
    }
    let count = changes.len();
    if start > count {
        return Err("Page exceeds the available alternatives".into());
    }
    let end = (start + limit).min(count);
    Ok(json!({"start":start,"end":end,"count":count,"options":&changes[start..end]}))
}
