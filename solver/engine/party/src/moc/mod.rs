//! Shared Floor 12 encounter adapter for the slot-independent party.
//! The board owns enemy formation, phases, scripted actions and clocks.
//! Player actions, listeners, turn order and RNG all belong to State.
use super::*;
use data::parse;
use hsr_stages::{
    encounter_for_party, stage_for_party, BoardOutcome, BoardTurn, Element, HitPacket, IncomingHit,
    PartyHost, PartyView, Stage, StageBoard,
};

mod clock;
mod hits;
mod host;
mod report;
#[cfg(test)]
mod tests;

#[derive(Clone, Copy)]
pub(super) struct Options {
    pub stage: &'static dyn Stage,
    pub elite_energy: f64,
    pub firewall: bool,
    pub trace: bool,
    pub aha_speed: f64,
    pub slug: &'static str,
    pub nemesis: Option<usize>,
    pub boss_budget: f64,
}
impl Options {
    pub(super) fn read(req: &Value, first: &Value) -> Result<Option<Self>, String> {
        let Some(stage) = req.get("stage") else {
            return Ok(None);
        };
        if stage == "pompom" {
            return Ok(None);
        }
        let slug = ["hoolay", "yabuli", "swarm-nightmare", "lance-of-fury"]
            .into_iter()
            .find(|&v| stage == v)
            .ok_or("Unknown floor 12 encounter")?;
        let nemesis: Option<usize> = parse(req, "nemesis", None)?;
        let stage = stage_for_party(slug, nemesis)?;
        let encounter = encounter_for_party(slug);
        let boss_budget = encounter["initial_remaining"].as_f64().unwrap()
            - encounter["opening_hp"].as_f64().unwrap();
        let elite: u32 = parse(req, "elite_energy", 15)?;
        if !matches!(elite, 10 | 15) {
            return Err("Elite defeat Energy must be 10 or 15".into());
        }
        let owned = |key| parse(req, key, parse(first, key, false)?);
        let base: u32 = parse(
            req,
            "global_aha_base_spd",
            parse(first, "global_aha_base_spd", 94)?,
        )?;
        if !matches!(base, 94 | 106 | 108 | 110 | 112 | 114) {
            return Err("Invalid off-team Aha SPD".into());
        }
        Ok(Some(Self {
            stage,
            slug,
            nemesis,
            boss_budget,
            elite_energy: f64::from(elite),
            firewall: owned("global_sw")?,
            trace: parse(req, "trace", false)?,
            aha_speed: if owned("global_aha")? {
                f64::from(base)
            } else {
                80.
            },
        }))
    }
}

#[derive(Clone)]
pub(super) struct Moc {
    pub(super) board: Option<Box<StageBoard>>,
    active_foe: usize,
    instant_gauge: f64,
    guard: hsr_common::firewall::Firewall,
    notes: Vec<String>,
    gains: Vec<Value>,
    hits: Vec<Value>,
    deaths: Vec<(usize, usize)>,
    absorbed: f64,
    selected: Option<(usize, String)>,
    pub stop: String,
}
impl Moc {
    pub fn new(config: Options) -> Box<Self> {
        Box::new(Self {
            board: Some(Box::new(StageBoard::new(config.stage, config.elite_energy))),
            active_foe: NO_ACTOR,
            instant_gauge: 10000.,
            guard: hsr_common::firewall::Firewall::new(config.firewall),
            notes: vec![],
            gains: vec![],
            hits: vec![],
            deaths: vec![],
            absorbed: 0.,
            selected: None,
            stop: String::new(),
        })
    }
}

