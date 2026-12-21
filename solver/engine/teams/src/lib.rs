//! In-browser King Pom-Pom and Memory of Chaos simulator for three fixed lineups.
//!
//! Search and replay both drive State::step and State::settle. No rotation,
//! timing, target or seed from a recorded clear is embedded in these teams.
use hsr_common::PyRng;
use serde::Serialize;
use serde_json::{json, Value};
use std::{collections::VecDeque, rc::Rc};

mod arcade;
mod combat;
mod cones;
mod data;
mod moc;
mod nova;
mod pearl;
mod revels;
mod search;
mod stage;
mod summer;
mod turns;
use arcade::Arcade;
use combat::{Hit, Mods};
use data::{Buff, Config, Elem, Team, Unit};
use nova::Nova;
use pearl::Pearl;
use revels::Revels;
pub use search::dispatch;
use stage::{Add, Boss};
use summer::Summer;

const SW: usize = 0;
const YG: usize = 1;
const SPARX: usize = 2;
const PE: usize = 3;
const HIME: usize = 0;
const MARCH: usize = 1;
const TRI: usize = 2;
const TING: usize = 3;
const WAVE: usize = 0;
const ROBIN: usize = 1;
const DAHLIA: usize = 2;
const AHA: usize = 3;
const BIRD: usize = 4;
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
            "sw_exit" | "aha_crit" => 85,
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
    punk: hsr_common::planars::Punklorde,
    gauge: [f64; 4],
    zero_tick: u32,
    zero_at: [u32; 4],
    aha_speed: f64,
    aha_gauge: f64,
    max_hp: [f64; 4],
    hp: [f64; 4],
    shield: [f64; 4],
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
    city: hsr_common::planars::City,
    converging: bool,
    credits: Vec<(usize, usize)>,
    refills_pending: bool,
    q: Inserts,
    active: Option<Turn>,
    suspended: Vec<Turn>,
    normal_owner: usize,
    declined: u8,
    acting: usize,
    arcade: Arcade,
    pearl: Pearl,
    dream: hsr_common::dreamlit::Dreamlit,
    gear: cones::Effects,
    revel: Revels,
    nova: Nova,
    summer: Summer,
    // Only allocated when replaying. Combat logic cannot depend on these.
    events: Option<Vec<Value>>,
    window: String,
    damage: f64,
}

impl State {
    fn new(cfg: Rc<Config>, seed: u64, record: bool) -> Self {
        let sw = cfg.team == Team::SilverWolf;
        let wave = cfg.team == Team::Waveflair;
        let actors = &cfg.actors;
        let moc = cfg
            .stage
            .map(|stage| Box::new(moc::Moc::new(stage, cfg.elite_energy, cfg.firewall)));
        let spd = std::array::from_fn(|i| actors[i].spd + if moc.is_some() { 0. } else { 12. });
        let hp = std::array::from_fn(|i| actors[i].hp + if moc.is_some() { 0. } else { 600. });
        let energy = std::array::from_fn(|i| {
            if sw && i == SW || wave && i == AHA {
                0.
            } else {
                actors[i].max_energy * 0.5
            }
        });
        let gauge = std::array::from_fn(|i| {
            let a = &actors[i];
            let advance = a.planar == 308 && spd[i] >= 120.;
            let mut g = if advance { 6000_f64 } else { 10000. };
            if wave && i == ROBIN {
                if cfg.tech[ROBIN] {
                    g -= 2000.;
                }
                if a.lc == 23063 {
                    g -= 10000. * a.cone[1];
                }
            }
            if cfg.team == Team::Nova && i == MARCH {
                g -= 2500.;
            }
            g.max(0.)
        });
        let mut s = Self {
            punk: hsr_common::planars::Punklorde::new(std::array::from_fn(|i| {
                actors[i].planar == 325
            })),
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
            aha_speed: cfg.aha_base,
            aha_gauge: 10000.,
            max_hp: hp,
            hp,
            shield: [0.; 4],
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
            city: Default::default(),
            converging: false,
            credits: Vec::new(),
            refills_pending: false,
            q: Inserts::default(),
            active: None,
            suspended: Vec::new(),
            normal_owner: NO_ACTOR,
            declined: 0,
            acting: NO_ACTOR,
            arcade: Arcade::default(),
            pearl: Pearl::default(),
            dream: Default::default(),
            gear: Default::default(),
            revel: Revels::default(),
            nova: Nova::default(),
            summer: Summer::default(),
            events: record.then(Vec::new),
            window: String::new(),
            damage: 0.,
            cfg,
        };
        if sw {
            s.setup_revels();
            s.setup_pearl();
            s.setup_arcade();
        } else if wave {
            s.setup_summer();
        } else {
            s.setup_nova();
        }
        s.refresh();
        if s.moc.is_some() {
            s.start_board();
        }
        if s.is_nova() {
            s.nova_entry();
            s.nova_cone_entry();
        }
        if wave {
            s.summer_entry();
        }
        s.refresh();
        s.observe_planars();
        for i in 0..4 {
            if s.u(i).planar == 329 {
                let advance = hsr_common::planars::joy_advance(s.equipment_elation(i));
                if advance > 0. {
                    s.adv(i, advance);
                }
            }
        }
        if sw {
            if s.cfg.tech[YG] {
                s.q.enqueue(Act::new("yg_tech", YG, -1))
            }
            // Equip40 grants fixed Energy once per wave, including entry.
            s.fortune_energy();
            for i in SLOTS {
                s.add_cb(i, 20., false);
            }
            s.add_pl(4, false, false);
            if s.cfg.tech[PE] {
                s.pearl_enter();
            }
            if s.cfg.tech[SPARX] {
                s.sparx_opening();
            }
        } else if wave {
            s.summer_opening();
        } else if s.cfg.tech[HIME] && s.cfg.starter == HIME {
            s.q.enqueue(Act::new("nova_entry", HIME, -1));
        }
        if s.moc.is_none() {
            s.spawn_adds();
        }
        if sw {
            s.arcade_after_entry();
        }
        if wave {
            s.summer_after_entry();
        }
        s.refresh();
        s.event("Stage", "Battle entry", "", false);
        s
    }

