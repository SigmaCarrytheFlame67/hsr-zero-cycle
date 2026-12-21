//! Deterministic, first-cycle Memory of Chaos battle model.
#![recursion_limit = "256"]
mod api;
mod bridge;
pub use bridge::*;
mod clock;
mod damage;
mod globals;
mod hoolay;
mod kits;
mod nova;
mod playback;
mod rebel;
mod report;
mod search;
mod services;
mod stage;
mod unit;
pub use hoolay::Hoolay;
use hsr_common::PyRng;
use serde::{Serialize, Serializer};
use serde_json::{json, Value};
pub use stage::*;
use std::collections::VecDeque;
use unit::*;
pub use unit::{H, MEM, R, T, W};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
enum Kind {
    Wait,
    Ult,
    Basic,
    Skill,
    Assist,
    Support,
}
use Kind::*;
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
struct Action(Kind, i32, i32);
const WAIT: Action = Action(Wait, -1, -1);
impl Kind {
    fn label(self) -> &'static str {
        match self {
            Wait => "wait",
            Ult => "ult",
            Basic => "basic",
            Skill => "skill",
            Assist => "assist",
            Support => "support",
        }
    }
}
impl Action {
    fn parse(raw: &Value) -> Result<Self, String> {
        let (name, a, b): (String, i32, i32) = serde_json::from_value(raw.clone())
            .map_err(|_| "Each MoC action must include its type, actor and target".to_string())?;
        let kind = [Wait, Ult, Basic, Skill, Assist, Support]
            .into_iter()
            .find(|k| k.label() == name)
            .ok_or_else(|| format!("Unknown MoC action {name}"))?;
        Ok(Self(kind, a, b))
    }
}
impl Serialize for Action {
    fn serialize<S: Serializer>(&self, ser: S) -> Result<S::Ok, S::Error> {
        (self.0.label(), self.1, self.2).serialize(ser)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
enum Insert {
    Entry,
    Manual(usize),
    Extra(usize),
    Decimation,
    Verdict,
    Restart,
}
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash, PartialOrd, Ord)]
enum Protocol {
    #[default]
    None,
    Decimation,
    Verdict,
}
impl Protocol {
    fn label(self) -> &'static str {
        match self {
            Self::None => "",
            Self::Decimation => "decimation",
            Self::Verdict => "verdict",
        }
    }
}

#[derive(Clone, Default)]
struct Nova {
    uses: i32,
    semaphore: i32,
    protocol: Protocol,
    dec: i32,
    verdict: i32,
    remaining: i32,
    pending: bool,
    driving: bool,
    continuation: i32,
    source: i32,
    co_drive: bool,
    auto_dec: bool,
    sees: i32,
}
#[derive(Clone, Default)]
struct Welt {
    retribution: [u8; 4],
    life: [u8; 4],
    attacked: [Vec<usize>; 4],
}
#[derive(Clone, Default)]
struct Mem {
    present: bool,
    first: bool,
    charge: f64,
    remainder: f64,
    fraction: f64,
    gauge: f64,
    support: [u8; 13],
    epic: u8,
    deliverer: bool,
    joint: bool,
    prompt: bool,
}
#[derive(Clone, Default)]
struct Ting {
    bene: Option<usize>,
    bene_turns: u8,
    flat: f64,
    haste: u8,
    ult: [u8; 4],
    e1: [u8; 4],
    e2: [bool; 4],
    sacerdos: [u8; 4],
    life: [u8; 4],
    current: Option<usize>,
}

#[derive(Clone, Copy, Default)]
struct Bindings {
    targets: &'static [Option<usize>],
    wolves: &'static [u32],
    instants: &'static [&'static [i32]],
}
#[derive(Clone, Copy)]
struct Config {
    globals: globals::Options,
    units: [Unit; 4],
    e: [u8; 4],
    s: [usize; 4],
    max_traces: bool,
    elite_energy: f64,
    carry_break: bool,
    limbo_stance: bool,
    entry_instant: bool,
    pins: Bindings,
}
impl Default for Config {
    fn default() -> Self {
        Self {
            globals: globals::Options::default(),
            units: CARD,
            e: [0, 4, 6, 6],
            s: [5; 4],
            max_traces: false,
            elite_energy: 15.,
            carry_break: false,
            limbo_stance: false,
            entry_instant: false,
            pins: Bindings::default(),
        }
    }
}
#[derive(Clone, Default)]
struct Log {
    trace: Vec<Value>,
    packets: Vec<Value>,
    gains: Vec<Value>,
    draws: Vec<Value>,
    last_damage: f64,
}

#[derive(Clone)]
pub struct Battle<'host> {
    bridge: bridge::Binding<'host>,
    pub stage: &'static dyn Stage,
    pub custom: [f64; 24],
    pub enemies: Vec<Enemy>,
    pub wave: u8,
    pub phase: u8,
    pub change_bar: bool,
    pub sp: i32,
    pub ally_hp: [f64; 4],
    pub ally_max_hp: [f64; 4],
    pub energy: [f64; 4],
    pub gauge: [f64; 4],
    pub spd: [f64; 4],
    pub stop: String,
    pub rng: PyRng,
    pub av: f64,
    /// Each pair contains distance to the next action and current speed.
    pub event_clocks: [Option<(f64, f64)>; 4],
    pub points: i32,
    config: Config,
    account: globals::Account,
    seed: u64,
    victory: bool,
    record: bool,
    display: Option<Box<PyRng>>,
    log: Log,
    active: Option<usize>,
    extra: bool,
    closing: bool,
    inserts: VecDeque<Insert>,
    zero_tick: u32,
    zero_at: [u32; 4],
    first_av: Option<f64>,
    instant_gauge: f64,
    bloodlust: u8,
    irate: u8,
    moon_entries: u8,
    mem_attacks: u32,
    nova: Nova,
    welt: Welt,
    mem: Mem,
    ting: Ting,
    deaths: VecDeque<usize>,
    dealt: f64,
    hit_seq: Vec<usize>,
    wolves: Vec<u32>,
    instants: Vec<Vec<i32>>,
}

pub use api::{defaults, dispatch, run_stage};
