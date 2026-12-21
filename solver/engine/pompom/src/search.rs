//! Every child is simulated before ranking. A branch may explicitly pass
//! multiple Ultimate windows without losing a layer of the input budget.
use super::*;
use std::collections::HashMap;

#[derive(PartialEq, Eq, Hash)]
struct Bucket {
    phase: usize,
    active: usize,
    extra: bool,
    pending: bool,
    emanator: usize,
    future: u8,
    boost: bool,
    fox: i32,
    bank: i32,
    broken: bool,
    ready: u8,
    stacks: i32,
    queued: Vec<usize>,
}

impl Sim<'_> {
    fn future(&self) -> u8 {
        let mut mask = 0;
        for i in ALL {
            if self.gauge[i] == 0.
                && (self.active != i || self.extra)
                && !self.suspended.contains(&(i, false))
            {
                mask |= 1 << i
            }
        }
        mask
    }
    fn bucket(&self) -> Bucket {
        let phase = self.phase + self.board().map_or(0, |b| b.wave() as usize * 2);
        Bucket {
            phase,
            active: self.active,
            extra: self.extra,
            pending: !self.q.after.is_empty(),
            emanator: self.emanator,
            future: self.future(),
            boost: self.boost,
            fox: (self.fox / 100.).floor() as i32,
            bank: (self.overflow / 80.).floor() as i32,
            broken: self.broken,
            ready: self.ready_mask(),
            stacks: self.stacks,
            queued: self
                .q
                .actions
                .iter()
                .filter_map(|a| match a {
                    Insert::Buffered(Move(_, i, _)) => Some(*i),
                    _ => None,
                })
                .collect(),
        }
    }
    fn score(&self) -> f64 {
        if let Some(b) = self.board() {
            let next = sum(ALL.into_iter().map(|i| 1. - self.gauge[i] / 10000.));
            let reserve = self.energy[E]
                + self.overflow
                + 0.32 * self.fox
                + 0.30 * self.party
                + if self.boost { 480. } else { 0. };
            let progress =
                (b.wave() as f64 - 1.) * 12. + (b.phase() as f64 - 1.) * 1.5 - b.remaining() * 1e-6;
            let inserts = self
                .q
                .iter()
                .filter(|a| {
                    matches!(
                        a,
                        Insert::Extra(_) | Insert::Instant(..) | Insert::Buffered(_)
                    )
                })
                .count();
            return progress - 0.025 * self.av
                + 0.003 * reserve
                + 0.0025 * (self.energy[Y] + self.energy[P])
                + 0.012 * self.pl as f64
                + 0.1 * self.wish as f64
                + 0.15 * next
                + 0.18 * self.sp as f64
                + 0.8 * inserts as f64
                + if self.ascend > 0 { 0.45 } else { 0. };
        }
        let rem = (self.hp
            + if self.phase == 1 {
                self.c.data.boss[1]
            } else {
                0.
            })
            * 1e-6;
        let fields = self
            .adds
            .iter()
            .filter(|a| a.field && !a.dead)
            .map(|a| (16 - a.tally) as i32)
            .sum::<i32>();
        let alive = self.adds.iter().filter(|a| !a.dead).count();
        let progress = -(rem + 0.28 * self.av)
            - 0.012 * self.tough
            - 1.8 * self.stacks as f64
            - 0.12 * fields as f64
            - 0.8 * alive as f64
            + if self.broken { 4. } else { 0. };
        let pearl = self
            .q
            .iter()
            .filter(|a| matches!(a, Insert::Extra(_)))
            .count();
        let instant = self
            .q
            .iter()
            .filter(|a| matches!(a, Insert::Instant(..)))
            .count();
        let economy = 0.015 * self.pommy as f64
            + 0.008 * sum(self.energy)
            + 0.010 * self.pl.min(200) as f64
            + 1.6 * pearl as f64
            + 1.8 * instant as f64;
        let adds = sum(self
            .adds
            .iter()
            .map(|a| if a.dead { 1. } else { 1. - a.hp / a.max }));
        let reserve = self.energy[E]
            + self.overflow
            + 0.32 * self.fox
            + 0.30 * self.party
            + if self.boost { 480. } else { 0. };
        let free = self.future().count_ones() as usize
            + usize::from(self.active != NONE)
            + pearl
            + instant;
        self.phase as f64 * 25.
            + (progress + economy)
            + self.hp * 7.5e-7
            + adds * 0.45
            + reserve * 0.012
            + free as f64 * 2.2
            + if self.ascend > 0 { 1.3 } else { 0. }
            + if self.emanator != NONE { 1.4 } else { 0. }
            + self.pl as f64 * 0.009
    }
    pub(super) fn won(&self) -> bool {
        self.cleared
            && !self.wiped
            && if let Some(b) = self.board() {
                b.wave() == 2
                    && self.av < 150. - 1e-8
                    && b.stop().is_empty()
                    && self
                        .moc
                        .as_ref()
                        .unwrap()
                        .first_av
                        .is_some_and(|a| a < 150. - 1e-8)
            } else {
                self.av <= self.c.max_av
            }
    }
}

