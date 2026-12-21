//! Derive build candidates from a simple turn deadline, then construct them
//! with the same six-piece allocator used by the ordinary speed planner.
//! These assumptions select panels only. They never enter the combat state.
use super::data::{integer, num};
use super::plan::{Plan, Speed};
use serde_json::{json, Value};

#[derive(Clone, Copy)]
struct Window {
    deadline: f64,
    turns: i32,
    bonus: f64,
    eagle: i32,
    entry: bool,
}

impl Window {
    fn new(req: &Value, plan: &Plan) -> Result<Self, String> {
        let deadline = req
            .get("deadline")
            .map_or(Ok(150.), |v| num(v, "deadline"))?;
        if !(0.01..=2000.).contains(&deadline) {
            return Err("Choose a positive AV cutoff from 0.01 to 2000".into());
        }
        let turns = integer(req, "turns", 2, 1, 12)?;
        let bonus = req.get("bonus").map_or(Ok(0.), |v| num(v, "bonus"))?;
        if !(-50.0..=300.).contains(&bonus) {
            return Err("Static SPD adjustment must be from -50 through 300".into());
        }
        let triggers = integer(req, "eagle", 0, 0, 12)?;
        let entry = req.get("entry").map_or(Ok(true), |v| {
            v.as_bool()
                .ok_or("Choose whether to include opening advances")
        })?;
        Ok(Self {
            deadline,
            turns,
            bonus,
            eagle: if plan.unit.cavern_id == "110" {
                triggers
            } else {
                0
            },
            entry: entry && plan.unit.planar_id == "308",
        })
    }

    fn entry_advance(self, spd: f64) -> bool {
        self.entry && spd + self.bonus >= 120. - 1e-9
    }

    fn time(self, spd: f64) -> f64 {
        let entry = if self.entry_advance(spd) { 4000. } else { 0. };
        let gauge = 10000. * f64::from(self.turns) - entry - 2500. * f64::from(self.eagle);
        gauge.max(0.) / (spd + self.bonus)
    }

    fn early(self, spd: f64) -> bool {
        self.time(spd) < self.deadline - 1e-8
    }
}

fn prefer(v: &mut Option<Speed>, x: Speed, rank: impl Fn(Speed) -> (f64, f64, usize)) {
    if v.is_none_or(|old| rank(x) < rank(old)) {
        *v = Some(x);
    }
}

/// One unit per request. Return at most three distinct, fully built panels.
/// If all panels miss the cutoff, retain the fastest one as a diagnostic.
pub fn candidates(req: &Value) -> Result<Value, String> {
    let budget = integer(req, "max_subs", 40, 0, 54)? as usize;
    let raw = &req["unit"];
    if !raw.is_object() {
        return Err("Select a character for breakpoint tuning".into());
    }
    let plan = Plan::new(raw, budget)?;
    let w = Window::new(req, &plan)?;
    let mut first = None;
    let mut cheap = None;
    let mut slower = None;
    plan.each_speed(|x| {
        if w.early(x.value) {
            prefer(&mut first, x, |s| {
                (s.value, s.count as f64, s.steps.abs_diff(s.count))
            });
            prefer(&mut cheap, x, |s| {
                (s.count as f64, s.value, s.steps.abs_diff(s.count))
            });
        } else {
            prefer(&mut slower, x, |s| {
                (-s.value, s.count as f64, s.steps.abs_diff(s.count))
            });
        }
    });
    let mut choices = Vec::new();
    let mut seen = Vec::new();
    for (kind, choice) in [("minimum", first), ("economy", cheap), ("below", slower)] {
        let Some(v) = choice else { continue };
        if seen.contains(&v.value) {
            continue;
        }
        seen.push(v.value);
        let mut one = raw.clone();
        one["spd_target"] = json!(v.value);
        let mut built = super::dispatch(&json!({"op":"build","max_subs":budget,"units":[one]}))?;
        let actual = built["units"][0]["spd"]
            .as_f64()
            .ok_or("Missing generated speed")?;
        if (actual - v.value).abs() > 1e-8 || built["builds"][0]["speed_rolls"] != v.count {
            return Err("Breakpoint and generated panel disagreed".into());
        }
        let mut build = built["builds"][0].take();
        build["pace"] = json!({
            "kind": if first.is_none() { "fastest" } else { kind },
            "turns":w.turns,"deadline":w.deadline,"bonus":w.bonus,
            "time":w.time(actual),"meets":w.early(actual),
            "entry":w.entry_advance(actual),"eagle":w.eagle,
            "minimum":first.map(|s|s.value),"economy":cheap.map(|s|s.value),
            "rolls":cheap.map(|s|s.count),"below":slower.map(|s|s.value)
        });
        choices.push(
            json!({"unit":built["units"][0].take(),"build":build,"notes":built["notes"].take()}),
        );
    }
    Ok(json!({"options":choices}))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn strict_cutoff_and_conditional_advances() {
        let base = Window {
            turns: 2,
            deadline: 150.,
            entry: false,
            eagle: 0,
            bonus: 0.,
        };
        assert!(!base.early(20000. / 150.));
        assert!(base.early(133.334));
        let opening = Window {
            entry: true,
            ..base
        };
        assert!(!opening.early(119.999));
        assert!(opening.early(120.));
        assert!((opening.time(120.) - 16000. / 120.).abs() < 1e-8);
        let eagle = Window { eagle: 1, ..base };
        assert!(!eagle.early(116.66));
        assert!(eagle.early(116.67));
        let buff = Window {
            bonus: 5.,
            ..opening
        };
        assert_eq!(buff.time(115.), opening.time(120.));
    }
}
