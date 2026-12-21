//! Single MoC adapter for all three parties. The party drives its own
//! queue. StageBoard owns formation, enemies, stage clocks and Break effects.
use super::*;
use hsr_stages::{
    BoardClock, BoardOutcome, BoardTurn, Element, HitPacket, IncomingHit, PartyHost, PartyView,
    Stage, StageBoard,
};
mod hits;
mod party;

#[derive(Clone, Default)]
struct Debuffs {
    woe: u8,
    mushy: [u8; 4],
    ink: u8,
    debt: f64,
}
#[derive(Clone)]
pub(super) struct Moc {
    board: Option<Box<StageBoard>>,
    foes: Vec<Debuffs>,
    pub guard: hsr_common::firewall::Firewall,
    instant: bool,
    pub first_av: Option<f64>,
    notes: Vec<String>,
    gains: Vec<Value>,
    hits: Vec<Value>,
    absorbed: f64,
    input_target: Option<(usize, String)>,
}
impl Moc {
    pub fn new(stage: &'static dyn Stage, elite_energy: f64, firewall: bool) -> Self {
        Self {
            board: Some(Box::new(StageBoard::new(stage, elite_energy))),
            foes: vec![],
            guard: hsr_common::firewall::Firewall::new(firewall),
            instant: false,
            first_av: None,
            notes: vec![],
            gains: vec![],
            hits: vec![],
            absorbed: 0.,
            input_target: None,
        }
    }
}

