//! A second, deliberately limited replay policy for prompts that change with RNG.
//! It only sees the next written command and the legal actions in the current
//! state. It never tries alternative buttons, targets, seeds or future states.
use serde_json::{json, Value};
use std::collections::BTreeMap;

/// Observe only targets visible before the very first input, including a
/// possible Pass. An empty-action prefix can have no target. Preserve that
/// outcome so that a later, unobservable roll cannot select a route.
pub fn openings(
    first: u64,
    count: u64,
    stage: bool,
    forced: &[Option<usize>],
    observe: impl Fn(u64) -> Option<usize>,
) -> Result<Value, String> {
    if stage || forced.iter().any(Option::is_some) {
        return Err("Opening branches require natural targeting on King Pom-Pom".into());
    }
    let slots: Vec<_> = (first..first + count).map(observe).collect();
    Ok(json!({"first":first,"slots":slots}))
}

pub struct Miss<A> {
    /// Number of original commands already accepted, including optional passes.
    pub used: usize,
    pub reason: &'static str,
    pub example: String,
    /// Actual playable commands if re-aligning only optional passes succeeded.
    pub recovered: Option<Vec<A>>,
}

/// Preserve the accepted prefix. Drop a pass if no prompt is open, or pass an
/// extra optional prompt if the desired input is not available. Every emitted
/// step must be accepted by the combat host, including each added pass.
pub fn realign<A: Clone + PartialEq>(
    path: &[A],
    used: usize,
    wait: &A,
    mut try_step: impl FnMut(&A) -> bool,
) -> Vec<A> {
    let mut actual = path[..used].to_vec();
    let mut next = used;
    while next < path.len() && actual.len() < 1024 {
        let m = &path[next];
        if try_step(m) {
            actual.push(m.clone());
            next += 1;
        } else if m == wait {
            next += 1;
        } else if try_step(wait) {
            actual.push(wait.clone());
        } else {
            break;
        }
    }
    actual
}

#[derive(Default)]
struct Row {
    n: u64,
    seed: u64,
    recovered: u64,
    example: String,
}

/// Null from the host means the exact path won. For every failure, group the
/// first difference by the original decision, even if recovery then succeeds.
pub fn study<A: PartialEq>(
    path: &[A],
    wait: &A,
    first: u64,
    count: u64,
    mut attempt: impl FnMut(u64) -> Option<Miss<A>>,
    encode: impl Fn(&[A]) -> Value,
) -> Value {
    let mut exact = Vec::new();
    let mut extra = Vec::new();
    let mut examples = Vec::new();
    let mut failures = BTreeMap::new();
    for seed in first..first + count {
        let Some(miss) = attempt(seed) else {
            exact.push(seed);
            continue;
        };
        let row = failures
            .entry((miss.used, miss.reason))
            .or_insert_with(|| Row {
                seed,
                example: miss.example,
                ..Row::default()
            });
        row.n += 1;
        if let Some(commands) = miss.recovered {
            extra.push(seed);
            row.recovered += 1;
            if examples.len() < 6 {
                examples.push(json!({"seed":seed,"path":encode(&commands),"decision":miss.used+1}));
            }
        }
    }
    let mut breaks = Vec::new();
    for ((used, reason), row) in failures {
        let pressed = path[..used].iter().filter(|&a| a != wait).count();
        let next = if path[used..].iter().any(|a| a != wait) {
            Some(pressed + 1)
        } else {
            None
        };
        breaks.push(json!({"decision":used+1,"pressed":pressed,"next":next,
            "pass":path.get(used)==Some(wait),"reason":reason,"seed":row.seed,"example":row.example,
            "count":row.n,"recovered":row.recovered}));
    }
    breaks.sort_by_key(|r| std::cmp::Reverse(r["count"].as_u64().unwrap()));
    json!({"audit":{"first":first,"count":count,"exact":exact,"extra":extra,"examples":examples,"failures":breaks}})
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn alignment_preserves_player_inputs_and_target_order() {
        let p = [1, 0, 0, 2, 3, 4];
        let legal = [1, 0, 2, 0, 3, 4];
        let mut i = 1;
        let result = realign(&p, 1, &0, |m| {
            let ok = legal.get(i) == Some(m);
            i += ok as usize;
            ok
        });
        assert_eq!(result, legal);
        assert_eq!(realign(&[1, 0, 2, 3], 1, &0, |m| *m == 3), [1]);
        assert_eq!(realign(&[1, 2], 1, &0, |m| *m == 0).len(), 1024);
    }
    #[test]
    fn audit_credits_each_seed_once() {
        let r = study(
            &[1, 0, 2],
            &0,
            10,
            4,
            |seed| {
                (seed != 11).then_some(Miss {
                    used: 1,
                    reason: "turn",
                    example: format!("seed {seed}"),
                    recovered: (seed == 12).then_some(vec![1, 2]),
                })
            },
            |path| json!(path),
        );
        assert_eq!(r["audit"]["exact"], json!([11]));
        assert_eq!(r["audit"]["extra"], json!([12]));
        let f = &r["audit"]["failures"][0];
        assert_eq!(f["next"], 2);
        assert_eq!(f["count"], 3);
        assert_eq!(f["recovered"], 1);
        assert_eq!(f["seed"], 10);
    }
}
