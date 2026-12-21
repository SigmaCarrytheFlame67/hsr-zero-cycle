//! More floor 12 fights on the same clock and action search as Hoolay.
//! The stage selects encounter rules only. Every party action comes from
//! hsr_hoolay::run_stage, including independent replay of the search result.
#[rustfmt::skip]
mod data;
mod lance;
mod party_hoolay;
mod swarm;
#[cfg(test)]
mod tests;
mod yabuli;

use data::*;
pub use hsr_hoolay::{
    BoardClock, BoardOutcome, BoardTurn, Element, Enemy, HitPacket, HitResult, IncomingHit,
    PartyHost, PartyView, Stage, StageBoard,
};

pub fn yabuli_stage() -> &'static dyn Stage {
    &yabuli::Yabuli
}
/// Resolve the same floor-12 table for a party that owns its own clock.
/// This path never loads the command scripts or Nova-specific entry actions.
pub fn stage_for_party(slug: &str, nemesis: Option<usize>) -> Result<&'static dyn Stage, String> {
    if slug != "swarm-nightmare" && nemesis.is_some() {
        return Err("Nemesis selection is specific to Swarm Nightmare".into());
    }
    Ok(match slug {
        "hoolay" => &party_hoolay::PartyHoolay,
        "yabuli" => yabuli_stage(),
        "swarm-nightmare" => SWARMS
            .get(nemesis.unwrap_or(0))
            .ok_or("Choose a Nemesis ally from slot 0 to 3")?,
        "lance-of-fury" => &lance::Lance,
        _ => return Err(format!("Unknown floor 12 encounter {slug}")),
    })
}
use hsr_hoolay::{run_stage, Battle, EnemyDef, Target, H, MEM, R, T, W};
use serde_json::{json, Value};

const NAMES: [&str; 4] = ["Himeko Nova", "Welt", "Trailblazer", "Tingyun"];
const FULL: f64 = 10_000.;
// For servants whose normal turn is explicitly disabled. Leave their Speed
// intact for timing calculations and set a gauge well outside the AV horizon.
const DORMANT: f64 = 1_000_000.;

#[derive(Clone, Copy)]
struct Skill {
    p: &'static [f64],
    energy: f64,
    delay: f64,
}
impl Skill {
    fn new(p: &'static [f64], energy: f64, delay: f64) -> Self {
        Self { p, energy, delay }
    }

    fn attack(self, b: &mut Battle, i: usize, name: &str, target: Target) {
        b.strike(i, name, target, self.p[0], self.energy);
    }
}

fn unit(actor: usize) -> usize {
    if actor == MEM {
        R
    } else {
        actor
    }
}

fn living<'a>(b: &'a Battle<'_>, id: u32) -> impl Iterator<Item = usize> + 'a {
    b.enemies
        .iter()
        .enumerate()
        .filter_map(move |(i, e)| (e.data.id == id && !e.dead()).then_some(i))
}

fn first(b: &Battle, id: u32) -> Option<usize> {
    living(b, id).next()
}

fn retire(b: &mut Battle, id: u32) {
    // Despawns are not kills. Do not pay Energy or trigger a deathrattle.
    for e in &mut b.enemies {
        if e.data.id == id {
            e.hp = 0.;
        }
    }
}

fn by_position(b: &Battle, position: impl Fn(&Enemy) -> i32) -> Vec<usize> {
    let mut order: Vec<_> = b
        .enemies
        .iter()
        .enumerate()
        .filter_map(|(i, e)| (!e.dead()).then_some(i))
        .collect();
    order.sort_by_key(|&i| position(&b.enemies[i]));
    order
}

fn normal_order(b: &Battle) -> Vec<usize> {
    b.enemies
        .iter()
        .enumerate()
        .filter_map(|(i, e)| (!e.dead()).then_some(i))
        .collect()
}

fn stop_if_defeated(b: &mut Battle) {
    if b.stop.is_empty() && b.ally_hp.iter().any(|&hp| hp <= 0.) {
        b.interrupt("Ally defeated");
    }
}

fn end_note(result: &mut Value, note: impl Into<String>) {
    if let Some(notes) = result.as_object_mut().and_then(|obj| {
        obj.entry("notes")
            .or_insert_with(|| json!([]))
            .as_array_mut()
    }) {
        notes.push(Value::String(note.into()));
    }
}

