//! Slot-independent combat host. Every command uses the same battle state
//! regardless of party order. The UI and planner share the replay code.
use hsr_common::PyRng;
use serde::Serialize;
use serde_json::{json, Value};
use std::{collections::VecDeque, rc::Rc};
mod abi;
mod combat;
mod data;
mod kits;
mod moc;
mod relics;
mod search;
mod stage;
mod summons;
mod turns;
pub use abi::run;
use combat::{Debuff, Hit, Mods, Query};
use data::{Buff, Config, Elem, Unit};
use kits::{Event, KitState, Role};
pub use search::dispatch;
use stage::{Add, Boss};
use summons::{Summon, SummonId};
const KING: usize = 0;
const NO_ACTOR: usize = usize::MAX;
const SLOTS: std::ops::Range<usize> = 0..4;
const EPS: f64 = 1e-9;

/// Compact replay codes match the Python engine. Nonnegative targets are
/// ally slots or kit arguments. Enemy -10 is King, -11-j is Ranger j.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
struct Act(&'static str, i32, i32);
impl Serialize for Act {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        (self.0, self.1, self.2).serialize(serializer)
    }
}
const WAIT: Act = Act("wait", -1, -1);
const POMMY: Act = Act("pommy", -1, -1);
impl Act {
    fn new(k: &'static str, i: usize, t: i32) -> Self {
        Self(k, i as i32, t)
    }
    fn slot(self) -> usize {
        self.1 as usize
    }
    fn priority(self) -> u8 {
        match self.0 {
            "field" => 62,
            _ => 95,
        }
    }
}

/// `after` is an end-of-animation callback. Action inputs accepted in that
/// window join already committed actions ahead of the outstanding callback.
/// Abilities have a separate queue with stable priority.
#[derive(Clone, Default, Debug)]
struct Inserts {
    abilities: Vec<Act>,
    actions: VecDeque<Act>,
    after: Vec<Act>,
    eligible: u8,
}
impl Inserts {
    fn request(&mut self, act: Act) {
        let pos = self
            .abilities
            .partition_point(|a| a.priority() <= act.priority());
        self.abilities.insert(pos, act);
    }
    fn enqueue(&mut self, act: Act) {
        if self.after.is_empty() {
            self.actions.push_back(act)
        } else {
            self.after.push(act)
        }
    }
    fn can_buffer(&self, i: usize) -> bool {
        self.eligible & (1 << i) != 0 && !self.actions.iter().any(|a| a.0 == "ult" && a.slot() == i)
    }
    fn close(&mut self) {
        self.actions.extend(self.after.drain(..));
        self.eligible = 0;
    }
}

#[derive(Debug, Clone, Copy)]
struct Turn {
    i: usize,
    extra: bool,
    kind: &'static str,
}

#[derive(Clone)]
struct State {
    cfg: Rc<Config>,
    moc: Option<Box<moc::Moc>>,
    rng: PyRng,
    av: f64,
    phase: u8,
    phase_change: Option<f64>,
    opening: u8,
    boss: Boss,
    adds: Vec<Add>,
    cleared: bool,
    wiped: bool,
    halted: bool,
    timed_out: bool,
    spd: [f64; 4],
    gauge: [f64; 4],
    zero_tick: u32,
    zero_at: [u32; 4],
    max_hp: [f64; 4],
    hp: [f64; 4],
    shield: [f64; 4],
    summons: Vec<Summon>,
    energy: [f64; 4],
    moon: [Option<(bool, f64)>; 4],
    moon_ready: bool,
    moon_group: bool,
    hit_index: usize,
    first_hit: Option<usize>,
    targets: Vec<usize>,
    sp: i32,
    points: i32,
    pl_total: i32,
    pommy: i32,
    pending_pommy: bool,
    bliss: [bool; 4],
    converging: bool,
    credits: Vec<(usize, usize)>,
    refills_pending: bool,
    q: Inserts,
    active: Option<Turn>,
    suspended: Vec<Turn>,
    normal_owner: usize,
    declined: u8,
    acting: usize,
    kits: [KitState; 4],
    gear: relics::Relics,
    clocks: [usize; 4],
    sp_cap: i32,
    debuffs: Vec<[u16; Debuff::COUNT]>,
    mirage_seen: [u32; 4],
    repeating: bool,
    next_segment: Option<&'static str>,
    depth: u8,
    // Tracing lives only on independently replayed states.
    events: Option<Vec<Value>>,
    window: String,
    damage: f64,
    #[cfg(feature = "parity")]
    packets: Vec<Value>,
}

