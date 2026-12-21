//! Auto SPD planner for legal six-piece builds. Input preferences never
//! enter the returned panel unless the chosen pieces actually grant them.
mod data;
mod gear;
mod pace;
mod plan;

use data::integer;
use gear::Gear;
use plan::Plan;
use serde_json::{json, Value};

fn boolean(req: &Value, k: &str) -> Result<bool, String> {
    match req.get(k) {
        None => Ok(false),
        Some(v) => v.as_bool().ok_or_else(|| format!("{k} must be a boolean")),
    }
}

/// Construct one to four legal panels for the requested party. Enable
/// `grid` to enumerate distinct speeds or `compact` to omit piece reports
/// during repeated simulations. Compact mode applies all validation.
pub fn dispatch(req: &Value) -> Result<Value, String> {
    if req["op"] == "breakpoints" {
        return pace::candidates(req);
    }
    if !matches!(req["op"].as_str(), Some("build" | "tune")) {
        return Err("Expected a build or tune request".into());
    }
    let raw = req["units"]
        .as_array()
        .filter(|x| (1..=4).contains(&x.len()))
        .ok_or("Provide one to four units for Auto SPD")?;
    let budget = integer(req, "max_subs", 40, 0, 54)? as usize;
    let grid = boolean(req, "grid")?;
    let compact = boolean(req, "compact")?;
    let mut units = vec![];
    let mut builds = vec![];
    let mut notes = vec![];
    for (i, r) in raw.iter().enumerate() {
        let slot_error = |e: String| format!("Slot {}. {e}", i + 1);
        let plan = Plan::new(r, budget).map_err(slot_error)?;
        let options = plan.options(grid);
        let gear = Gear::build(&plan, options.best).map_err(slot_error)?;
        let (unit, build) = gear.report(&plan, options, compact);
        let name = plan.unit.name;
        if !plan.unit.path_match {
            notes.push(format!(
                "{name} keeps Light Cone base stats. Its passive is inactive on this Path."
            ));
        }
        if plan.unit.planar_id == "310" && unit["res"].as_f64().unwrap() < 30. - 1e-6 {
            notes.push(format!("{name} has less than 30% Effect RES before combat. Broken Keel needs an additional buff."));
        }
        if plan.unit.planar_id == "308" && unit["spd"].as_f64().unwrap() < 120. {
            notes.push(format!(
                "{name} has less than 120 SPD before combat. Check Vonwacq eligibility at entry."
            ));
        }
        units.push(unit);
        builds.push(build);
    }
    Ok(json!({"units":units,"builds":builds,"notes":notes}))
}