static SWARMS: [swarm::Swarm; 4] = [
    swarm::Swarm(H),
    swarm::Swarm(W),
    swarm::Swarm(R),
    swarm::Swarm(T),
];

pub fn dispatch(req: &Value) -> Result<Value, String> {
    let slug = req
        .get("stage")
        .and_then(Value::as_str)
        .ok_or("Choose a floor 12 encounter")?;
    if !matches!(
        req["op"].as_str(),
        Some("search" | "resume" | "replay" | "verify" | "diagnose")
    ) {
        return Err(
            "These floor 12 encounters support search, resume, replay, verify or diagnose".into(),
        );
    }
    if req.get("team").is_some_and(|v| v != "nova-moc") {
        return Err("This floor 12 encounter uses the nova-moc party".into());
    }
    if req.get("nemesis").is_some() && slug != "swarm-nightmare" {
        return Err("Nemesis selection is specific to Swarm Nightmare".into());
    }
    let (stage, group, side, boss, note): (&'static dyn Stage, u32, u8, EnemyDef, String) = match slug {
        "swarm-nightmare" => {
            let slot = match req.get("nemesis") {
                None => 0,
                Some(v) => v.as_u64().filter(|n| *n < 4)
                    .ok_or("Choose a Nemesis ally from slot 0 to 3")? as usize,
            };
            (&SWARMS[slot], 1037, 1, SWARM,
             format!("Choose {} for Nemesis. Juvenile Sting explosions and Corrosion timing are estimates.", NAMES[slot]))
        }
        "lance-of-fury" => (&lance::Lance, 1037, 2, LANCE,
            "Attack Nikador. His Lance follows his turn. War Armor and Conquered timing are estimates.".into()),
        "yabuli" => (&yabuli::Yabuli, 1036, 2, YABULI,
            "Yabuli's second HP bar is twice the first. Remaining HP includes barriers. Non-Elation hits lose 75% against them. Barrier timing is experimental.".into()),
        _ => return Err(format!("Unknown floor 12 encounter {slug}")),
    };

    let mut settings = req.clone();
    if let Some(obj) = settings.as_object_mut() {
        obj.remove("nemesis");
    }
    let mut response = run_stage(&settings, stage)?;
    if req["op"] != "verify" && req["op"] != "diagnose" {
        response["encounter"] = metadata(stage, group, side, boss);
        if let Some(events) = response["events"].as_array_mut() {
            let mut previous_shield = 0.;
            for event in events {
                let shield = event["barrier"].as_f64().unwrap_or_default();
                if previous_shield > shield {
                    event["barrier_damage"] = json!(previous_shield - shield);
                }
                previous_shield = shield;
            }
        }
        end_note(&mut response, note);
    }
    Ok(response)
}

fn metadata(stage: &'static dyn Stage, group: u32, side: u8, boss: EnemyDef) -> Value {
    let boss_hp = if boss.id == YABULI.id {
        vec![boss.hp, boss.hp * skill(503401005).p[5]]
    } else {
        vec![boss.hp; boss.phases as usize]
    };
    let shields = if boss.id == YABULI.id {
        yabuli::capacities().to_vec()
    } else {
        vec![0.; boss_hp.len()]
    };
    let opening_hp = stage.wave(1).iter().map(|e| e.hp).sum::<f64>();
    json!({
        "group": group, "stage_id": stage.id(), "floor": 12, "side": side,
        "title": if stage.id()==30126121 {"Borisin Warhead: Hoolay"} else {boss.name}, "level": stage.level(), "experimental": true,
        "opening_hp": opening_hp, "boss_hp": boss_hp, "barriers": shields,
        "initial_remaining": opening_hp + boss_hp.iter().sum::<f64>() + shields.iter().sum::<f64>(),
        "turbulence": if group == 1037 { "Basic ATK DMG +50%" } else { "+5 Punchline per Ultimate" },
    })
}

/// Encounter summary for a validated external party request.
pub fn encounter_for_party(slug: &str) -> Value {
    let Ok(stage) = stage_for_party(slug, None) else {
        return Value::Null;
    };
    let (group, side, boss) = match slug {
        "hoolay" => (1036, 1, stage.wave(2)[0]),
        "yabuli" => (1036, 2, YABULI),
        "swarm-nightmare" => (1037, 1, SWARM),
        "lance-of-fury" => (1037, 2, LANCE),
        _ => return Value::Null,
    };
    metadata(stage, group, side, boss)
}