#[derive(Default)]
struct Stats {
    expanded: usize,
    waits: usize,
    discarded: usize,
    layers: usize,
    limited: bool,
}
struct Plan {
    path: Vec<Move>,
    found: bool,
    stats: Stats,
}
struct Candidate<'a> {
    score: f64,
    sim: Box<Sim<'a>>,
    path: Vec<Move>,
}

fn plan(initial: Sim<'_>, width: usize, depth: usize) -> Plan {
    let initial = Box::new(initial);
    let mut stats = Stats::default();
    if initial.won() {
        return Plan {
            path: vec![],
            found: true,
            stats,
        };
    }
    let mut frontier = vec![(initial, Vec::new())];
    let mut best = Vec::new();
    let mut best_score = f64::NEG_INFINITY;
    let mut won_at = f64::INFINITY;
    let mut winner = None;
    for _ in 0..depth {
        stats.layers += 1;
        let mut candidates = vec![];
        for (mut state, mut path) in frontier {
            loop {
                if state.av >= won_at || state.done || state.wiped {
                    break;
                }
                let actions = state.legal();
                let wait = actions.last() == Some(&PASS);
                if state.moc.is_none() && state.active == E && !wait && state.live().len() > 2 {
                    stats.limited = true
                }
                for m in actions {
                    if m == PASS {
                        continue;
                    }
                    let mut sim = state.clone();
                    sim.step(m);
                    sim.settle();
                    stats.expanded += 1;
                    if sim.wiped || sim.av >= won_at {
                        continue;
                    }
                    if sim.won() {
                        let mut path = path.clone();
                        path.push(m);
                        if sim.av == 0. || sim.moc.is_some() {
                            return Plan {
                                path,
                                found: true,
                                stats,
                            };
                        }
                        won_at = sim.av;
                        winner = Some(path);
                        continue;
                    }
                    // A dropped strict-zero branch must never compete with a
                    // legal input. Keep a partial replay for diagnosing misses.
                    let score = sim.score();
                    if sim.board().is_some_and(|b| !b.stop().is_empty()) {
                        stats.limited = true
                    }
                    if score > best_score {
                        best_score = score;
                        best = path.clone();
                        best.push(m)
                    }
                    if sim.done {
                        continue;
                    }
                    let mut next = path.clone();
                    next.push(m);
                    candidates.push(Candidate {
                        score,
                        sim,
                        path: next,
                    })
                }
                if !wait {
                    break;
                }
                state.step(PASS);
                state.settle();
                path.push(PASS);
                stats.waits += 1;
                if state.won() && state.av < won_at {
                    if state.av == 0. || state.moc.is_some() {
                        return Plan {
                            path,
                            found: true,
                            stats,
                        };
                    }
                    won_at = state.av;
                    winner = Some(path.clone());
                    break;
                }
                if path.len() > 512 {
                    stats.limited = true;
                    break;
                }
            }
        }
        candidates.retain(|x| x.sim.av < won_at);
        if candidates.is_empty() {
            return Plan {
                found: winner.is_some(),
                path: winner.unwrap_or(best),
                stats,
            };
        }
        candidates.sort_by(|a, b| b.score.total_cmp(&a.score));
        let mut counts = HashMap::<Bucket, usize>::new();
        for x in &mut candidates {
            let n = counts.entry(x.sim.bucket()).or_default();
            x.score -= *n as f64 * 3.;
            *n += 1;
        }
        candidates.sort_by(|a, b| b.score.total_cmp(&a.score));
        stats.discarded += candidates.len().saturating_sub(width);
        frontier = candidates
            .into_iter()
            .take(width)
            .map(|x| (x.sim, x.path))
            .collect();
    }
    stats.limited = true;
    Plan {
        found: winner.is_some(),
        path: winner.unwrap_or(best),
        stats,
    }
}

