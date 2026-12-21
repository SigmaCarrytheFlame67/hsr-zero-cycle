//! Four Elation characters with a shared queue for Apocalyptic Shadow IV
//! and Memory of Chaos 12. The selected encounter owns enemy mechanics.
//! The search operates on a compact, cloneable battle state. The event log
//! is constructed only when a path is re-run, never copied across the beam.
use hsr_common::PyRng;
use serde_json::{json, Value};
use std::collections::VecDeque;
mod actions;
mod audit;
mod combat;
mod config;
mod encounter;
mod inspection;
mod moc;
mod resources;
mod rolls;
mod search;
mod timeline;
mod turns;
use config::*;
pub use search::dispatch;

const E: usize = 0;
const Y: usize = 1;
const A: usize = 2;
const P: usize = 3;
const NONE: usize = 4;
const NAMES: [&str; 5] = [
    "Evanescia",
    "Yao Guang",
    "Aeon ★ Aha",
    "Pearl",
    "Aha Instant",
];
const ALL: [usize; 4] = [E, Y, A, P];
const BOSS: &str = "King Pom-Pom";
const ADD_NAMES: [&str; 4] = [
    "Physical Daybreak",
    "Imaginary Daybreak",
    "Quantum Daybreak",
    "Fire Daybreak",
];
const ELEMENT: [usize; 4] = [0, 0, 2, 4];
const BOSS_SPD: f64 = 175.4;
const BOSS_ATK: f64 = 18. * 36.821384;