impl State {
    fn new(cfg: Rc<Config>, seed: u64, record: bool) -> Self {
        let actors = &cfg.actors;
        let kits = std::array::from_fn(|i| actors[i].role.new_state());
        let moc = cfg.moc.map(moc::Moc::new);
        let spd = std::array::from_fn(|i| actors[i].spd + if moc.is_some() { 0. } else { 12. });
        let gauge = std::array::from_fn(|i| {
            if actors[i].planar == 308 && spd[i] >= 120. {
                6000.
            } else {
                10000.
            }
        });
        let hp = std::array::from_fn(|i| actors[i].hp + if moc.is_some() { 0. } else { 600. });
        let energy = std::array::from_fn(|i| actors[i].energy_cap * 0.5);
        let mut s = Self {
            rng: PyRng::new(seed),
            av: 0.,
            phase: 1,
            phase_change: None,
            opening: u8::from(moc.is_none()),
            moc,
            boss: Boss::new(1, false),
            adds: Vec::new(),
            cleared: false,
            wiped: false,
            halted: false,
            timed_out: false,
            spd,
            gauge,
            zero_tick: 0,
            zero_at: [0; 4],
            max_hp: hp,
            hp,
            shield: [0.; 4],
            summons: Vec::new(),
            energy,
            moon: [None; 4],
            moon_ready: cfg.castorice,
            moon_group: false,
            hit_index: 0,
            first_hit: None,
            targets: Vec::new(),
            sp: 3,
            points: 0,
            pl_total: 0,
            pommy: 0,
            pending_pommy: false,
            bliss: [false; 4],
            converging: false,
            credits: Vec::new(),
            refills_pending: false,
            q: Inserts::default(),
            active: None,
            suspended: Vec::new(),
            normal_owner: NO_ACTOR,
            declined: 0,
            acting: NO_ACTOR,
            kits,
            gear: relics::Relics::default(),
            clocks: [NO_ACTOR; 4],
            sp_cap: 5,
            debuffs: vec![[0; Debuff::COUNT]; 5],
            mirage_seen: [0; 4],
            repeating: false,
            next_segment: None,
            depth: 0,
            events: record.then(Vec::new),
            window: String::new(),
            damage: 0.,
            cfg,
            #[cfg(feature = "parity")]
            packets: Vec::new(),
        };
        if s.moc.is_some() {
            s.start_board();
        }
        for i in SLOTS {
            s.role(i).setup(&mut s, i);
        }
        s.refresh();
        s.gear_entry();
        if s.moc.is_some() {
            s.moc_entry();
        } else {
            for i in SLOTS {
                s.role(i).entry(&mut s, i);
            }
        }
        s.refresh();
        if s.moc.is_none() {
            s.spawn_adds();
            s.sync_umbra();
        }
        for i in SLOTS {
            let lc = s.u(i).cone;
            if lc.start_energy > 0. {
                s.energy(i, lc.start_energy, 0.);
            }
            if lc.team_start_energy > 0. {
                for j in SLOTS {
                    s.energy(j, lc.team_start_energy, 0.);
                }
            }
        }
        for i in SLOTS {
            s.role(i).after_entry(&mut s, i);
        }
        s.refresh();
        s.event("Stage", "Battle entry", "", false);
        if s.moc.is_some() {
            s.finish_action();
        }
        s
    }