fn replay<'a>(
    c: &'a Config,
    seed: u64,
    path: &[Move],
    record: bool,
    trace: bool,
) -> (Sim<'a>, usize) {
    play(Sim::new(c, seed, record, trace), path)
}
pub(super) fn tracked_replay<'a>(
    c: &'a Config,
    seed: u64,
    path: &[Move],
    record: bool,
    trace: bool,
    tracker: Option<rolls::Tracker>,
) -> Result<(Sim<'a>, usize), String> {
    let (s, used) = play(Sim::with_rolls(c, seed, record, trace, tracker), path);
    s.check_change()?;
    Ok((s, used))
}
fn play<'a>(mut s: Sim<'a>, path: &[Move]) -> (Sim<'a>, usize) {
    s.snapshot();
    let mut used = 0;
    for &m in path {
        if !s.legal().contains(&m) {
            break;
        }
        s.step(m);
        s.settle();
        used += 1;
        s.snapshot()
    }
    (s, used)
}
fn verify(c: &Config, path: &[Move], first: usize, count: usize) -> Value {
    let mut wins = vec![];
    let mut opening = [0usize; 4];
    let mut first_wins = [0usize; 4];
    for seed in first..first + count {
        let (s, _) = replay(c, seed as u64, path, false, false);
        if let Some(&i) = s.hit_seq.first() {
            opening[i] += 1;
            if s.won() {
                first_wins[i] += 1
            }
        }
        if s.won() {
            wins.push(seed)
        }
    }
    json!({"first":first,"count":count,"wins":wins,"clears":wins.len(),
        "openings":opening,"by_opening":first_wins})
}
fn parse_path(req: &Value) -> Result<Vec<Move>, String> {
    let seq = req["path"]
        .as_array()
        .ok_or("Supply a path of legal inputs")?;
    if seq.len() > 1024 {
        return Err("Maximum replay length is 1024 inputs".into());
    }
    let moc = req
        .get("stage")
        .and_then(Value::as_str)
        .is_some_and(|key| key != "pompom");
    seq.iter().map(|m| Move::parse(m, moc)).collect()
}