// Neumaier compensation keeps CB and threshold tests consistent with
// Python 3.12 sum() even after many fractional ERR and shield credits.
fn sum(values: impl IntoIterator<Item = f64>) -> f64 {
    let (mut acc, mut lo) = (0.0_f64, 0.);
    for v in values {
        let t = acc + v;
        lo += if acc.abs() >= v.abs() {
            (acc - t) + v
        } else {
            (v - t) + acc
        };
        acc = t;
    }
    acc + lo
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Kind {
    Wait,
    Ult,
    Basic,
    Skill,
    Eba,
}
use Kind::*;
impl Kind {
    fn id(self) -> &'static str {
        match self {
            Wait => "wait",
            Ult => "ult",
            Basic => "basic",
            Skill => "skill",
            Eba => "eba",
        }
    }
    fn label(self) -> &'static str {
        match self {
            Wait => "Pass",
            Ult => "Ultimate",
            Basic => "Basic",
            Skill => "Skill",
            Eba => "Enhanced Basic",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
struct Move(Kind, usize, i32);
const PASS: Move = Move(Wait, NONE, -1);
impl Move {
    fn value(self) -> Value {
        json!([
            self.0.id(),
            if self.1 == NONE { -1 } else { self.1 as i32 },
            self.2
        ])
    }
    fn parse(v: &Value, moc: bool) -> Result<Self, String> {
        let (kind, i, arg): (String, i32, i32) =
            serde_json::from_value(v.clone()).map_err(|_| "Expected [action, slot, target]")?;
        if kind == "wait" && i == -1 && arg == -1 {
            return Ok(PASS);
        }
        let m = match kind.as_str() {
            "ult" => Ult,
            "basic" => Basic,
            "skill" => Skill,
            "eba" => Eba,
            _ => return Err("Unknown action".into()),
        };
        let lowest = if moc { -1033 } else { -14 };
        if !(0..4).contains(&i) || !(lowest..=3).contains(&arg) {
            return Err("Invalid action slot or target".into());
        }
        Ok(Self(m, i as usize, arg))
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Ability {
    Field(usize),
    Crit,
    Fox,
    Emanator,
}
impl Ability {
    fn priority(self) -> u8 {
        match self {
            Self::Field(_) => 62,
            Self::Crit => 85,
            _ => 95,
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Insert {
    Technique,
    Instant(usize, i32),
    E1,
    Pommy,
    Extra(usize),
    Buffered(Move),
}
impl Insert {
    fn label(self) -> &'static str {
        match self {
            Self::Technique => "Yao Guang’s technique",
            Self::Instant(..) => "Aha Instant",
            Self::E1 => "Evanescia’s E1",
            Self::Pommy => "Alloy Pommy",
            Self::Extra(_) => "Pearl’s extra turn",
            Self::Buffered(_) => "queued Ultimate",
        }
    }
}
#[derive(Default, Clone)]
struct Queue {
    abilities: Vec<Ability>,
    actions: VecDeque<Insert>,
    after: Vec<Insert>,
    eligible: u8,
}
impl Queue {
    fn request(&mut self, a: Ability) {
        let pos = self
            .abilities
            .partition_point(|&b| b.priority() <= a.priority());
        self.abilities.insert(pos, a);
    }
    fn enqueue(&mut self, a: Insert) {
        if self.after.is_empty() {
            self.actions.push_back(a)
        } else {
            self.after.push(a)
        }
    }
    fn close(&mut self) {
        self.actions.extend(self.after.drain(..));
        self.eligible = 0;
    }
    fn iter(&self) -> impl Iterator<Item = &Insert> {
        self.actions.iter().chain(&self.after)
    }
}

#[derive(Clone, Copy, Default)]
struct Add {
    element: usize,
    max: f64,
    hp: f64,
    field: bool,
    tally: u8,
    exposed: bool,
    dead: bool,
    gauge: f64,
    corrupted: bool,
    second: bool,
    refill: bool,
    debt: f64,
    suppressed: f64,
}

#[derive(Default, Clone)]
struct Recorder {
    events: Vec<Value>,
    states: Vec<Value>,
    packets: Vec<Value>,
    detail: Value,
    details: Vec<Value>,
    extra: Value,
    trace: bool,
    window: String,
    before: f64,
    next_input: usize,
}
#[derive(Clone)]
struct Sim<'a> {
    c: &'a Config,
    rng: PyRng,
    rec: Option<Box<Recorder>>,
    rolls: Option<Box<rolls::Tracker>>,
    moc: Option<Box<moc::Moc>>,
    av: f64,
    done: bool,
    cleared: bool,
    wiped: bool,
    damage: f64,
    phase: usize,
    opening: u8,
    hp: f64,
    tough: f64,
    stacks: i32,
    steam: bool,
    broken: bool,
    inherited: bool,
    duty: bool,
    duty_used: bool,
    debt: f64,
    adds: Vec<Add>,
    kill: Vec<usize>,
    pommy: i32,
    pommy_pending: bool,
    hit_seq: Vec<usize>,
    sp: i32,
    pl: i32,
    total_pl: i32,
    temp_pl: i32,
    energy: [f64; 4],
    health: [f64; 4],
    bliss: [bool; 4],
    punk: hsr_common::planars::Punklorde,
    gauge: [f64; 4],
    zero_at: [u32; 4],
    zero_tick: u32,
    boss_gauge: f64,
    instant_gauge: f64,
    active: usize,
    extra: bool,
    normal: usize,
    suspended: Vec<(usize, bool)>,
    declined: u8,
    q: Queue,
    layers: [Vec<(f64, i32)>; 4],
    temp_unit: usize,
    temp_cb: f64,
    echo: usize,
    fox: f64,
    party: f64,
    boost: bool,
    overflow: f64,
    ult_count: usize,
    fox_vuln: i32,
    zone: i32,
    respen: [i32; 4],
    woe: i32,
    diviner: bool,
    yao_instant: bool,
    wish: i32,
    heal_used: bool,
    threshold: bool,
    aha_cd: [i32; 4],
    ascend: i32,
    emanator: usize,
    first_ult: bool,
    echo_cd: i32,
    cone_ignore: f64,
    instant_damage: Option<f64>,
    pearl_cb: f64,
    turn_cb: f64,
    learn: i32,
    archetype: usize,
    firewall: usize,
    pearl_proc: [bool; 4],
    saves: usize,
    retained: (f64, f64),
    dream: hsr_common::dreamlit::Dreamlit,
    ink: [i32; 5],
    fortune: i32,
    mushy: hsr_common::mushy::KingMushy,
    flowers: i32,
    flower_vuln: f64,
    city: hsr_common::planars::City,
    converging: bool,
    revive: [i8; 4],
    revive_used: bool,
    revive_group: bool,
}
impl<'a> Sim<'a> {
    fn new(c: &'a Config, seed: u64, record: bool, trace: bool) -> Self {
        Self::with_rolls(c, seed, record, trace, None)
    }
    fn with_rolls(
        c: &'a Config,
        seed: u64,
        record: bool,
        trace: bool,
        tracking: Option<rolls::Tracker>,
    ) -> Self {
        let u = c.u;
        let fortune = if c.fortune != NONE {
            u[c.fortune].cone.values[3] as i32
        } else {
            0
        };
        let mut s = Self {
            c,
            punk: hsr_common::planars::Punklorde::new(std::array::from_fn(|i| u[i].planar == 325)),
            rng: PyRng::new(seed),
            rolls: tracking.map(Box::new),
            rec: record.then(|| {
                Box::new(Recorder {
                    trace,
                    window: "Battle entry".into(),
                    ..Default::default()
                })
            }),
            moc: c
                .stage
                .map(|stage| Box::new(moc::Moc::new(stage, c.elite_energy, c.global_sw))),
            av: 0.,
            done: false,
            cleared: false,
            wiped: false,
            damage: 0.,
            phase: 1,
            opening: 1,
            hp: c.data.boss[0] * (1. - c.floor),
            tough: c.data.toughness[0],
            stacks: 0,
            steam: false,
            broken: false,
            inherited: false,
            duty: false,
            duty_used: false,
            debt: c.floor,
            adds: vec![],
            kill: vec![],
            pommy: 0,
            pommy_pending: false,
            hit_seq: vec![],
            sp: 3,
            pl: 0,
            total_pl: 0,
            temp_pl: 0,
            energy: ALL.map(|i| if i == A { 0. } else { u[i].max_en * 0.5 }),
            health: u.map(|x| x.hp),
            bliss: [false; 4],
            gauge: u.map(|x| {
                if x.planar == 308 && x.panel_spd + c.king(12.) >= 120. {
                    6000.
                } else {
                    10000.
                }
            }),
            zero_at: [0; 4],
            zero_tick: 0,
            boss_gauge: 10000.,
            instant_gauge: 10000.,
            active: NONE,
            extra: false,
            normal: NONE,
            suspended: vec![],
            declined: 0,
            q: Queue::default(),
            layers: Default::default(),
            temp_unit: NONE,
            temp_cb: 0.,
            echo: NONE,
            fox: 0.,
            party: 0.,
            boost: false,
            overflow: 0.,
            ult_count: 0,
            fox_vuln: 0,
            zone: 0,
            respen: [0; 4],
            woe: 0,
            diviner: false,
            yao_instant: false,
            wish: if u[A].e >= 1 {
                u[A].rank[1][0] as i32
            } else {
                0
            },
            heal_used: false,
            threshold: false,
            aha_cd: [0; 4],
            ascend: 0,
            emanator: NONE,
            first_ult: true,
            echo_cd: 0,
            cone_ignore: 0.,
            instant_damage: None,
            pearl_cb: 0.,
            turn_cb: 0.,
            learn: 0,
            archetype: NONE,
            firewall: NONE,
            pearl_proc: [false; 4],
            saves: if u[P].e >= 1 {
                u[P].rank[1][4] as usize
            } else {
                0
            },
            retained: (0., 0.),
            dream: Default::default(),
            ink: [0; 5],
            fortune,
            mushy: Default::default(),
            flowers: 0,
            flower_vuln: 0.,
            city: Default::default(),
            converging: false,
            revive: [-1; 4],
            revive_used: false,
            revive_group: false,
        };
        if s.moc.is_some() {
            s.start_board()
        }
        s.observe_planars();
        for i in 0..4 {
            if s.unit(i).planar == 329 {
                let advance = hsr_common::planars::joy_advance(s.elation(i));
                if advance > 0. {
                    s.advance(i, advance);
                }
            }
        }
        s.enter();
        s.settle();
        s
    }
    fn observe_planars(&mut self) {
        let mut pending = self.punk.pending();
        while pending != 0 {
            let i = pending.trailing_zeros() as usize;
            pending &= pending - 1;
            if self.punk.observe(i, self.elation(i)) {
                self.punk.observe(i, self.elation(i));
            }
        }
    }

    fn unit(&self, i: usize) -> Unit {
        self.c.u[i]
    }
    fn add_name(&self, id: usize) -> &'static str {
        if let Some(b) = self.board() {
            return b.enemies()[id].data.name;
        }
        if id == 0 {
            BOSS
        } else {
            ADD_NAMES[self.adds[id - 1].element]
        }
    }
    fn packet_target(&self, id: usize) -> &'static str {
        if self.moc.is_some() {
            self.add_name(id)
        } else if id == 0 {
            "King"
        } else {
            self.add_name(id).split_once(' ').unwrap().0
        }
    }
    fn alive(&self, id: usize) -> bool {
        if let Some(b) = self.board() {
            return b.targetable(id);
        }
        if id == 0 {
            self.hp > 0.
        } else {
            !self.adds[id - 1].dead
        }
    }
    fn live(&self) -> Vec<usize> {
        if let Some(b) = self.board() {
            return b.live_targets();
        }
        (0..=self.adds.len()).filter(|&i| self.alive(i)).collect()
    }
    fn max_hp(&self) -> f64 {
        self.c.data.boss[self.phase - 1]
    }
    fn max_tough(&self) -> f64 {
        self.c.data.toughness[self.phase - 1]
    }
    fn ready(&self, i: usize) -> bool {
        !self.cleared
            && !self.wiped
            && match i {
                A => self.wish >= 8,
                E => self.energy[E] >= 240. - 1e-6,
                _ => self.energy[i] >= self.unit(i).max_en - 1e-6,
            }
    }
    fn ready_mask(&self) -> u8 {
        ALL.into_iter()
            .fold(0, |m, i| m | ((self.ready(i) as u8) << i))
    }
    fn follow_on(&mut self, a: Insert) {
        if self.q.after.is_empty() {
            self.q.eligible = self.ready_mask()
        }
        self.q.after.push(a)
    }
    fn resolve(&mut self) {
        if self.moc.as_ref().is_some_and(|m| m.crit_retry) && self.can_act(A) {
            self.moc.as_mut().unwrap().crit_retry = false;
            if !self.threshold && !self.q.abilities.contains(&Ability::Crit) {
                self.q.request(Ability::Crit)
            }
        }
        if self.fox >= 240.
            && !self.cleared
            && self.can_act(E)
            && !self.q.abilities.contains(&Ability::Fox)
        {
            self.q.request(Ability::Fox);
        }
    }
}
