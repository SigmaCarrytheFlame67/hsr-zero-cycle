use super::*;
use data::parse;

#[cfg(feature = "parity")]
fn diagnostic(s: &mut State) -> Value {
    let mut rng = s.rng.clone();
    let packet = std::mem::take(&mut s.packets);
    let mut d = json!({
        "av":s.av,"first_hit":s.first_hit,"phase":s.phase,"boss":[s.boss.hp,s.boss.tough,s.boss.stacks,s.boss.broken,s.boss.inherited,s.boss.gauge],
        "adds":s.adds.iter().map(|a|json!([a.hp,a.max,a.tally,a.field,a.dead,a.second,a.suppressed,a.gauge])).collect::<Vec<_>>(),
        "hp":s.hp,"max_hp":s.max_hp,"gauge":s.gauge,"spd":s.spd,"energy":s.energy,
        "sp":s.sp,"cap":s.sp_cap,"pl":s.points,"pommy":s.pommy,"bliss":s.bliss,
        "draw":rng.getrandbits(32),"legal":s.legal(),"cleared":s.cleared,"wiped":s.wiped,
        "debuffs":s.debuffs,"targets":s.targets,"packets":packet,"gear":s.gear.snapshot(),
    });
    d["kits"] = json!(SLOTS.map(|i| s.role(i).counters(s, i)).collect::<Vec<_>>());
    d
}

type RawAct = (String, i32, i32);
fn match_action(legal: &[Act], raw: &RawAct) -> Option<Act> {
    legal
        .iter()
        .copied()
        .find(|x| x.0 == raw.0 && x.1 == raw.1 && x.2 == raw.2)
}