impl State {
    pub(super) fn board(&self) -> Option<&StageBoard> {
        self.moc.as_ref()?.board.as_deref()
    }
    fn take_board(&mut self) -> Box<StageBoard> {
        self.moc.as_mut().unwrap().board.take().unwrap()
    }
    pub(super) fn on_board<R>(&mut self, f: impl FnOnce(&mut BoardTurn<'_, '_>) -> R) -> R {
        let mut b = self.take_board();
        let r = b.with_host(self, f);
        self.moc.as_mut().unwrap().board = Some(b);
        r
    }
    pub(super) fn start_board(&mut self) {
        let mut b = self.take_board();
        b.start(self);
        self.moc.as_mut().unwrap().board = Some(b);
        self.on_board(|t| t.resolve_due_clocks());
        self.refresh_board();
    }
    pub(super) fn board_advance(&mut self, dt: f64) {
        self.moc
            .as_mut()
            .unwrap()
            .board
            .as_deref_mut()
            .unwrap()
            .advance(dt);
    }
    /// Refresh stable effect slots before processing newly summoned foes.
    pub(super) fn refresh_board(&mut self) {
        let m = self.moc.as_mut().unwrap();
        let b = m.board.as_deref_mut().unwrap();
        let old = m.foes.len();
        let size = b.enemies().len();
        let floor = self.summer.aha.floor;
        m.foes.resize_with(size, || Debuffs {
            debt: floor,
            ..Default::default()
        });
        if self.cfg.team == Team::Waveflair {
            for (i, d) in m.foes.iter().enumerate() {
                if d.debt > 0. {
                    b.cap_hp(i, b.enemies()[i].data.hp * (1. - d.debt));
                }
            }
        }
        self.phase = b.phase();
        self.halted |= !b.stop().is_empty();
        if self.wave() && old != size {
            self.dahlia_spawns(old, size);
        }
    }
    pub(super) fn finish_board(&mut self) {
        if self.wiped {
            return;
        }
        let outcome = self.on_board(|t| t.finish());
        let m = self.moc.as_mut().unwrap();
        m.guard
            .finish_recorded(self.events.as_mut().and_then(|events| events.last_mut()));
        let new_bar = matches!(outcome, BoardOutcome::NewPhase);
        let label = match outcome {
            BoardOutcome::Ongoing => None,
            BoardOutcome::Stopped(_) => {
                self.halted = true;
                None
            }
            BoardOutcome::Victory => {
                self.cleared = !self.wiped && self.av < 150. - 1e-8;
                None
            }
            BoardOutcome::NewPhase => {
                let debt = if self.wave() {
                    let floor = self.summer.aha.floor;
                    (self.moc.as_ref().unwrap().foes[0].debt * self.p(AHA, 31, 1))
                        .clamp(floor, self.p(AHA, 31, 2).max(floor))
                } else {
                    0.
                };
                self.moc.as_mut().unwrap().foes[0] = Debuffs {
                    debt,
                    ..Default::default()
                };
                Some("Next phase")
            }
            BoardOutcome::NewWave => {
                m.first_av = Some(self.av);
                m.foes.clear();
                m.guard = hsr_common::firewall::Firewall::new(self.cfg.firewall);
                self.av = 0.;
                self.gauge.fill(10000.);
                self.zero_at.fill(0);
                self.zero_tick = 0;
                self.aha_gauge = 10000.;
                self.active = None;
                self.suspended.clear();
                self.normal_owner = NO_ACTOR;
                self.declined = 0;
                // Fresh clocks, no repeated battle-entry techniques. Only
                // committed effects with wave-retarget hooks are carried.
                let mut queued = std::mem::take(&mut self.q);
                queued.close();
                if self.sw() {
                    self.q.abilities = queued
                        .abilities
                        .into_iter()
                        .filter(|a| matches!(a.0, "sw_exit" | "sw_box"))
                        .collect();
                    self.q.actions = queued
                        .actions
                        .into_iter()
                        .filter(|a| matches!(a.0, "sw_chain" | "e2"))
                        .collect();
                    self.fortune_energy();
                } else if self.wave() {
                    self.summer.robin.gauge = 10000.;
                    self.summer.robin.timer = 10000.;
                    self.summer_wave();
                } else {
                    self.nova_wave();
                }
                self.on_board(|t| t.resolve_due_clocks());
                Some("Wave 2 begins")
            }
        };
        self.refresh_board();
        if let Some(text) = label {
            if self.is_nova() {
                self.nova_phase();
            }
            if self.wave() && new_bar {
                self.dahlia_bar();
            }
            self.revel.woe = 0;
            self.refresh();
            self.event("Stage", text, "", false);
            if self.events.is_some() {
                self.window = text.to_owned();
            }
        }
    }
    /// The level requests RestartElationTime on OnWaveMonster. A skill
    /// already underway finishes on its original targets. The next Elation
    /// participant can attack the new wave without a second entry payout.
    pub(super) fn continue_instant(&mut self) {
        if self
            .board()
            .is_some_and(|b| b.wave() == 1 && b.live_targets().is_empty())
        {
            self.finish_board();
        }
    }
    pub(super) fn board_clock(&mut self, clock: BoardClock) {
        let actor = clock
            .enemy
            .map_or("Stage", |i| self.board().unwrap().enemies()[i].data.name);
        self.on_board(|t| t.resolve(clock));
        if let Some(i) = clock.enemy {
            let effects = &mut self.moc.as_mut().unwrap().foes[i];
            effects.woe = effects.woe.saturating_sub(1);
            effects.ink = effects.ink.saturating_sub(1);
            self.gear.charged = 0;
            self.gear.spent = 0;
            for n in &mut effects.mushy {
                *n = n.saturating_sub(1);
            }
            if self.wave() {
                self.summer_enemy_end(i);
            }
        }
        self.refresh_board();
        if self.events.is_some() {
            let notes = std::mem::take(&mut self.moc.as_mut().unwrap().notes);
            let label = if notes.is_empty() {
                "Turn".into()
            } else {
                notes
                    .iter()
                    .map(|n| {
                        n.strip_prefix(actor)
                            .unwrap_or(n)
                            .trim_start_matches([' ', '·'])
                            .replace(" -> ", " → ")
                    })
                    .collect::<Vec<_>>()
                    .join(" · ")
            };
            self.event(actor, &label, "", false);
            self.window = format!("After {actor}");
        }
    }
    // An attack can kill or replace its own target. Save the player-visible
    // position before the action, independently of the stable replay ID.
    pub(super) fn capture_target(&mut self, action: Act) {
        let id = match action.0 {
            "farm" => Some((action.2 / 100) as usize),
            "ult" if !self.is_nova() || action.slot() != MARCH => None,
            _ if action.2 <= -10 => Some((-10 - action.2) as usize),
            _ => None,
        };
        let selected = id.and_then(|i| {
            let b = self.board()?;
            let name = b.enemies().get(i)?.data.name;
            let live = b.live_targets();
            let position = live.iter().position(|&j| j == i)? + 1;
            let label = if live
                .iter()
                .filter(|&&j| b.enemies()[j].data.name == name)
                .count()
                > 1
            {
                format!("{name} ({position} of {} from left)", live.len())
            } else {
                name.to_owned()
            };
            Some((i, label))
        });
        self.moc.as_mut().unwrap().input_target = selected;
    }
    pub(super) fn board_label(&self, t: usize) -> String {
        let b = self.board().unwrap();
        let Some(e) = b.enemies().get(t) else {
            return String::new();
        };
        if b.enemies()
            .iter()
            .filter(|v| v.data.name == e.data.name)
            .count()
            > 1
        {
            format!("{} #{}", e.data.name, 1 + t)
        } else {
            e.data.name.to_owned()
        }
    }
    pub(super) fn board_event(&mut self, event: &mut Value) {
        let m = self.moc.as_mut().unwrap();
        let b = m.board.as_ref().unwrap();
        event.as_object_mut().unwrap().remove("pommy");
        if event["input"] == true {
            if let Some((id, label)) = m.input_target.take() {
                event["target_id"] = json!(id);
                event["target"] = Value::String(label);
            }
        } else if event["action"] == "Technique" {
            event["target"] = json!("All enemies");
        }
        event["wave"] = json!(b.wave());
        event["phase"] = json!(b.phase());
        event["hp"] = json!(b.enemy_hp());
        event["enemy_hp"] = json!(b.enemy_hp());
        event["toughness"] = json!(b.enemies()[0].toughness);
        event["barrier"] = json!(b.barrier());
        event["remaining"] = json!(b.remaining());
        if m.absorbed > 0. {
            event["barrier_damage"] = json!(std::mem::take(&mut m.absorbed));
        }
        if !m.notes.is_empty() {
            event["stage_notes"] = json!(std::mem::take(&mut m.notes));
        }
        if self.cfg.trace {
            if !m.hits.is_empty() {
                event["hits"] = Value::Array(std::mem::take(&mut m.hits));
            }
            if !m.gains.is_empty() {
                event["stage_energy"] = Value::Array(std::mem::take(&mut m.gains));
            }
            event["gauge"] = json!(self.gauge);
            event["speed"] = json!(self.spd);
            event["instant"] = json!([self.aha_gauge, self.aha_speed]);
            event["formation"] = json!(b.live_targets().iter().map(|&i|{
                let e=&b.enemies()[i];
                json!({"id":i,"name":e.data.name,"hp":e.hp,"toughness":e.toughness,"gauge":e.gauge})
            }).collect::<Vec<_>>());
        }
        if self.cfg.team == Team::Waveflair && self.summer.robin.present {
            event["songbirds_hp_ratio"] = json!(self.summer.robin.fraction);
        }
    }
    pub(super) fn enemy_hp(&self, t: usize) -> f64 {
        if let Some(b) = self.board() {
            b.enemies()[t].hp
        } else if t == KING {
            self.boss.hp
        } else {
            self.adds[t - 1].hp
        }
    }
    pub(super) fn can_act(&self, i: usize) -> bool {
        self.moc.is_none() || self.board().is_some_and(|b| b.can_act(i))
    }
}

