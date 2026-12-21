//! A single-target roll in King Pom-Pom IV. Preserve the RNG algorithm for
//! equal and unequal aggro, even if a replay pins the final target.
use super::PyRng;
use serde_json::{json, Value};

pub struct TargetRoll {
    /// The Songbirds use host actor ID 11 and probability row 4.
    pub slot: usize,
    natural: usize,
    forced: bool,
    weights: [f64; 4],
    flock: bool,
}

impl TargetRoll {
    pub fn draw(rng: &mut PyRng, weights: [f64; 4], flock: bool, pin: Option<usize>) -> Self {
        // Equal-weight targets use Python's integer choice. A weighted draw
        // consumes the stream differently even at identical probabilities.
        let natural = if flock {
            debug_assert!(weights.iter().all(|&x| x == 100.));
            rng.randbelow(5)
        } else if weights.iter().all(|&x| x == weights[0]) {
            rng.randbelow(4)
        } else {
            rng.weighted_index(&weights)
        };
        let slot = pin.unwrap_or(if natural == 4 { 11 } else { natural });
        Self {
            slot,
            natural,
            forced: pin.is_some(),
            weights,
            flock,
        }
    }
    /// Record values captured before any hit, shield or summon reaction.
    pub fn annotate(&self, events: &mut [Value]) {
        if let Some(e) = events.last_mut() {
            let mut weights = self.weights.to_vec();
            if self.flock {
                weights.push(100.)
            }
            let sum = weights.iter().sum::<f64>();
            let picked = if self.slot == 11 { 4 } else { self.slot };
            let chances: Vec<_> = weights
                .iter()
                .map(|x| {
                    if sum > 0. {
                        x / sum
                    } else {
                        1. / weights.len() as f64
                    }
                })
                .collect();
            e["targeting"] = json!({"weights":weights,"chances":chances,"total":sum,"slot":picked,
                "natural":self.natural,"pinned":self.forced});
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn pinned_targets_preserve_rng_and_record_the_natural_draw() {
        for weights in [[100.; 4], [75., 75., 100., 100.]] {
            for seed in 0..32 {
                let mut a = PyRng::new(seed);
                let mut b = a.clone();
                let expected = if weights[0] == 100. {
                    b.randbelow(4)
                } else {
                    b.weighted_index(&weights)
                };
                let target = TargetRoll::draw(&mut a, weights, false, Some(1));
                assert_eq!(target.slot, 1);
                assert_eq!(target.natural, expected);
                assert_eq!(a.random(), b.random());
                let mut events = [json!({})];
                target.annotate(&mut events);
                assert_eq!(events[0]["targeting"]["total"], weights.iter().sum::<f64>());
                assert_eq!(events[0]["targeting"]["pinned"], true);
            }
        }
    }
    #[test]
    fn songbirds_are_a_fifth_target_only_when_present() {
        let mut seen = false;
        for seed in 0..40 {
            let target = TargetRoll::draw(&mut PyRng::new(seed), [100.; 4], true, None);
            let mut events = [json!({})];
            target.annotate(&mut events);
            let record = &events[0]["targeting"];
            assert_eq!(record["chances"], json!([0.2, 0.2, 0.2, 0.2, 0.2]));
            if target.slot == 11 {
                assert_eq!(record["slot"], 4);
                seen = true;
            }
        }
        assert!(seen);
    }
}
