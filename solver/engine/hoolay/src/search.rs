//! Beam search from the initial battle state. Never reads saved plans.
//! Diversity buckets shape the beam only. They are not equivalence proofs.
use super::*;
use services::WEIGHTLESS;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy)]
pub(super) struct Limits {
    pub width: usize,
    pub depth: usize,
    pub wide: bool,
    pub refine: bool,
    pub finish_assists: bool,
    pub avoid_rage: bool,
}
#[derive(Clone)]
pub(super) struct Node {
    pub b: Battle<'static>,
    pub path: Vec<Action>,
}
pub(super) struct ResultLine {
    pub node: Node,
    pub expanded: usize,
    pub starts: usize,
    pub exits: BTreeMap<String, usize>,
}

fn flag(x: bool) -> f64 {
    if x {
        1.
    } else {
        0.
    }
}
impl Battle<'_> {
    fn resources(&self, transition: bool) -> f64 {
        let (h, m, t) = (&self.nova, &self.mem, &self.ting);
        let power = ALL.map(|i| self.energy[i] / self.config.units[i].cap);
        let ready = power.map(|p| flag(p >= 0.999999));
        let weights = if self.wave == 1 || transition {
            [1.08, 0.31, 0.32, 0.74]
        } else {
            [0.81, 0.30, 0.23, 0.56]
        };
        let bars = ALL
            .iter()
            .map(|&i| weights[i] * (0.8 * power[i] + 0.2 * ready[i]))
            .sum::<f64>();
        let mut setup = 0.23 * f64::from(m.support[H].min(2))
            + 0.35 * m.charge
            + 0.16 * f64::from(t.ult[H])
            + 0.17 * flag(t.bene == Some(H))
            + 0.12 * flag(h.co_drive);
        if transition || (self.wave == 1 && self.av > 150. * 0.57) {
            setup += 1.50 * power[T].powi(3) + 0.38 * power[H].powi(2) + 0.55 * power[W].powi(3);
            setup += 0.24 * flag(h.protocol == Protocol::Verdict && h.dec >= 4);
        }
        if transition {
            setup += 0.23 * ready[W] + 0.21 * ready[T] + 0.23 * ready[H];
            setup += 0.21 * f64::from(t.bene_turns)
                + 0.26 * f64::from(h.semaphore)
                + 0.15 * flag(m.epic > 0);
        } else if self.wave == 2 {
            setup += 0.83 * flag(self.enemies[0].debuffs[WEIGHTLESS] > 0);
            setup += 0.17 * f64::from(m.support[H])
                + 0.10 * f64::from(t.bene_turns)
                + 0.21 * f64::from(h.semaphore);
        }
        let mut attacks =
            0.055 * f64::from(h.dec) + 0.21 * f64::from(h.verdict) + 0.38 * f64::from(h.uses);
        if h.pending {
            attacks += 0.13;
        }
        if matches!(self.inserts.front(), Some(Insert::Manual(_))) {
            attacks += 0.48;
        }
        bars + setup + attacks + 0.052 * f64::from(self.sp.min(3))
    }
    fn remaining(&self) -> f64 {
        self.stage.remaining(self)
    }
    fn rank(&self) -> f64 {
        let eff = (150. - self.av) / 150.;
        let progress = if self.wave == 1 {
            let hp = self.enemies.iter().map(|e| e.hp).sum::<f64>();
            let spread = if self.enemies.len() >= 2 {
                (self.enemies[0].hp - self.enemies[1].hp).abs()
            } else {
                0.
            };
            -hp / 1e6 + 6.75 * eff - 0.10 * spread / 1e6
        } else {
            let progress = -self.remaining() / 1e6 + 11.25 * eff;
            if self.phase == 2 && self.av > 110. {
                return progress + self.resources(false) * ((150. - self.av) / 40.).max(0.08);
            }
            progress
        };
        progress + self.resources(false)
    }
    fn choices(&self, finish: bool) -> Vec<Action> {
        let actions = self.legal();
        if finish
            && self.inserts.front().is_some_and(|i| *i != Insert::Entry)
            && actions.contains(&WAIT)
        {
            vec![WAIT]
        } else {
            actions
        }
    }
    fn moves(&self, limits: Limits) -> Vec<Action> {
        let mut actions = self.choices(limits.finish_assists);
        if !limits.wide {
            actions.retain(|&Action(kind, a, target)| {
                if (kind == Support || (a == T as i32 && matches!(kind, Skill | Ult)))
                    && target != H as i32
                {
                    return false;
                }
                !(a == H as i32 && kind == Basic && self.sp > 0)
            });
        }
        actions
    }
}

