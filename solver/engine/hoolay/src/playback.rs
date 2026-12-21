//! User-supplied playback and the explicitly selected demonstration inputs.
//! No trace contains combat state used by the planner.
use super::*;
use hoolay::ECLIPSE;

pub(super) fn parse_path(raw: &Value) -> Result<Vec<Action>, String> {
    let list = raw
        .as_array()
        .ok_or("Supply a MoC path as a list of actions")?;
    if list.len() > 1024 {
        return Err("The MoC input limit is 1024 actions".into());
    }
    list.iter().map(Action::parse).collect()
}
pub(super) fn saved(route: u64) -> Result<Vec<Action>, String> {
    let text = match route {
        1 => include_str!("../../../../docs/moc/card-1.json"),
        16 => include_str!("../../../../docs/moc/card-16.json"),
        28 => include_str!("../../../../docs/moc/card-28.json"),
        181 => include_str!("../../../../docs/moc/card-181.json"),
        186 => include_str!("../../../../docs/moc/card-186.json"),
        _ => return Err("Choose a saved Hoolay route (1, 16, 28, 181 or 186)".into()),
    };
    let doc: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
    parse_path(&doc["actions"])
}

/// Replay legal inputs and passes against a fresh state. As in moc_search.follow,
/// an earlier natural kill ends a trial before any now-superfluous commands.
pub(super) fn follow(mut b: Battle<'static>, path: &[Action]) -> (Battle<'static>, Option<Action>) {
    for &action in path {
        if !b.stop.is_empty() {
            break;
        }
        if b.wave == 2 && b.stage.foes_finished(&b) {
            b.step(WAIT);
            break;
        }
        if !b.legal().contains(&action) {
            return (b, Some(action));
        }
        b.step(action);
    }
    if b.stop.is_empty() && b.wave == 2 && b.stage.foes_finished(&b) {
        b.step(WAIT);
    }
    (b, None)
}
pub(super) fn checked_replay(
    before: &Battle,
    path: &[Action],
    limits: search::Limits,
) -> Result<Battle<'static>, String> {
    let mut b = Battle::new(before.stage, before.config, before.seed, true);
    for (j, &action) in path.iter().enumerate() {
        if !b.legal().contains(&action) {
            return Err(format!(
                "Planned action {} was unavailable on replay",
                j + 1
            ));
        }
        if limits.finish_assists
            && action != WAIT
            && b.inserts.front().is_some_and(|x| *x != Insert::Entry)
        {
            return Err("Replay interrupted a pending Assist".into());
        }
        b.step(action);
    }
    if limits.avoid_rage && b.moon_entries > 0 {
        return Err("Replay entered Moon Rage".into());
    }
    if before.victory != b.victory
        || before.stop != b.stop
        || before.wave != b.wave
        || before.phase != b.phase
        || before.av != b.av
        || before.energy != b.energy
        || before.ally_hp != b.ally_hp
        || before.account != b.account
        || before.custom != b.custom
        || before.instant_gauge != b.instant_gauge
        || before.dealt != b.dealt
        || before.hit_seq != b.hit_seq
        || before.wolves != b.wolves
        || before.instants != b.instants
        || before.bloodlust != b.bloodlust
        || before.irate != b.irate
        || before.event_clocks != b.event_clocks
        || before.rng != b.rng
    {
        return Err("The chosen plan diverged on independent replay".into());
    }
    Ok(b)
}
pub(super) fn diagnose(
    stage: &'static dyn Stage,
    config: Config,
    path: &[Action],
    first: u64,
    count: u64,
) -> Value {
    use hsr_common::audit::{realign, study, Miss};
    study(
        path,
        &WAIT,
        first,
        count,
        |seed| {
            let mut b = Battle::new(stage, config, seed, false);
            let mut used = 0;
            for &m in path {
                if !b.stop.is_empty()
                    || b.wave == 2 && b.stage.foes_finished(&b)
                    || !b.legal().contains(&m)
                {
                    break;
                }
                b.step(m);
                used += 1;
            }
            if b.stop.is_empty() && b.wave == 2 && b.stage.foes_finished(&b) {
                b.step(WAIT)
            }
            if b.victory {
                return None;
            }
            let mut example = String::new();
            let reason = if !b.stop.is_empty() {
                example = b.stop.clone();
                "Encounter ended"
            } else if let Some(&Action(kind, actor, _)) = path.get(used) {
                let i = actor as usize;
                if b.mem.prompt {
                    "Mem needed a target"
                } else if kind == Wait {
                    "No pass prompt"
                } else if kind == Ult && i < 4 && b.energy[i] + 1e-6 < config.units[i].cap {
                    example = format!(
                        "Slot {} had {:.3} / {:.0} Energy.",
                        i + 1,
                        b.energy[i],
                        config.units[i].cap
                    );
                    "Energy short"
                } else if kind == Skill && b.sp == 0 {
                    "No Skill Points"
                } else if b.change_bar || b.stage.foes_finished(&b) {
                    "Stage change pending"
                } else if b.legal().contains(&WAIT) {
                    "An extra prompt was open"
                } else {
                    "Input or target unavailable"
                }
            } else {
                "The rotation ended"
            };
            let recovered = if !b.stop.is_empty() || used >= path.len() {
                None
            } else {
                let actual = realign(path, used, &WAIT, |&m| {
                    if !b.stop.is_empty() || !b.legal().contains(&m) {
                        return false;
                    }
                    b.step(m);
                    true
                });
                if b.stop.is_empty() && b.wave == 2 && b.stage.foes_finished(&b) {
                    b.step(WAIT)
                }
                b.victory.then_some(actual)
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
pub(super) fn verify(
    stage: &'static dyn Stage,
    config: Config,
    path: &[Action],
    first: u64,
    count: u64,
) -> Value {
    let mut wins = vec![];
    for seed in first..first + count {
        let (b, _) = follow(Battle::new(stage, config, seed, false), path);
        if b.victory {
            wins.push(seed);
        }
    }
    json!({"first":first,"count":count,"wins":wins,"clears":wins.len()})
}

const ENEMY_PINS: &[Option<usize>] = &[
    Some(MEM),
    Some(T),
    Some(W),
    Some(W),
    Some(H),
    Some(MEM),
    Some(MEM),
    Some(MEM),
];
const WOLF_PINS: &[u32] = &[ECLIPSE.id; 3];
const INSTANT_PINS: &[&[i32]] = &[
    &[0, 2, 12, 2, -10, -11, -10, -11, -10, -11],
    &[12, 2, 12, -10, -10, -10, -10, -10, -10, -10],
];
pub(super) fn pins(condition: &str) -> Result<Bindings, String> {
    match condition {
        "none" => Ok(Bindings::default()),
        "enemies" => Ok(Bindings {
            targets: ENEMY_PINS,
            wolves: WOLF_PINS,
            instants: &[],
        }),
        "example" => Ok(Bindings {
            targets: ENEMY_PINS,
            wolves: WOLF_PINS,
            instants: INSTANT_PINS,
        }),
        _ => Err("Use condition none, enemies or example for showcase playback".into()),
    }
}

// These are player commands and prompt choices only, from moc_replay.py.
// No timing, damage, Energy, enemy order or health is supplied here.
const DEMO: &str = "TU RS TS WA WB RM WU HU HA @W RU WA WS RB TB HA WS TS RA RS RM HA
    @wave2 WU HU @entry TU WA WB TB RS @mem HU RU HA WA WS RM HA
    TB @R WU RB WA @extra HU WS TS TU HA RU RM HA RA RB HU";

fn advance_to(b: &mut Battle, path: &mut Vec<Action>, prompt: &str) -> bool {
    if prompt == "@entry" {
        if b.inserts.front() != Some(&Insert::Entry) || !b.legal().contains(&WAIT) {
            return false;
        }
        b.step(WAIT);
        path.push(WAIT);
        return true;
    }
    let attacks = b.mem_attacks;
    while b.stop.is_empty() && path.len() < 1024 {
        let ready = match prompt {
            "@wave2" => b.wave == 2 && b.av == 0.,
            "@W" => b.active == Some(W) && !b.extra,
            "@R" => b.active == Some(R) && !b.extra,
            "@extra" => b.active == Some(W) && b.extra,
            "@mem" => b.mem_attacks > attacks,
            "input" => (b.active.is_some() && b.inserts.is_empty()) || b.mem.prompt,
            _ => false,
        };
        if ready {
            return true;
        }
        if !b.legal().contains(&WAIT) {
            break;
        }
        b.step(WAIT);
        path.push(WAIT);
    }
    false
}
pub(super) fn showcase(b: &mut Battle, path: &mut Vec<Action>) -> String {
    for token in DEMO.split_whitespace() {
        if token.starts_with('@') {
            if !advance_to(b, path, token) {
                return if b.stop.is_empty() {
                    format!("Missed {} prompt", &token[1..])
                } else {
                    b.stop.clone()
                };
            }
            continue;
        }
        let actor = "HWRT".find(&token[..1]).unwrap();
        let kind = match token.as_bytes()[1] {
            b'A' => Assist,
            b'U' => Ult,
            b'B' => Basic,
            b'S' => Skill,
            b'M' => Support,
            _ => unreachable!(),
        };
        if kind != Ult {
            advance_to(b, path, "input");
        }
        let arg = if kind == Ult && actor != T {
            actor as i32
        } else if kind == Support || (actor == T && matches!(kind, Skill | Ult)) {
            H as i32
        } else if kind == Assist || (actor == R && (kind == Skill || b.mem.epic > 0)) {
            -1
        } else {
            -10
        };
        let action = Action(kind, actor as i32, arg);
        if !b.legal().contains(&action) {
            if !b.stop.is_empty() {
                return b.stop.clone();
            }
            if kind == Ult {
                return format!(
                    "{token} unavailable ({:.3}/{})",
                    b.energy[actor], b.config.units[actor].cap
                );
            }
            let who = b
                .active
                .map(short)
                .unwrap_or(if b.mem.prompt { "Mem" } else { "no input" });
            return format!("{token} unavailable on {who}");
        }
        b.step(action);
        path.push(action);
    }
    advance_to(b, path, "end");
    if b.victory {
        String::new()
    } else if b.stop.is_empty() {
        "Inputs exhausted".into()
    } else {
        b.stop.clone()
    }
}