impl State {
    pub(super) fn board(&self) -> Option<&StageBoard> {
        self.moc.as_ref()?.board.as_deref()
    }
    pub(super) fn on_board<R>(&mut self, f: impl FnOnce(&mut BoardTurn<'_, '_>) -> R) -> R {
        let mut b = self
            .moc
            .as_mut()
            .unwrap()
            .board
            .take()
            .expect("outside host callback");
        let start = self.events.as_ref().map_or(0, Vec::len);
        let result = b.with_host(self, f);
        self.moc.as_mut().unwrap().board = Some(b);
        self.finish_event_snapshots(start);
        // Defeat rewards are credited inside the board callback. Observers
        // can now safely inspect the target, gain bonus Energy or queue turns.
        for (actor, target) in std::mem::take(&mut self.moc.as_mut().unwrap().deaths) {
            self.emit(Event::Kill { actor, target });
        }
        result
    }
    pub(super) fn start_board(&mut self) {
        let mut b = self.moc.as_mut().unwrap().board.take().unwrap();
        let start = self.events.as_ref().map_or(0, Vec::len);
        b.start(self);
        self.moc.as_mut().unwrap().board = Some(b);
        self.finish_event_snapshots(start);
        self.on_board(|t| t.resolve_due_clocks());
        self.debuffs.clear();
        self.sync_board();
    }
    pub(super) fn moc_entry(&mut self) {
        // Personal buffs and resource grants precede the one offensive
        // starter. Triggering every character's attack is illegal in MoC.
        let starter = self.cfg.starter;
        for i in SLOTS {
            if i != starter {
                self.role(i).entry(self, i);
            }
        }
        self.refresh();
        self.role(starter).entry(self, starter);
    }
    pub(super) fn moc_wave_start(&self) -> bool {
        self.board()
            .is_some_and(|b| b.wave() == 2 && b.phase() == 1)
    }
    pub(super) fn stop_moc(&mut self, reason: &str) {
        if reason == "Cycle expired" {
            self.timed_out = true;
        } else if reason.contains("defeated") {
            self.wiped = true;
        } else {
            self.halted = true;
        }
        self.moc.as_mut().unwrap().stop = reason.into();
    }
    pub(super) fn sync_enemy_effects(&mut self, t: usize) {
        let speed = self.enemy_modifier(t);
        let confined = self.has(t, Debuff::Gravity) || self.has(t, Debuff::Imprison);
        self.moc
            .as_mut()
            .unwrap()
            .board
            .as_mut()
            .unwrap()
            .set_enemy_effects(t, speed, confined);
    }
    fn sync_board(&mut self) {
        let b = self.board().unwrap();
        if !b.stop().is_empty() {
            let stop = b.stop().to_string();
            self.stop_moc(&stop);
            return;
        }
        let count = b.enemies().len();
        if count > 32 {
            self.stop_moc("More than 32 enemy slots in one wave");
            return;
        }
        if count != self.debuffs.len() {
            // Figment is an aura. Rebloom has no timer either, but only
            // applies to actually attacked enemies.
            let mut status = [0; Debuff::COUNT];
            let aura = Debuff::Figment as usize;
            if self.debuffs.iter().any(|row| row[aura] != 0) {
                status[aura] = u16::MAX;
            }
            // Entering summons inherit persistent enemy-wide debuffs.
            // These are passive applications, not extra debuffing actions.
            for key in [
                Debuff::ShrinedFire,
                Debuff::Bait,
                Debuff::Beware,
                Debuff::AshRes,
            ] {
                let j = key as usize;
                if self.debuffs.iter().any(|row| row[j] != 0) {
                    status[j] = 999;
                }
            }
            let dragon = Debuff::Souldragon as usize;
            if self.debuffs.iter().any(|row| row[dragon] != 0) {
                status[dragon] = u16::MAX;
            }
            self.debuffs.resize(count, status);
            self.sync_umbra();
        }
    }
    pub(super) fn finish_board(&mut self) {
        let result = self.on_board(|t| t.finish());
        let m = self.moc.as_mut().unwrap();
        m.guard
            .finish_recorded(self.events.as_mut().and_then(|events| events.last_mut()));
        if self.wiped || self.halted || self.timed_out {
            return;
        }
        let label = match result {
            BoardOutcome::Stopped(reason) => {
                self.stop_moc(&reason);
                return;
            }
            BoardOutcome::Victory => {
                self.cleared = true;
                Some("Both waves cleared")
            }
            BoardOutcome::Ongoing => None,
            BoardOutcome::NewPhase => {
                let weightless = self.debuffs[0][Debuff::Weightless as usize];
                self.debuffs[0].fill(0);
                self.debuffs[0][Debuff::Weightless as usize] = weightless;
                self.sync_enemy_effects(0);
                Some("Next phase")
            }
            BoardOutcome::NewWave => {
                self.phase = 2;
                self.phase_change = Some(self.av);
                self.av = 0.;
                m.guard = hsr_common::firewall::Firewall::new(self.cfg.moc.unwrap().firewall);
                m.instant_gauge = 10000.;
                self.gauge.fill(10000.);
                for x in &mut self.summons {
                    x.gauge = 10000.;
                }
                self.zero_tick = 0;
                self.zero_at.fill(0);
                self.active = None;
                self.suspended.clear();
                self.normal_owner = NO_ACTOR;
                self.clocks.fill(NO_ACTOR);
                self.next_segment = None;
                self.q = Inserts::default();
                self.declined = 0;
                self.debuffs.clear();
                // The Dimension checks the wave's initial formation before
                // queued summons. A fresh boss HP bar isn't a new wave.
                if let Some(i) = self
                    .cfg
                    .dimension
                    .filter(|&i| matches!(self.role(i), Role::Welt))
                {
                    self.sync_board();
                    self.welt_dimension(i, "Gravitational Imprisonment");
                }
                self.on_board(|t| t.resolve_due_clocks());
                Some("Wave 2 begins")
            }
        };
        self.sync_board();
        if label.is_some() && !self.done() {
            self.emit(Event::Phase);
        }
        self.refresh();
        if let Some(label) = label {
            self.event("Stage", label, "", false);
            if self.events.is_some() {
                self.window = label.into();
            }
        }
    }
    pub(super) fn stage_atk_bonus(&self) -> f64 {
        if self.moc.is_some() {
            0.
        } else {
            300.
        }
    }
    pub(super) fn stage_hp_bonus(&self) -> f64 {
        if self.moc.is_some() {
            0.
        } else {
            600.
        }
    }
    pub(super) fn stage_spd_bonus(&self) -> f64 {
        if self.moc.is_some() {
            0.
        } else {
            12.
        }
    }
    pub(super) fn enemy_count(&self) -> usize {
        self.board()
            .map_or(self.adds.len() + 1, |b| b.enemies().len())
    }
    pub(super) fn enemy_hp(&self, t: usize) -> f64 {
        if let Some(b) = self.board() {
            return b.enemies().get(t).map_or(0., |e| e.hp);
        }
        if t == KING {
            self.boss.hp
        } else {
            self.adds.get(t - 1).map_or(0., |a| a.hp)
        }
    }
    pub(super) fn living(&self, t: usize) -> bool {
        self.alive(t) && self.enemy_hp(t) > 0.
    }
    pub(super) fn is_boss(&self, t: usize) -> bool {
        t == KING && self.board().is_none_or(|b| b.wave() == 2)
    }
    pub(super) fn enemy_max_hp(&self, t: usize) -> f64 {
        if let Some(b) = self.board() {
            return b.enemies().get(t).map_or(0., |e| e.data.hp);
        }
        if t == KING {
            self.boss.max
        } else {
            self.adds.get(t - 1).map_or(0., |a| a.max)
        }
    }
    pub(super) fn enemy_toughness(&self, t: usize) -> f64 {
        if let Some(b) = self.board() {
            return b.enemies().get(t).map_or(0., |e| e.toughness);
        }
        if t == KING {
            self.boss.tough
        } else {
            0.
        }
    }
    pub(super) fn enemy_max_toughness(&self, t: usize) -> f64 {
        if let Some(b) = self.board() {
            return b.enemies().get(t).map_or(0., |e| e.data.toughness);
        }
        if t == KING {
            self.boss.max_tough
        } else {
            0.
        }
    }
}