    fn sw(&self) -> bool {
        self.cfg.team == Team::SilverWolf
    }
    fn wave(&self) -> bool {
        self.cfg.team == Team::Waveflair
    }
    fn is_nova(&self) -> bool {
        self.cfg.team == Team::Nova
    }
    fn observe_planars(&mut self) {
        let mut pending = self.punk.pending();
        while pending != 0 {
            let i = pending.trailing_zeros() as usize;
            pending &= pending - 1;
            if self.punk.observe(i, self.equipment_elation(i)) {
                self.punk.observe(i, self.equipment_elation(i));
            }
        }
    }

    fn equipment_elation(&self, i: usize) -> f64 {
        if self.is_nova() {
            // No Elation conversion or matching stage grants in the March party.
            self.u(i).elation + if self.u(i).planar == 325 { 0.08 } else { 0. }
        } else {
            self.elation(i)
        }
    }
    fn u(&self, i: usize) -> &Unit {
        &self.cfg.actors[i]
    }
    fn p(&self, i: usize, key: usize, j: usize) -> f64 {
        self.u(i).p(key, j)
    }
    fn eid(&self, i: usize) -> usize {
        self.u(i).eid
    }
    fn done(&self) -> bool {
        self.cleared || self.wiped || self.halted || self.timed_out
    }
    fn adv(&mut self, i: usize, amt: f64) {
        if self.wave()
            && amt > 0.
            && self.acting != NO_ACTOR
            && self.acting != i
            && self.summer.robin.guests[self.acting] > 0
        {
            return;
        }
        let before = self.gauge[i];
        self.gauge[i] = (before - amt).max(0.);
        if before > EPS && self.gauge[i] <= EPS {
            self.zero_tick += 1;
            self.zero_at[i] = self.zero_tick;
        }
    }
    // Only the actual follow-up owner triggers City. Aha's borrowed
    // Emanator damage has no separate OnBeforeAttack.
    fn city_followup(&mut self, i: usize) {
        if self.u(i).planar == 326 {
            self.city.trigger(i, self.normal_owner);
        }
    }
    fn raw_atk(&self, i: usize) -> f64 {
        let bonus = if self.moc.is_none() {
            300.
        } else {
            self.board()
                .map_or(0., |b| self.u(i).base_atk * b.ally_atk_ratio(i))
        };
        self.u(i).atk + bonus + if i == 0 { self.cfg.lushaka } else { 0. }
    }
    fn live_atk(&self, i: usize) -> f64 {
        let x = self.mods(i, None, "panel");
        self.raw_atk(i) + self.u(i).base_atk * x.atk + x.flat_atk
    }
    fn live_def(&self, i: usize) -> f64 {
        let x = self.mods(i, None, "panel");
        let bonus = if self.moc.is_none() {
            240.
        } else {
            self.board()
                .map_or(0., |b| self.u(i).base_def * b.ally_def_ratio(i))
        };
        self.u(i).defense + bonus + self.u(i).base_def * x.def + x.flat_def
    }
    fn refresh(&mut self) {
        let zone = if self.sw() && self.revel.zone > 0 && self.eid(YG) >= 2 {
            self.u(YG).rank(2, 1)
        } else {
            0.
        };
        let old_spd = self.spd;
        let mut hp = [0.; 4];
        for i in SLOTS {
            let u = self.u(i);
            let m = self.mods(i, None, "panel");
            let flat_hp = if self.moc.is_some() { 0. } else { 600. };
            let flat_speed = if self.moc.is_some() { 0. } else { 12. };
            let stage_speed = self.board().map_or(0., |b| b.ally_speed_ratio(i));
            hp[i] = (u.hp + flat_hp + m.hp * u.base_hp + m.flat_hp).max(1.);
            self.spd[i] = (u.spd + flat_speed + (zone + m.spd + stage_speed) * u.base_spd).max(1.);
        }
        for i in SLOTS {
            if hp[i] != self.max_hp[i] {
                self.hp[i] = hp[i].min(self.hp[i] * hp[i] / self.max_hp[i]);
                self.max_hp[i] = hp[i];
            }
        }
        if self.wave() && (self.aha_speed == self.cfg.aha_base || old_spd != self.spd) {
            let (a, b) = (self.spd[WAVE], self.spd[AHA]);
            self.aha_speed = self.cfg.aha_base
                + (a.max(b) * 0.20 + a.min(b) * 0.10)
                + self.summer.avent.aha_bonus;
        }
        if self.sw() {
            let mut sorted = self.spd;
            sorted.sort_unstable_by(|a, b| b.total_cmp(a));
            self.aha_speed = self.cfg.aha_base
                + sorted
                    .iter()
                    .zip([0.20, 0.10, 0.05, 0.025])
                    .map(|(s, w)| s * w)
                    .sum::<f64>();
        }
    }
    fn energy(&mut self, i: usize, base: f64, fixed: f64) {
        if self.sw() && i == SW || self.wave() && i == AHA {
            return;
        }
        let err = self.u(i).err
            + self.board().map_or(0., |b| b.ally_err_bonus(i))
            + if self.sw() && i == YG && self.revel.fortune > 0 {
                self.u(YG).cone[4]
            } else {
                0.
            };
        let gain = base * err + fixed;
        let cap = if self.wave() && i == ROBIN && self.eid(ROBIN) >= 6 && self.summer.robin.fever {
            2. * self.u(i).max_energy
        } else {
            self.u(i).max_energy
        };
        self.energy[i] = (self.energy[i] + gain).clamp(0., cap);
    }
    fn pay_ult(&mut self, i: usize) {
        self.energy[i] = 0.;
        self.energy(i, 5., 0.);
    }
    fn spend(&mut self, i: usize, delta: i32, virtual_sp: bool) {
        if delta == 0 {
            return;
        }
        let before = self.sp;
        if !virtual_sp {
            self.sp = (self.sp + delta).clamp(0, self.cfg.sp_cap);
        }
        if self.sw() {
            let spent = if virtual_sp { delta } else { self.sp - before };
            self.flowery_sp(i, spent);
            self.arcade_sp(i, spent);
        }
    }
    fn add_pl(&mut self, n: i32, temp: bool, charge: bool) {
        if n <= 0 {
            return;
        }
        self.points += n;
        self.pl_total += n;
        if charge {
            self.charge(n, false)
        }
        if self.wave() {
            self.aha_check();
        }
        if temp {
            self.revel.temp_pl += n;
        }
        if self.sw() {
            self.mmr(n);
        }
    }
    fn pl(&mut self, n: i32) {
        self.add_pl(n, false, true)
    }
    fn follow_on(&mut self, a: Act) {
        if self.q.after.is_empty() {
            self.q.eligible = SLOTS
                .filter(|&i| self.ult_ready(i))
                .fold(0u8, |m, i| m | (1 << i));
        }
        self.q.after.push(a);
    }
    fn charge(&mut self, n: i32, at_end: bool) {
        if self.moc.is_some() {
            return;
        }
        self.pommy += n;
        if self.pommy >= 80 && !self.pending_pommy {
            self.pending_pommy = true;
            if at_end {
                self.follow_on(POMMY)
            } else {
                self.q.enqueue(POMMY)
            }
        }
    }