    fn u(&self, i: usize) -> &Unit {
        &self.cfg.actors[i]
    }
    fn role(&self, i: usize) -> Role {
        self.u(i).role
    }
    fn find(&self, role: Role) -> Option<usize> {
        (0..4).find(|&i| self.role(i) == role)
    }
    fn p(&self, i: usize, id: usize, k: usize) -> f64 {
        self.u(i).p(id, k)
    }
    fn eid(&self, i: usize) -> usize {
        self.u(i).eid
    }
    fn done(&self) -> bool {
        self.cleared || self.wiped || self.halted || self.timed_out
    }
    fn adv(&mut self, i: usize, amount: f64) {
        let before = self.gauge[i];
        self.gauge[i] = (before - amount).max(0.);
        if before > EPS && self.gauge[i] <= EPS {
            self.zero_tick += 1;
            self.zero_at[i] = self.zero_tick;
        }
    }
    fn refresh(&mut self) {
        let mut new_hp = [0.; 4];
        let mut spd = [0.; 4];
        for i in SLOTS {
            let u = self.u(i);
            let m = self.mods(Query::panel(i));
            new_hp[i] = (u.hp + self.stage_hp_bonus() + m.hp * u.base_hp + m.flat_hp).max(1.);
            spd[i] = (u.spd + self.stage_spd_bonus() + m.spd * u.base_spd + m.flat_spd).max(1.);
        }
        for i in SLOTS {
            if new_hp[i] != self.max_hp[i] {
                self.hp[i] = new_hp[i].min(self.hp[i] * new_hp[i] / self.max_hp[i]);
            }
        }
        self.max_hp = new_hp;
        self.spd = spd;
    }
    fn spend(&mut self, i: usize, delta: i32, virtual_sp: bool) -> i32 {
        if self.repeating || delta == 0 {
            return 0;
        }
        let mut actual = delta;
        if !virtual_sp {
            let mut change = delta;
            self.emit(Event::BeforeSp {
                actor: i,
                delta: &mut change,
            });
            let old = self.sp;
            self.sp = (old + change).clamp(0, self.sp_cap);
            actual = self.sp - old;
        }
        self.emit(Event::Sp {
            actor: i,
            delta: actual,
            attempted: delta,
            virtual_sp,
        });
        actual
    }
    fn energy(&mut self, i: usize, base: f64, fixed: f64) {
        let extra = self.board().map_or(0., |b| b.ally_err_bonus(i));
        self.with_err(i, base, fixed, extra);
    }
    fn with_err(&mut self, i: usize, base: f64, fixed: f64, extra: f64) {
        if self.repeating || !self.role(i).accepts_energy() {
            return;
        }
        let prev = self.energy[i];
        let gain = base * (self.u(i).err + self.mods(Query::panel(i)).energy_regen + extra) + fixed;
        self.energy[i] = (prev + gain).clamp(0., self.u(i).energy_cap);
        if gain > 0. {
            self.log_energy(i, base, fixed, self.energy[i] - prev);
            self.emit(Event::Energy {
                actor: i,
                amount: self.energy[i] - prev,
                attempted: gain,
            });
        }
    }
    fn pay_ult(&mut self, i: usize) {
        self.energy[i] = 0.;
        self.energy(i, 5., 0.);
    }
    fn pl(&mut self, n: i32) {
        if n <= 0 {
            return;
        }
        self.points += n;
        self.pl_total += n;
        self.emit(Event::Punchline(n));
        if self.moc.is_none() {
            self.charge(n, false);
        }
    }
    fn charge(&mut self, n: i32, at_end: bool) {
        self.pommy += n;
        if self.pommy >= 80 && !self.pending_pommy {
            self.pending_pommy = true;
            if at_end {
                if self.q.after.is_empty() {
                    self.q.eligible = SLOTS
                        .filter(|&i| self.ult_ready(i))
                        .fold(0u8, |m, i| m | (1 << i));
                }
                self.q.after.push(POMMY);
            } else {
                self.q.enqueue(POMMY);
            }
        }
    }
    fn label(&self, t: i32) -> String {
        if t <= -1000 {
            return self.packed_label(t);
        }
        if t <= -10 && self.moc.is_some() {
            return self.moc_label((-10 - t) as usize);
        }
        match t {
            -10 => "King Pom-Pom".into(),
            -14..=-11 => self
                .adds
                .get((-11 - t) as usize)
                .map(|a| format!("{} Daybreak", a.elem.name()))
                .unwrap_or_default(),
            0..=3 => self.u(t as usize).name.clone(),
            _ => String::new(),
        }
    }
    fn actor_event(&mut self, i: usize, action: &str, target: i32, input: bool) {
        if self.events.is_none() {
            return;
        }
        self.event(&self.u(i).name.clone(), action, &self.label(target), input);
    }
    fn event(&mut self, actor: &str, action: &str, target: &str, input: bool) {
        if self.events.is_none() {
            return;
        }
        let mut e = json!({"av":self.av,"wave":self.phase,"actor":actor,"action":action,"input":input,
            "target":target,"sp":self.sp,"energy":self.energy,"hp":self.boss.hp,"party_hp":self.hp,
            "toughness":self.boss.tough,"punchline":self.points,"pommy":self.pommy});
        if !self.summons.is_empty() || self.shield.iter().any(|&v| v > 0.) {
            e["party_shield"] = json!(self.shield);
        }
        if input {
            if !self.window.is_empty() {
                e["timing"] = json!(self.window);
            }
            e["resources"] = json!(SLOTS
                .map(|i| self.role(i).counters(self, i))
                .collect::<Vec<_>>());
        }
        if self.moc.is_some() {
            self.moc_event(&mut e);
        }
        if self.damage > 0. {
            e["damage"] = json!(self.damage);
        }
        self.damage = 0.;
        self.events.as_mut().unwrap().push(e);
    }
}
fn code(t: usize) -> i32 {
    -10 - t as i32
}

#[cfg(test)]
mod tests;
