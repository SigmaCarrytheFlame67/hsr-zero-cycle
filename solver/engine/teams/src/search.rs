use super::*;
use data::parse;

#[cfg(feature = "parity")]
fn diagnostic(s: &State) -> Value {
    let mut rng = s.rng.clone();
    let mut data = json!({
        "av":s.av,"first_hit":s.first_hit,"phase":s.phase,"boss":[s.boss.hp,s.boss.tough,s.boss.stacks,s.boss.broken,s.boss.inherited,s.boss.gauge],
        "adds":s.adds.iter().map(|a|json!([a.hp,a.max,a.tally,a.field,a.dead,a.second,a.suppressed,a.gauge])).collect::<Vec<_>>(),
        "hp":s.hp,"max_hp":s.max_hp,"gauge":s.gauge,"spd":s.spd,"energy":s.energy,
        "sp":s.sp,"pl":s.points,"pl_total":s.pl_total,"pommy":s.pommy,"bliss":s.bliss,
        "draw":rng.getrandbits(32),"legal":s.legal(),"cleared":s.cleared,"wiped":s.wiped,
    });
    if s.sw() {
        let a = &s.arcade;
        let p = &s.pearl;
        data["sw"] = json!([
            a.mmr,
            a.uses,
            a.bank,
            a.god,
            a.e2_pending,
            a.chain,
            a.thrill
        ]);
        data["pearl"] = json!([p.cb, p.learn, p.archetype, p.firewall]);
        data["cb"] = json!(SLOTS.map(|i| s.cb(i)).collect::<Vec<_>>());
        data["elation"] = json!(SLOTS.map(|i| s.elation(i)).collect::<Vec<_>>());
        data["instant"] = json!([
            s.aha_speed,
            s.aha_gauge,
            s.revel.zone,
            s.revel.fortune,
            s.revel.woe
        ]);
    } else if s.wave() {
        let (a, r, d, h) = (
            &s.summer.avent,
            &s.summer.robin,
            &s.summer.dahlia,
            &s.summer.aha,
        );
        data["wave"] = json!([a.fervor, a.casts, a.a6, a.upgraded, a.aha_bonus]);
        data["robin"] = json!([
            r.vibes,
            r.members,
            r.tally,
            r.fever,
            r.present,
            r.fraction,
            r.fever.then_some((r.gauge, r.speed, r.timer))
        ]);
        data["dahlia"] = json!([d.zone, d.ready, d.partner, d.casts, d.wilt, d.e4]);
        data["aha"] = json!([
            h.wish,
            h.ascend,
            h.threshold,
            h.cd,
            h.emanator,
            h.aura,
            h.debt,
            s.aha_speed,
            s.aha_gauge
        ]);
        data["cb"] = json!(SLOTS.map(|i| s.cb(i)).collect::<Vec<_>>());
        data["elation"] = json!(SLOTS.map(|i| s.elation(i)).collect::<Vec<_>>());
    } else {
        let n = &s.nova;
        data["nova"] = json!([
            n.charge,
            n.uses,
            n.semaphore,
            n.source,
            n.remaining,
            n.protocol,
            n.co_drive
        ]);
        data["march"] = json!([n.march, n.master, n.enhanced]);
        data["tribbie"] = json!([n.numinosity, n.zone]);
        data["ting"] = json!([n.bene, n.ult_turns]);
    }
    data
}

type RawAct = (String, i32, i32);
fn match_action(legal: &[Act], raw: &RawAct) -> Option<Act> {
    legal
        .iter()
        .copied()
        .find(|x| x.0 == raw.0 && x.1 == raw.1 && x.2 == raw.2)
}