pub fn dispatch(req: &Value) -> Result<Value, String> {
    if req["op"] == "catalog" {
        return data::catalog();
    }
    let cfg = Config::new(req)?;
    let seed: u64 = parse(req, "seed", 1)?;
    if seed > MAX_SEED {
        return Err("Seed must be between 0 and 2147483647".into());
    }
    #[cfg(feature = "parity")]
    if req["op"] == "probe" {
        let path: Vec<RawAct> = parse(req, "path", Vec::new())?;
        let mut s = State::new(cfg, seed, true);
        s.settle();
        let mut out = vec![diagnostic(&mut s)];
        for raw in path {
            let Some(a) = match_action(&s.legal(), &raw) else {
                break;
            };
            s.step(a);
            s.settle();
            out.push(diagnostic(&mut s));
        }
        return Ok(json!(out));
    }
    let op = match req.get("op") {
        None => "search",
        Some(v) => v.as_str().ok_or("Invalid operation")?,
    };
    if !matches!(
        op,
        "search" | "resume" | "replay" | "verify" | "diagnose" | "openings"
    ) {
        return Err("Unknown team operation".into());
    }
    let width: usize = parse(req, "width", 48)?;
    if !(1..=256).contains(&width) {
        return Err("Choose a beam width from 1 to 256".into());
    }
    let first: u64 = parse(req, "first", (seed + 1) % (MAX_SEED + 1))?;
    let count: u64 = parse(req, "verify", 0)?;
    if count > 10000
        || matches!(op, "verify" | "diagnose" | "openings") && count == 0
        || first > MAX_SEED
        || first + count > MAX_SEED + 1
    {
        return Err("Verify 1–10000 seeds in range 0–2147483647".into());
    }
    if op == "openings" {
        return hsr_common::audit::openings(first, count, cfg.moc.is_some(), &cfg.forced, |test| {
            replay(cfg.clone(), test, &[], false).0.first_hit
        });
    }
    let mut expanded = 0;
    let mut exhaustive = false;
    let mut path: Vec<RawAct> = if op == "search" {
        Vec::new()
    } else {
        if req.get("path").is_none() {
            return Err("Playback requires a path".into());
        }
        let path: Vec<RawAct> = parse(req, "path", Vec::new())?;
        if path.len() > 1024 || path.iter().any(|a| a.0.len() > 32) {
            return Err("Playback path too long".into());
        }
        path
    };
    if matches!(op, "search" | "resume") {
        // Search always has an empty prefix. Only the explicit resume mode
        // can retain player decisions. Never skip a rejected command.
        let (initial, used) = replay(cfg.clone(), seed, &path, false);
        if used != path.len() {
            return Err(format!("Prefix stopped before decision {}", used + 1));
        }
        let result = plan(initial, width);
        expanded = result.expanded;
        exhaustive = result.exhaustive;
        path.extend(result.path.into_iter().map(|a| (a.0.to_string(), a.1, a.2)));
        if path.len() > 1024 {
            return Err("The resulting plan exceeds 1024 actions".into());
        }
    }
    if op == "diagnose" {
        return Ok(diagnose(cfg, &path, first, count));
    }
    let mut wins = Vec::new();
    let mut openings = [0u64; 4];
    let mut by_opening = [0u64; 4];
    for test in first..first + count {
        let (trial, _) = replay(cfg.clone(), test, &path, false);
        if let Some(slot) = trial.first_hit {
            openings[slot] += 1;
            if trial.cleared {
                by_opening[slot] += 1;
            }
        }
        if trial.cleared {
            wins.push(test);
        }
    }
    let verification = json!({"first":first,"count":count,"wins":wins,"clears":wins.len(),
                              "openings":openings,"by_opening":by_opening});
    if op == "verify" {
        return Ok(json!({"verification":verification}));
    }
    let (s, used) = replay(cfg.clone(), seed, &path, true);
    if s.moc.is_some() {
        return Ok(s.moc_result(op, seed, &path, used, expanded, verification));
    }
    let status = if s.cleared {
        "clear"
    } else if op == "replay" {
        "stopped"
    } else if exhaustive {
        "none"
    } else {
        "incomplete"
    };
    let reason = if s.cleared {
        "Both King Pom-Pom phases cleared within the AV budget.".to_string()
    } else if op == "replay" {
        if s.wiped {
            "An ally was defeated.".into()
        } else if s.halted {
            "The automatic action limit was reached.".into()
        } else if s.timed_out {
            "The next action is beyond the AV budget.".into()
        } else if let Some(a) = path.get(used) {
            format!(
                "Input {} ({}, slot {}) unavailable.",
                used + 1,
                a.0,
                i64::from(a.1) + 1
            )
        } else {
            format!("Input {} is missing.", used + 1)
        }
    } else if exhaustive {
        "No clear within this AV budget for the modeled choices on this seed.".into()
    } else {
        "Search limit reached. Showing the best progress found on this seed.".into()
    };
    let waves = match s.phase_change {
        None => vec![s.av],
        Some(split) => vec![split, s.av - split],
    };
    let mut notes = vec![
        "Experimental party. This models the simulator's current Light Cone and relic effects.",
    ];
    if cfg.actors.iter().any(|u| u.panel_only) {
        notes.push("At least one equipped Light Cone contributes only panel and base stats.");
    }
    if cfg.forced.iter().any(Option::is_some) {
        notes.push("Forced hits also apply to verification.");
    }
    if cfg.buff != Buff::Banana {
        notes.push("This party has no Elation skills. Banana strengthens Skills and Ultimates.");
    }
    if cfg.max_av == 0. && path.is_empty() && !s.cleared {
        notes.push("No zero-time action remaining after the opening.");
    }
    let mut result = json!({
        "status":status,"reason":reason,"seed":seed,"av":s.av,"waves":waves,
        "phase":s.phase,"hp":s.boss.hp,"max_hp":s.boss.max,"toughness":s.boss.tough,"targets":s.targets,
        "path":path,"executed":used,"expanded":expanded,"events":s.events,
        "verification":verification,"notes":notes,
    });
    if let Some(i) = cfg.dimension {
        result["active_dim_slot"] = json!(i);
    }
    Ok(result)
}

const MAX_SEED: u64 = 2147483647;
const MAX_DEPTH: usize = 600;
const MAX_NODES: usize = 240000;

fn replay(cfg: Rc<Config>, seed: u64, path: &[RawAct], record: bool) -> (State, usize) {
    let mut s = State::new(cfg, seed, record);
    s.settle();
    let mut n = 0;
    for raw in path {
        if s.done() {
            break;
        }
        let Some(a) = match_action(&s.legal(), raw) else {
            break;
        };
        s.step(a);
        s.settle();
        n += 1;
    }
    (s, n)
}