impl Node {
    fn child(&self, step: Action, limits: Limits) -> Self {
        let mut n = self.clone();
        let wave = n.b.wave;
        n.b.step(step);
        n.path.push(step);
        while n.b.stop.is_empty()
            && n.b.wave == wave
            && n.b.choices(limits.finish_assists) == [WAIT]
        {
            if n.path.len() >= 1024 {
                n.b.interrupt("Event limit reached");
                break;
            }
            n.b.step(WAIT);
            n.path.push(WAIT);
        }
        n
    }
}
fn keep(nodes: Vec<Node>, width: usize, transition: bool) -> Vec<Node> {
    let mut ranked: Vec<_> = nodes
        .into_iter()
        .map(|n| {
            let score = if transition {
                n.b.resources(true)
            } else {
                n.b.rank()
            };
            (score, n)
        })
        .collect();
    // Python's sort is stable. Keep the original move order when scores tie.
    ranked.sort_by(|a, b| b.0.total_cmp(&a.0));
    let mut seen = BTreeSet::new();
    let mut chosen = Vec::with_capacity(width);
    let mut reserve = vec![];
    for (_, n) in ranked {
        let b = &n.b;
        let sig = (
            (
                b.phase,
                (b.av / 8.) as i32,
                b.active,
                b.extra,
                b.nova.protocol,
                b.nova.uses,
                b.nova.dec,
                b.nova.verdict,
            ),
            b.energy.map(|e| (e / 25.).round_ties_even() as i32),
            b.sp.min(3),
            (5. * b.mem.charge) as i32,
            b.mem.support[H],
            b.ting.bene,
            b.account.signature(),
            ALL.map(|i| !b.stage.can_act(b, i)),
            b.inserts.clone(),
            b.enemies
                .iter()
                .map(|e| (e.hp / 100000.) as i32)
                .collect::<Vec<_>>(),
        );
        if !seen.insert(sig) {
            reserve.push(n);
            continue;
        }
        chosen.push(n);
        if chosen.len() == width {
            return chosen;
        }
    }
    chosen.extend(reserve.into_iter().take(width - chosen.len()));
    chosen
}
impl ResultLine {
    fn consider(&mut self, node: Node, limits: Limits) -> Option<Node> {
        self.expanded += 1;
        if limits.avoid_rage && node.b.moon_entries > 0 {
            *self.exits.entry("Avoid Moon Rage".into()).or_default() += 1;
            return None;
        }
        if node.b.victory {
            self.node = node;
            return None;
        }
        if node.b.remaining() < self.node.b.remaining() {
            self.node = node.clone();
        }
        if !node.b.stop.is_empty() {
            *self.exits.entry(node.b.stop.clone()).or_default() += 1;
            None
        } else {
            Some(node)
        }
    }
    fn refine(&mut self, mut root: Node, limits: Limits) {
        // Retry from the first legal window in the last fifth of the clock.
        for &a in self.node.path.iter().skip(root.path.len()) {
            root.b.step(a);
            root.path.push(a);
            if root.b.wave == 2 && root.b.av >= 120. && root.b.stop.is_empty() {
                break;
            }
        }
        if root.b.wave != 2 || root.b.av < 120. || !root.b.stop.is_empty() {
            return;
        }
        let mut beam = vec![root];
        for _ in 0..limits.depth {
            let mut pool = vec![];
            for n in &beam {
                for a in n.b.moves(limits) {
                    if let Some(child) = self.consider(n.child(a, limits), limits) {
                        pool.push(child);
                    }
                    if self.node.b.victory {
                        return;
                    }
                }
            }
            if pool.is_empty() {
                return;
            }
            beam = keep(pool, limits.width * 3, false);
        }
    }
}

pub(super) fn search(
    stage: &'static dyn Stage,
    config: Config,
    seed: u64,
    limits: Limits,
    prefix: Vec<Action>,
) -> Result<ResultLine, String> {
    let mut b = Battle::new(stage, config, seed, false);
    for (i, &action) in prefix.iter().enumerate() {
        if !b.legal().contains(&action) {
            return Err(format!("Prefix stopped before decision {}", i + 1));
        }
        if limits.finish_assists
            && action != WAIT
            && b.inserts.front().is_some_and(|x| *x != Insert::Entry)
        {
            return Err("The prefix interrupts an Assist with Finish assists enabled".into());
        }
        b.step(action);
    }
    if limits.avoid_rage && b.moon_entries > 0 {
        return Err("The prefix enters Moon Rage with Avoid Moon Rage enabled".into());
    }
    let root = Node { b, path: prefix };
    let mut result = ResultLine {
        node: root.clone(),
        expanded: 0,
        starts: 0,
        exits: BTreeMap::new(),
    };
    let mut beam = vec![root.clone()];
    for wave in root.b.wave..=2 {
        let mut winners = vec![];
        for _ in 0..limits.depth {
            let mut pool = vec![];
            for n in &beam {
                for a in n.b.moves(limits) {
                    if let Some(child) = result.consider(n.child(a, limits), limits) {
                        if child.b.wave != wave {
                            winners.push(child);
                        } else {
                            pool.push(child);
                        }
                    }
                    if result.node.b.victory {
                        return Ok(result);
                    }
                }
            }
            beam = keep(pool, limits.width, false);
            if beam.is_empty() {
                break;
            }
        }
        if winners.is_empty() {
            break;
        }
        beam = keep(winners, limits.width, true);
        result.starts = beam.len();
    }
    if limits.refine && result.node.b.wave == 2 && result.node.b.phase == 2 {
        result.refine(root, limits);
    }
    Ok(result)
}