pub fn dispatch(req: &Value) -> Result<Value, String> {
    if !matches!(req.get("team"), None | Some(Value::String(_)))
        || req["team"].as_str().unwrap_or("evanescia") != "evanescia"
    {
        return Err("Expected the Evanescia team".into());
    }
    let c = Config::new(req)?;
    let op = req["op"].as_str().unwrap_or("search");
    let seed = number(req, "seed", 1, 0, i32::MAX as usize)?;
    let first = number(req, "first", 1001, 0, i32::MAX as usize)?;
    let count = number(
        req,
        "verify",
        0,
        usize::from(matches!(op, "verify" | "diagnose" | "openings")),
        10000,
    )?;
    if first + count > i32::MAX as usize + 1 {
        return Err("Verification range exceeds the seed limit".into());
    }
    if req.get("roll_change").is_some() && (!matches!(op, "replay" | "resume") || count != 0) {
        return Err("A damage roll can only be changed in a single replay".into());
    }
    if op == "rolls" {
        if count != 0 {
            return Err("Roll analysis uses one seed".into());
        }
        return rolls::analyze(&c, seed as u64, &parse_path(req)?);
    }
    if op == "openings" {
        return hsr_common::audit::openings(
            first as u64,
            count as u64,
            c.stage.is_some(),
            &c.forced,
            |test| {
                replay(&c, test, &[], false, false)
                    .0
                    .hit_seq
                    .first()
                    .copied()
            },
        );
    }
    let change = req
        .get("roll_change")
        .map(|v| {
            serde_json::from_value::<rolls::Change>(v.clone())
                .map_err(|e| format!("Invalid roll change: {e}"))
        })
        .transpose()?;
    let trace = read(req, "trace", false)?;
    let Plan { path, found, stats } = match op {
        "diagnose" => {
            let path = parse_path(req)?;
            return Ok(audit::diagnose(
                &path,
                first,
                count,
                |seed| replay(&c, seed, &path, false, false),
                |s| s.won(),
            ));
        }
        "verify" => return Ok(json!({"verification":verify(&c,&parse_path(req)?,first,count)})),
        "search" | "resume" => {
            let width = number(
                req,
                "width",
                if c.stage.is_some() { 10 } else { 48 },
                1,
                256,
            )?;
            let depth = number(req, "depth", if c.max_av == 0. { 48 } else { 96 }, 1, 256)?;
            let mut prefix = if op == "resume" {
                parse_path(req)?
            } else {
                Vec::new()
            };
            let (mut initial, used) = tracked_replay(
                &c,
                seed as u64,
                &prefix,
                false,
                false,
                change.map(rolls::Tracker::replace),
            )?;
            if used != prefix.len() {
                return Err(format!("Prefix stopped before decision {}", used + 1));
            }
            initial.rolls = None;
            let mut p = plan(initial, width, depth);
            if !prefix.is_empty() {
                prefix.append(&mut p.path);
                if prefix.len() > 1024 {
                    return Err("The resulting plan exceeds 1024 actions".into());
                }
                p.path = prefix;
            }
            p
        }
        "replay" => Plan {
            path: parse_path(req)?,
            found: false,
            stats: Stats::default(),
        },
        _ => {
            return Err("Select search, resume, replay, rolls, openings, verify or diagnose".into())
        }
    };
    let (mut s, used) = tracked_replay(
        &c,
        seed as u64,
        &path,
        true,
        trace,
        change.map(rolls::Tracker::replace),
    )?;
    if found && (!s.won() || used != path.len()) {
        return Err("Candidate failed its independent replay".into());
    }
    let (status, reason) = if s.won() && s.moc.is_some() {
        (
            "clear",
            format!(
                "Both waves under 150 AV ({:.3} and {:.3})",
                s.moc.as_ref().unwrap().first_av.unwrap(),
                s.av
            ),
        )
    } else if s.won() {
        ("clear", format!("Both phases cleared in {:.3} AV", s.av))
    } else if let Some(b) = s.board().filter(|b| !b.stop().is_empty()) {
        (
            if op == "replay" {
                "stopped"
            } else {
                "incomplete"
            },
            b.stop().to_owned(),
        )
    } else if op == "replay" {
        (
            "stopped",
            if s.wiped {
                "A party member fell".into()
            } else if s.done {
                "AV limit reached".into()
            } else if used == path.len() {
                "Path ended before the boss fell".into()
            } else {
                format!("Decision {} unavailable", used + 1)
            },
        )
    } else if stats.discarded > 0 || stats.limited {
        (
            "incomplete",
            "Search limit reached. Other choices or seeds may clear.".into(),
        )
    } else {
        (
            "none",
            "No modeled clear on this seed and AV budget.".into(),
        )
    };
    let r = s.rec.take().unwrap();
    let mut out = json!({"status":status,"reason":reason,"seed":seed,"av":s.av,"phase":s.phase,
        "path":path.iter().map(|m|m.value()).collect::<Vec<_>>(),"used":used,
        "expanded":stats.expanded,"waits":stats.waits,"discarded":stats.discarded,"layers":stats.layers,
        "events":r.events,"targets":s.hit_seq,"damage":s.damage,"hp":s.hp,
        "notes":["Encounter timing and damage use the current community model. A successful replay is a prediction."],
        "verification":verify(&c,&path,first,if s.won(){count}else{0})});
    if change.is_some() {
        out["roll_change"] = req["roll_change"].clone();
        if !s.won() {
            out["mismatch"] = s.first_miss(&path, used);
        }
    }
    if trace {
        out["states"] = json!(r.states);
        out["details"] = Value::Array(r.details);
        out["packets"] = json!(r.packets)
    }
    if let Some(b) = s.board() {
        let m = s.moc.as_ref().unwrap();
        out["encounter"] = hsr_stages::encounter_for_party(req["stage"].as_str().unwrap());
        let mut prev = 0.;
        for e in out["events"].as_array_mut().unwrap() {
            let shield = e["barrier"].as_f64().unwrap_or_default();
            if prev > shield {
                e["barrier_damage"] = json!(prev - shield)
            }
            prev = shield;
        }
        out["wave"] = json!(b.wave());
        out["waves"] = if let Some(a) = m.first_av {
            json!([a, s.av])
        } else {
            json!([s.av])
        };
        out["remaining"] = json!(b.remaining());
        out["barrier"] = json!(b.barrier());
        out["hp"] = json!(b.enemy_hp());
        out["enemy_hp"] = json!(b.enemy_hp());
        let scenario=match req["stage"].as_str().unwrap(){
            "swarm-nightmare"=>format!("Choose {} for Nemesis. Gene Duplication and Sting timing are estimates.",NAMES[req["nemesis"].as_u64().unwrap_or(0) as usize]),
            "yabuli"=>"Yabuli's second HP bar is twice the first. The model excludes barrier hits from Aha's True damage tally.".to_string(),
            "lance-of-fury"=>"Attack Nikador. His Lance follows his turn. War Armor and Conquered timing are estimates.".to_string(),
            _=>"The model tracks Rebel's Aha interruption and Shadow's Imprisonment. Some Moon Rage branches can stop the search.".to_string()
        };
        out["notes"]=json!([
            "Experimental MoC. Each wave has a strict 150 AV limit.",
            if b.pl_per_ult()>0{
                "The party schedules Aha Instants. Memory Turbulence grants 5 Punchlines per Ultimate."
            }else{
                "The party schedules Aha Instants. Memory Turbulence grants 50% Basic ATK damage."
            },
            scenario,
            "Timing, damage and enemy targeting are predictions. The search skips unsupported branches."
        ]);
    }
    Ok(out)
}