fn diagnose(cfg: Rc<Config>, path: &[RawAct], first: u64, count: u64) -> Value {
    use hsr_common::audit::{realign, study, Miss};
    let wait = ("wait".to_string(), -1, -1);
    study(
        path,
        &wait,
        first,
        count,
        |seed| {
            let (mut s, used) = replay(cfg.clone(), seed, path, false);
            if s.cleared {
                return None;
            }
            let mut example = String::new();
            let reason = if s.wiped {
                "An ally fell"
            } else if s.timed_out {
                "AV limit reached"
            } else if let Some(m) = s.moc.as_ref().filter(|m| !m.stop.is_empty()) {
                example = m.stop.clone();
                "Unsupported encounter branch"
            } else if s.halted {
                "Action limit reached"
            } else if let Some((kind, slot, _)) = path.get(used) {
                let i = *slot as usize;
                if kind == "wait" {
                    "No pass prompt"
                } else if kind == "ult" && i < 4 && !s.ult_ready(i) {
                    let u = s.u(i);
                    if u.energy_cap <= 0. {
                        "Ultimate unavailable"
                    } else if !s.role(i).accepts_energy() {
                        example = format!(
                            "{} had {:.0} / {:.0} Slashed Dream.",
                            u.name, s.energy[i], u.energy_cap
                        );
                        "Slashed Dream short"
                    } else {
                        example = format!(
                            "{} had {:.3} / {:.0} Energy.",
                            u.name, s.energy[i], u.energy_cap
                        );
                        "Energy short"
                    }
                } else if s.legal().contains(&WAIT) {
                    "An Ultimate prompt was open"
                } else if kind == "skill" && s.sp == 0 {
                    "No Skill Points"
                } else {
                    "Input or target unavailable"
                }
            } else {
                "The rotation ended"
            };
            let recovered = if s.done() || used >= path.len() {
                None
            } else {
                let actual = realign(path, used, &wait, |m| {
                    if s.done() {
                        return false;
                    }
                    let Some(action) = match_action(&s.legal(), m) else {
                        return false;
                    };
                    s.step(action);
                    s.settle();
                    true
                });
                s.cleared.then_some(actual)
            };
            Some(Miss {
                used,
                reason,
                example,
                recovered,
            })
        },
        |xs| json!(xs),
    )
}

struct ResultPath {
    path: Vec<Act>,
    expanded: usize,
    exhaustive: bool,
}

struct Candidate {
    state: State,
    path: Vec<Act>,
    score: f64,
}
impl State {
    fn progress(&self) -> f64 {
        if self.moc.is_some() {
            return self.moc_progress();
        }
        let phase = (self.phase - 1) as f64;
        let fields: f64 = self
            .adds
            .iter()
            .map(|a| if a.field { a.tally as f64 / 16. } else { 1. })
            .sum();
        let adds: f64 = self
            .adds
            .iter()
            .map(|a| {
                if a.dead {
                    1.
                } else if a.second {
                    0.6 + 0.4 * (1. - a.hp / a.max)
                } else {
                    (1. - a.hp / a.max) * if a.corrupted { 0.6 } else { 1. }
                }
            })
            .sum();
        100. * phase
            + 40. * (1. - self.boss.hp / self.boss.max)
            + 14. * (1. - self.boss.tough / self.boss.max_tough)
            + if self.boss.broken { 4. } else { 0. }
            + 3. * (2. * self.phase as f64 - self.boss.stacks as f64)
            + 2. * fields
            + 1.8 * adds
    }
    fn score(&self, penalty: f64) -> f64 {
        let mut score = self.progress() + self.pommy as f64 * 0.018 + self.sp as f64 * 0.06;
        for i in SLOTS {
            score += self.energy[i] / self.u(i).energy_cap.max(1.) * 0.7;
            score += self.role(i).score(self, i);
            score -= self.gauge[i] / self.spd[i] * 0.016;
        }
        score - penalty * self.av
    }
    fn total_av(&self) -> f64 {
        if self.moc.is_some() {
            self.av + self.phase_change.unwrap_or(0.)
        } else {
            self.av
        }
    }
}