pub fn dispatch(req: &Value) -> Result<Value, String> {
    if req["op"] == "cones" {
        return Ok(cones::catalog().clone());
    }
    let cfg = Config::new(req)?;
    let seed: u64 = parse(req, "seed", 1)?;
    if seed > MAX_SEED {
        return Err("Seed must be between 0 and 2147483647".into());
    }
    #[cfg(feature = "parity")]
    if req["op"] == "probe" {
        let path: Vec<RawAct> = parse(req, "path", Vec::new())?;
        let mut s = State::new(cfg, seed, false);
        s.settle();
        let mut out = vec![diagnostic(&s)];
        for raw in path {
            let Some(a) = match_action(&s.legal(), &raw) else {
                break;
            };
            s.step(a);
            s.settle();
            out.push(diagnostic(&s));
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
    let moc = cfg.stage.is_some();
    let width: usize = parse(req, "width", if moc { 10 } else { 48 })?;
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
        return hsr_common::audit::openings(first, count, moc, &cfg.forced, |test| {
            replay(cfg.clone(), test, &[], false)
                .0
                .first_hit
                .map(|i| if i == 11 { BIRD } else { i })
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
    let nslots = if cfg.team == Team::Waveflair { 5 } else { 4 };
    let mut openings = vec![0u64; nslots];
    let mut by_opening = vec![0u64; nslots];
    for test in first..first + count {
        let (trial, _) = replay(cfg.clone(), test, &path, false);
        if let Some(i) = trial.first_hit {
            let slot = if i == 11 { BIRD } else { i };
            openings[slot] += 1;
            if trial.cleared {
                by_opening[slot] += 1;
            }
        }
        if trial.cleared {
            wins.push(test);
        }
    }
    if !moc && openings.get(BIRD) == Some(&0) {
        openings.pop();
        by_opening.pop();
    }
    let verification = json!({"first":first,"count":count,"wins":wins,"clears":wins.len(),
                              "openings":openings,"by_opening":by_opening});
    if op == "verify" {
        return Ok(json!({"verification":verification}));
    }
    let (s, used) = replay(cfg.clone(), seed, &path, true);
    let status = if s.cleared {
        "clear"
    } else if op == "replay" {
        "stopped"
    } else if exhaustive {
        "none"
    } else {
        "incomplete"
    };
    let reason = if s.cleared && moc {
        "Both waves cleared before 150 AV apiece.".to_string()
    } else if s.cleared {
        "Both King Pom-Pom phases cleared within the AV budget.".to_string()
    } else if op == "replay" {
        if s.wiped {
            "An ally was defeated.".into()
        } else if s.halted {
            s.board()
                .map(|b| b.stop())
                .filter(|s| !s.is_empty())
                .unwrap_or("The automatic action limit was reached.")
                .to_string()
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
    let mut notes = Vec::new();
    if s.sw() && cfg.max_av == 0. && path.is_empty() && !s.cleared {
        notes
            .push("At battle entry no Ultimate was ready. Every remaining turn needs positive AV.");
    }
    if s.wave() {
        if cfg.tech[DAHLIA] && cfg.tech[AHA] {
            notes.push(if cfg.dimension == 2 {
                "The Dahlia’s Dimension is active."
            } else {
                "Aha’s Dimension is active."
            });
        }
        notes.push("Experimental Waveflair team. Summer Songbirds, Fever and Dance Partners follow the current simulator model.");
    } else if s.is_nova() {
        notes.push("Experimental Starblazer model. One field tally per uninterrupted Ultimate, including all beams and pulses.");
    }
    if !cfg.all_targets && !s.wave() {
        notes.push(if s.sw() && moc {
            "Quick search checks one Farming click and the maximum. Other timings can change the result."
        } else if s.sw() {
            "Quick search uses a reduced set of enemy targets and Farming click counts."
        } else {
            "Quick search uses automatic Pulse timing."
        });
    }
    if cfg.forced.iter().any(|i| i.is_some()) {
        notes.push("Forced hit choices also apply to verification trials.");
    }
    if s.is_nova() && !moc && cfg.buff != Buff::Banana {
        notes.push("This team has no Elation Skills. Banana adds Punchline and strengthens Skills and Ultimates.");
    }
    if let Some(b) = s.board() {
        let stage = req["stage"].as_str().unwrap();
        let waves = if let Some(a) = s.moc.as_ref().unwrap().first_av {
            json!([a, s.av])
        } else {
            json!([s.av])
        };
        notes.push(
            "Experimental MoC. Both waves must finish before 150 AV with all four allies alive.",
        );
        notes.push(if b.pl_per_ult() > 0 {
            "Memory Turbulence grants 5 Punchlines per Ultimate."
        } else {
            "Memory Turbulence grants 50% Basic ATK damage."
        });
        let detail = match stage {
            "swarm-nightmare" => format!(
                "Choose {} for Nemesis. Gene Duplication and Sting timing are estimates.",
                s.u(req["nemesis"].as_u64().unwrap_or(0) as usize).name
            ),
            "yabuli" => {
                "Hits absorbed by Yabuli's barrier do not add to recorded True damage.".to_string()
            }
            "lance-of-fury" => {
                "Target Nikador. War Armor and Conquered timing are estimates.".to_string()
            }
            _ => "Moon Rage can stop unsupported branches.".to_string(),
        };
        notes.push(&detail);
        let out = json!({
            "status":status,"reason":reason,"seed":seed,"av":s.av,
            "encounter":hsr_stages::encounter_for_party(stage),"wave":b.wave(),"waves":waves,
            "phase":b.phase(),"hp":b.enemy_hp(),"enemy_hp":b.enemy_hp(),"barrier":b.barrier(),
            "remaining":b.remaining(),"toughness":b.enemies()[0].toughness,"targets":s.targets,
            "path":path,"executed":used,"used":used,"expanded":expanded,"events":s.events,
            "verification":verification,"notes":notes,
        });
        return Ok(out);
    }
    Ok(json!({
        "status":status,"reason":reason,"seed":seed,"av":s.av,"waves":waves,
        "phase":s.phase,"hp":s.boss.hp,"max_hp":s.boss.max,"toughness":s.boss.tough,"targets":s.targets,
        "path":path,"executed":used,"expanded":expanded,"events":s.events,
        "verification":verification,"notes":notes,
    }))
}

const MAX_SEED: u64 = 2147483647;
const MAX_DEPTH: usize = 180;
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
            } else if s.halted {
                "Action limit reached"
            } else if let Some((kind, slot, _)) = path.get(used) {
                let i = *slot as usize;
                if kind == "wait" {
                    "No pass prompt"
                } else if kind == "ult" && i < 4 && !s.ult_ready(i) {
                    let u = s.u(i);
                    if s.sw() && i == SW || s.wave() && i == AHA || u.max_energy <= 0. {
                        "Ultimate unavailable"
                    } else {
                        example = format!(
                            "{} had {:.3} / {:.0} Energy.",
                            u.name, s.energy[i], u.max_energy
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
        if let Some(b) = self.board() {
            return (b.wave() as f64 - 1.) * 10. + (b.phase() as f64 - 1.) * 1.5
                - b.remaining() * 1e-6;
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
        let e: f64 = SLOTS
            .map(|i| self.energy[i] / self.u(i).max_energy.max(1.))
            .sum();
        let promise: f64 = self
            .q
            .actions
            .iter()
            .chain(self.q.after.iter())
            .map(|a| match a.0 {
                "pearl" | "e2" | "instant" | "pommy" | "nova_decimation" => 1.8,
                "ult" | "nova_manual" => 1.,
                _ => 0.,
            })
            .sum();
        let economy = self.pommy as f64 * 0.018 + e * 0.8 + promise;
        let kit = if self.sw() {
            let a = &self.arcade;
            a.mmr as f64 * 0.012
                + self.points.min(200) as f64 * 0.009
                + a.uses as f64 * 0.7
                + if a.god { 1. } else { 0. }
                + self.cb(SW).min(200.) * 0.003
        } else if self.wave() {
            let h = &self.summer.aha;
            let r = &self.summer.robin;
            let w = &self.summer.avent;
            let d = &self.summer.dahlia;
            let ally_av: f64 = SLOTS.map(|i| self.gauge[i] / self.spd[i]).sum();
            (if r.fever { 2. } else { 0. })
                + r.members as f64 * 0.5
                + r.vibes * 0.1
                + h.wish as f64 * 0.4
                + h.ascend as f64 * 0.8
                + self.points.min(180) as f64 * 0.013
                + w.fervor as f64 * 0.13
                + w.casts as f64 * 0.5
                + self.cb(WAVE).min(200.) * 0.005
                + d.zone as f64 * 0.3
                - ally_av * 0.019
        } else {
            let n = &self.nova;
            let ally_av: f64 = SLOTS.map(|i| self.gauge[i] / self.spd[i]).sum();
            (if n.protocol { 3. } else { 0. })
                + (if n.co_drive { 1. } else { 0. })
                + (if n.master == Some(HIME) { 1.2 } else { 0. })
                + (if n.bene == Some(HIME) { 1. } else { 0. })
                + n.zone as f64 * 0.5
                + n.uses as f64 * 0.25
                + n.march as f64 * 0.1
                + n.charge as f64 * 0.1
                - ally_av * 0.018
        };
        if self.moc.is_some() {
            let urgency = if penalty < 1. { 0.006 } else { 0.025 };
            return self.progress() + 0.31 * (economy + kit) + 0.07 * self.sp as f64
                - urgency * self.av;
        }
        self.progress() + economy + kit - penalty * self.av
    }
}

#[derive(PartialEq, Eq, Hash)]
struct Bucket {
    phase: u8,
    slice: i32,
    stacks: u8,
    active: Option<(usize, &'static str)>,
    resource: u16,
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
    let mut resource = 0u16;
    let mut action_ready = 0u8;
    if structural {
        last = WAIT;
        prev = WAIT;
        if s.sw() {
            resource = s.arcade.god as u16
                | ((s.arcade.uses as u16) << 1)
                | ((s.pearl.learn as u16) << 5)
                | ((s.pearl.archetype.unwrap_or(4) as u16) << 8);
        } else if s.wave() {
            let r = &s.summer.robin;
            let h = &s.summer.aha;
            resource = r.members as u16
                | ((h.ascend as u16) << 2)
                | ((h.emanator.unwrap_or(4) as u16) << 5)
                | ((s.summer.dahlia.zone as u16) << 8)
                | ((s.summer.avent.casts as u16) << 11);
        } else {
            let n = &s.nova;
            resource = n.protocol as u16
                | ((n.uses as u16) << 1)
                | ((n.master.unwrap_or(4) as u16) << 4)
                | ((n.bene.unwrap_or(4) as u16) << 8)
                | ((n.zone as u16) << 12);
        }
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
        phase: s.phase,
        slice: (s.av / 5.) as i32,
        stacks: s.board().map_or(s.boss.stacks, |b| b.wave()),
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
        if s.wiped || s.av >= self.cap {
            return false;
        }
        if s.cleared {
            self.cap = if s.moc.is_some() { 0. } else { s.av };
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
        let pressure = if hold {
            0.4
        } else if initial.sw() {
            13.
        } else {
            1.
        };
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
                    if state.done() || state.av >= self.cap {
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
                    if !state.cfg.all_targets
                        && legal.iter().any(|a| {
                            if state.sw() {
                                a.0 == "farm" || a.0 == "basic" && a.slot() == SW
                            } else {
                                state.is_nova() && a.0 == "ult" && a.slot() == HIME
                            }
                        })
                    {
                        self.result.exhaustive = false;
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
                        // Bound peak memory when Pulse masks or many Farming
                        // click counts expand in the same browser job.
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
            pool.retain(|c| c.state.av < self.cap);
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
    if initial.moc.is_some() && initial.cleared {
        return engine.result;
    }
    engine.pass(initial.clone(), Pass::Clock);
    if !engine.result.exhaustive && engine.cap > 0. && engine.result.expanded < MAX_NODES {
        engine.pass(initial, Pass::Commands);
    }
    engine.result
}