#[cfg(test)]
#[path = "../../../stages/tests/support/terror.rs"]
mod terror;
#[test]
fn a_terrified_actor_consumes_one_clock_before_the_next_actor() {
    for team in ["nova", "waveflair", "silver-wolf"] {
        let cfg = Config::new(&json!({"stage":"hoolay","team":team,"global_sw":true})).unwrap();
        let mut s = State::new(cfg, 1, true);
        s.moc.as_mut().unwrap().board = Some(terror::marked(1));
        s.q = Default::default();
        s.energy.fill(0.);
        s.gauge = [10000., 0., 1., 10000.];
        s.zero_at.fill(0);
        s.settle();
        assert!(!s.can_act(1));
        assert!(s.gauge[1] > 9990.);
        assert!(s.moc.as_ref().unwrap().guard.protected(0));
        let row = s
            .events
            .as_ref()
            .unwrap()
            .iter()
            .find(|r| r["action"] == "Turn skipped")
            .unwrap();
        assert_eq!(row["input"], false);
        assert!(s.active.is_none_or(|turn| turn.i != 1));
        assert_eq!(s.board().unwrap().ally_speed_ratio(1), 0.);
        let elation = PartyHost::is_elation(&s, 1);
        s.on_board(|t| t.on_aha());
        assert_eq!(s.can_act(1), elation);
    }
}

#[test]
fn disabled_follow_up_owners_keep_their_trigger_available() {
    for (team, slot, trigger) in [
        ("nova", TRI, "busy"),
        ("nova", MARCH, "march_shifu"),
        ("waveflair", DAHLIA, "dance"),
    ] {
        let cfg = Config::new(&json!({"stage":"hoolay","team":team})).unwrap();
        let mut s = State::new(cfg, 1, false);
        s.moc.as_mut().unwrap().board = Some(terror::marked(slot));
        s.on_board(|t| t.on_player_turn_start(slot, false));
        assert!(!s.can_act(slot));
        s.q = Default::default();
        s.nova.master = Some(HIME);
        s.summer.dahlia.partner = Some(WAVE);
        s.summer.dahlia.ready = true;
        for available in [false, true] {
            if available {
                assert!(s.on_board(|t| t.cleanse(slot)));
            }
            match trigger {
                "busy" => s.nova_after(HIME, "ult"),
                "march_shifu" => s.nova_attack(HIME, "basic", &[0]),
                "dance" => s.summer_attack(WAVE, "basic", &[0]),
                _ => unreachable!(),
            }
            assert_eq!(s.q.abilities.iter().any(|a| a.0 == trigger), available);
        }
    }
}