#[derive(PartialEq, Eq, Hash)]
struct Bucket {
    phase: u8,
    slice: i32,
    stacks: u8,
    active: Option<(usize, &'static str)>,
    resource: u32,
    action_ready: u8,
    previous: (&'static str, i32),
    last: Act,
}
fn bucket(item: &Candidate, structural: bool) -> Bucket {
    let s = &item.state;
    let mut last = item.path[item.path.len() - 1];
    if last.2 < 0 {
        last.2 = -1;
    }
    let mut prev = item.path.iter().rev().nth(1).copied().unwrap_or(WAIT);
    let mut resource = 0u32;
    let mut action_ready = 0u8;
    if structural {
        last = WAIT;
        prev = WAIT;
        resource = u32::from_le_bytes(std::array::from_fn(|i| s.role(i).focus(s, i)));
        for i in SLOTS {
            if s.ult_ready(i) {
                action_ready |= 1 << i;
            }
            if s.gauge[i] < 1. {
                action_ready |= 1 << (i + 4);
            }
        }
    }
    Bucket {
        resource,
        action_ready,
        phase: s.board().map_or(s.phase, |b| b.wave() * 4 + b.phase()),
        slice: (s.av / 5.) as i32,
        stacks: s
            .board()
            .map_or(s.boss.stacks, |b| b.live_targets().len() as u8),
        active: s.active.map(|t| (t.i, t.kind)),
        previous: (prev.0, prev.1),
        last,
    }
}

fn prune(mut pool: Vec<Candidate>, width: usize, structural: bool) -> Vec<Candidate> {
    if pool.len() <= width {
        return pool;
    }
    pool.sort_by(|a, b| b.score.total_cmp(&a.score));
    let mut groups = std::collections::HashSet::new();
    let mut chosen = Vec::with_capacity(width);
    let mut alternate = Vec::new();
    let cap = (width * 4 / 5).max(1);
    for item in pool {
        if chosen.len() < cap && groups.insert(bucket(&item, structural)) {
            chosen.push(item);
        } else if alternate.len() < width {
            alternate.push(item);
        }
        if chosen.len() >= cap && chosen.len() + alternate.len() >= width {
            break;
        }
    }
    chosen.extend(alternate.into_iter().take(width - chosen.len()));
    chosen
}

/// The two passes explore different input windows. Clock ranks every choice
/// (including Wait). Commands expands all consecutive holds before charging
/// one layer, so delaying an Ultimate can compete with using it immediately.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Pass {
    Clock,
    Commands,
}

struct Search {
    best: f64,
    cap: f64,
    width: usize,
    result: ResultPath,
}
impl Search {
    fn consider(&mut self, s: &State, path: &[Act]) -> bool {
        self.result.expanded += 1;
        if s.halted {
            self.result.exhaustive = false;
        }
        if s.wiped || s.total_av() >= self.cap {
            return false;
        }
        if s.cleared {
            self.cap = s.total_av();
            self.result.path = path.to_vec();
            return false;
        }
        if self.cap.is_infinite() {
            let score = s.progress();
            if score > self.best {
                self.best = score;
                self.result.path = path.to_vec();
            }
        }
        !s.done()
    }
    fn pass(&mut self, initial: State, mode: Pass) {
        let hold = mode == Pass::Commands;
        // AV sensitivity is a ranking heuristic only. Success always means
        // both HP bars reached zero before or at the requested horizon.
        let pressure = if hold { 0.20 } else { 0.40 };
        let mut queue = vec![Candidate {
            state: initial,
            path: Vec::new(),
            score: 0.,
        }];
        for _ in 0..MAX_DEPTH {
            let mut pool = Vec::new();
            for mut parent in queue {
                loop {
                    let state = &parent.state;
                    if state.done() || state.total_av() >= self.cap {
                        break;
                    }
                    if parent.path.len() >= 512 {
                        self.result.exhaustive = false;
                        break;
                    }
                    let legal = state.legal();
                    if legal.is_empty() {
                        self.result.exhaustive = false;
                        break;
                    }
                    let can_pass = hold && legal.last() == Some(&WAIT);
                    for act in legal {
                        if can_pass && act == WAIT {
                            break;
                        }
                        if self.result.expanded >= MAX_NODES {
                            self.result.exhaustive = false;
                            return;
                        }
                        let mut child = state.clone();
                        child.step(act);
                        child.settle();
                        let mut path = Vec::with_capacity(parent.path.len() + 1);
                        path.extend_from_slice(&parent.path);
                        path.push(act);
                        if self.consider(&child, &path) {
                            let score = child.score(pressure);
                            pool.push(Candidate {
                                state: child,
                                path,
                                score,
                            });
                        }
                        if self.cap == 0. {
                            return;
                        }
                        // Limit peak memory even on wide target menus.
                        if pool.len() >= self.width * 8 {
                            self.result.exhaustive = false;
                            pool = prune(pool, self.width * 2, hold);
                        }
                    }
                    if !can_pass {
                        break;
                    }
                    if self.result.expanded >= MAX_NODES {
                        self.result.exhaustive = false;
                        return;
                    }
                    parent.path.push(WAIT);
                    parent.state.step(WAIT);
                    parent.state.settle();
                    if !self.consider(&parent.state, &parent.path) {
                        break;
                    }
                }
            }
            pool.retain(|c| c.state.total_av() < self.cap);
            if pool.is_empty() {
                return;
            }
            if pool.len() > self.width {
                self.result.exhaustive = false;
            }
            queue = prune(pool, self.width, hold);
        }
        self.result.exhaustive = false;
    }
}
fn plan(initial: State, width: usize) -> ResultPath {
    let mut engine = Search {
        width,
        best: initial.progress(),
        cap: f64::INFINITY,
        result: ResultPath {
            path: Vec::new(),
            expanded: 0,
            exhaustive: !initial.halted,
        },
    };
    engine.pass(initial.clone(), Pass::Clock);
    if !engine.result.exhaustive && engine.cap > 0. && engine.result.expanded < MAX_NODES {
        engine.pass(initial, Pass::Commands);
    }
    engine.result
}