    fn label(&self, t: i32) -> String {
        if t <= -10 && self.moc.is_some() {
            return self.board_label((-10 - t) as usize);
        }
        match t {
            -10 => "King Pom-Pom".into(),
            11 => "Summer Songbirds".into(),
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
        let name = self.u(i).name.clone();
        let label = self.label(target);
        self.event(&name, action, &label, input);
    }
    fn event(&mut self, actor: &str, action: &str, target: &str, input: bool) {
        if self.events.is_none() {
            return;
        }
        let mut e = json!({"av":self.av,"wave":self.phase,"actor":actor,"action":action,
             "input":input,"sp":self.sp,"hp":self.boss.hp,"energy":self.energy,
             "toughness":self.boss.tough,"punchline":self.points,"pommy":self.pommy,
             "party_hp":self.hp});
        if !target.is_empty() {
            e["target"] = json!(target);
        }
        if self.sw() {
            e["cb"] = json!(SLOTS.map(|i| self.cb(i)).collect::<Vec<_>>());
            e["mmr"] = json!(self.arcade.mmr);
        } else if self.wave() {
            e["wishpower"] = json!(self.summer.aha.wish);
            e["fervor"] = json!(self.summer.avent.fervor);
            e["vibes"] = json!(self.summer.robin.vibes);
            e["cb"] = json!(SLOTS.map(|i| self.cb(i)).collect::<Vec<_>>());
        } else {
            e["assist"] = json!(self.nova.charge);
            e["march"] = json!(self.nova.march);
        }
        if input && !self.window.is_empty() {
            e["timing"] = json!(self.window);
        }
        if self.damage > 0. {
            e["damage"] = json!(self.damage);
        }
        if self.moc.is_some() {
            self.board_event(&mut e);
        }
        self.damage = 0.;
        self.events.as_mut().unwrap().push(e);
    }
}

fn code(t: usize) -> i32 {
    -10 - t as i32
}
