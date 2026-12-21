//! Compare the exact path with a deterministic retry that only changes passes.
use super::*;
use hsr_common::audit::{realign, study, Miss};

impl Sim<'_> {
    pub(super) fn blockage(&self, next: Option<Move>) -> (&'static str, String) {
        if self.wiped {
            return ("An ally fell", String::new());
        }
        if let Some(b) = self.board().filter(|b| !b.stop().is_empty()) {
            return ("Encounter ended", b.stop().to_owned());
        }
        if self.done {
            return (
                "AV limit reached",
                format!(
                    "Phase {} ended the attempt at {:.0} boss HP.",
                    self.phase,
                    self.hp.max(0.)
                ),
            );
        }
        let Some(Move(kind, slot, _)) = next else {
            return (
                "The rotation ended",
                format!("{:.0} boss HP remained.", self.hp.max(0.)),
            );
        };
        if kind == Ult && !self.ready(slot) {
            if slot == A {
                return (
                    "Wishpower short",
                    format!("Aha had {} / 8 Wishpower.", self.wish),
                );
            }
            let need = if slot == E {
                240.
            } else {
                self.unit(slot).max_en
            };
            return (
                "Energy short",
                format!(
                    "{} had {:.3} / {:.0} Energy.",
                    NAMES[slot], self.energy[slot], need
                ),
            );
        }
        let legal = self.legal();
        if legal.contains(&PASS) {
            return (
                "An Ultimate prompt was open",
                format!(
                    "{} could use an Ultimate.",
                    legal
                        .iter()
                        .filter(|x| x.0 == Ult)
                        .map(|x| x.1)
                        .fold(Vec::new(), |mut v, i| {
                            if !v.contains(&NAMES[i]) {
                                v.push(NAMES[i])
                            }
                            v
                        })
                        .join(" or ")
                ),
            );
        }
        if self.active < NONE {
            let turn = format!("{} had to act.", NAMES[self.active]);
            if kind == Wait {
                return ("No pass prompt", turn);
            }
            if kind == Skill && self.sp == 0 {
                return ("No Skill Points", turn);
            }
            if slot != self.active {
                return ("Turn order changed", turn);
            }
        }
        ("Input or target unavailable", String::new())
    }
}

/// The same routine works with an alternate stage host by changing the entry
/// and success checks, without substituting a different combat model.
pub(super) fn diagnose<'a>(
    path: &[Move],
    first: usize,
    count: usize,
    mut replay: impl FnMut(u64) -> (Sim<'a>, usize),
    won: impl Fn(&Sim<'a>) -> bool,
) -> Value {
    study(
        path,
        &PASS,
        first as u64,
        count as u64,
        |seed| {
            let (mut s, used) = replay(seed);
            if won(&s) {
                return None;
            }
            let (reason, example) = s.blockage(path.get(used).copied());
            let recovered = if !s.wiped && !s.done && used < path.len() {
                let commands = realign(path, used, &PASS, |&m| {
                    if !s.legal().contains(&m) {
                        return false;
                    }
                    s.step(m);
                    s.settle();
                    true
                });
                won(&s).then_some(commands)
            } else {
                None
            };
            Some(Miss {
                used,
                reason,
                example,
                recovered,
            })
        },
        |xs| Value::Array(xs.iter().map(|m| m.value()).collect()),
    )
}
