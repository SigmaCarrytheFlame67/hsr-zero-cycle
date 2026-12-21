//! Encounter adapter for the four Elation avatars. The stage supplies enemies,
//! events and attack reactions. The party owns its RNG, buffs, gauges,
//! Elation Instants and input queue across both waves.
use super::*;
use hsr_stages::{
    BoardClock, BoardOutcome, BoardTurn, Element, HitPacket, IncomingHit, PartyHost, PartyView,
    Stage, StageBoard,
};

const ELEMENTS: [Element; 4] = [
    Element::Physical,
    Element::Physical,
    Element::Quantum,
    Element::Ice,
];

/// Level 80 base stats from the same promotion tables as hsr_relics.
/// Combat-only ATK and DEF modifiers use base stats, never the relic panel.
pub(super) fn base_stats(i: usize, lc: u32) -> (f64, f64) {
    let (atk, def) = [
        (737.352, 460.845),
        (465.696, 654.885),
        (679.14, 509.355),
        (465.696, 727.65),
    ][i];
    let (a, d) = match lc {
        23055 => (476.28, 595.35),
        23053 => (582.12, 463.05),
        23064 | 23065 => (582.12, 529.2),
        23058 => (635.04, 463.05),
        23057 => (476.28, 529.2),
        23054 => (529.2, 529.2),
        21064 | 22009 => (476.28, 396.9),
        21065 => (529.2, 396.9),
        24006 => (529.2, 463.05),
        21066 => (423.36, 396.9),
        22007 => (476.28, 330.75),
        20024 => (317.52, 264.6),
        20023 => (370.44, 264.6),
        _ => unreachable!("validated Elation Light Cone"),
    };
    (atk + a, def + d)
}

#[derive(Default, Clone)]
struct EnemyEffects {
    debt: f64,
    woe: i32,
    fox: i32,
    ink: i32,
    flowers: i32,
    mushy: [i32; 4],
}
impl EnemyEffects {
    fn expire(&mut self) {
        for v in [
            &mut self.woe,
            &mut self.fox,
            &mut self.ink,
            &mut self.flowers,
        ]
        .into_iter()
        .chain(&mut self.mushy)
        {
            *v = (*v - 1).max(0);
        }
    }
}
#[derive(Clone)]
pub(super) struct Moc {
    board: Option<Box<StageBoard>>,
    effects: Vec<EnemyEffects>,
    pub first_av: Option<f64>,
    pub tag: &'static str,
    pub notes: Vec<String>,
    pub crit_retry: bool,
    pub guard: hsr_common::firewall::Firewall,
}
impl Moc {
    pub fn debt(&self, i: usize) -> f64 {
        self.effects[i].debt
    }
    pub fn new(stage: &'static dyn Stage, elite_energy: f64, global_sw: bool) -> Self {
        Self {
            board: Some(Box::new(StageBoard::new(stage, elite_energy))),
            effects: vec![],
            first_av: None,
            tag: "technique",
            notes: vec![],
            crit_retry: false,
            guard: hsr_common::firewall::Firewall::new(global_sw),
        }
    }
}

impl PartyHost for Sim<'_> {
    fn rng(&mut self) -> &mut PyRng {
        &mut self.rng
    }
    fn view(&self) -> PartyView {
        PartyView {
            hp: self.health,
            max_hp: self.c.u.map(|u| u.hp),
            energy: self.energy,
            max_energy: self.c.u.map(|u| u.max_en),
            base_atk: self.c.u.map(|u| u.base_atk),
            aggro: [100.; 4],
            names: ALL.map(|i| NAMES[i]),
            points: self.pl,
        }
    }
    fn receive(&mut self, hit: IncomingHit) {
        let i = hit.slot;
        self.hit_seq.push(i);
        self.energy_gain(i, hit.energy, hit.energy * hit.err_bonus, true);
        let u = self.unit(i);
        let def = (u.def + u.base_def * hit.def_ratio).max(0.);
        let dmg = hit.raw
            * (hit.defense_constant / (hit.defense_constant + def))
            * (1. + hit.vulnerability);
        self.receive_damage(i, dmg);
    }
    fn gain_energy(&mut self, i: usize, base: f64, fixed: f64, err_bonus: f64) {
        self.energy_gain(i, base, fixed + base * err_bonus, true);
        if let Some(r) = &mut self.rec {
            let gains = r.extra.as_object_mut();
            if let Some(o) = gains {
                o.entry("stage_energy")
                    .or_insert_with(|| json!([]))
                    .as_array_mut()
                    .unwrap()
                    .push(json!([i, base, fixed]));
            } else {
                r.extra = json!({"stage_energy":[[i,base,fixed]]})
            }
        }
    }
    fn advance_ally(&mut self, i: usize, g: f64) {
        self.advance(i, g)
    }
    fn cc_immune(&self, i: usize) -> bool {
        self.moc.as_ref().unwrap().guard.protected(i)
    }
    fn controlled(&mut self, _i: usize) {
        self.moc.as_mut().unwrap().guard.controlled();
    }
    fn effect_hit_rate(&self, i: usize) -> f64 {
        self.unit(i).ehr
    }
    fn effect_res(&self, i: usize) -> f64 {
        self.live_res(i)
    }
    fn break_tick(&mut self, actor: usize, target: usize, damage: f64, hp_loss: f64, max_hp: f64) {
        self.damage += damage;
        let m = self.moc.as_mut().unwrap();
        if hp_loss > 0. {
            let d = &mut m.effects[target];
            d.debt = (d.debt + self.c.data.debt[0] * hp_loss / max_hp).min(1.);
        }
        if let Some(r) = &mut self.rec {
            if r.trace {
                if !r.extra["ticks"].is_array() {
                    r.extra["ticks"] = json!([])
                }
                r.extra["ticks"]
                    .as_array_mut()
                    .unwrap()
                    .push(json!([actor, target, damage, hp_loss]));
            }
        }
    }
    fn set_hp(&mut self, i: usize, hp: f64) {
        self.health[i] = hp.clamp(0., self.unit(i).hp);
        if self.health[i] <= 0. {
            self.wiped = true
        }
    }
    fn set_energy(&mut self, i: usize, en: f64) {
        if i != A {
            self.energy[i] = en.clamp(0., self.unit(i).max_en)
        }
    }
    fn points(&mut self, n: i32) {
        if n > 0 {
            self.punchline(n)
        } else {
            self.pl = (self.pl + n).max(0)
        }
    }
    fn stage_note(&mut self, message: &str) {
        if self.rec.is_some() {
            self.moc.as_mut().unwrap().notes.push(message.to_owned())
        }
    }
}

pub(super) struct TargetStats {
    pub res: f64,
    pub reduction: f64,
    pub stance: f64,
    pub defense: f64,
    pub vuln: f64,
    pub elation_vuln: f64,
    pub can_crit: bool,
    pub atk_bonus: f64,
    pub dmg_bonus: f64,
    pub tough: f64,
}

impl Sim<'_> {
    pub(super) fn board(&self) -> Option<&StageBoard> {
        self.moc.as_ref()?.board.as_deref()
    }
    pub(super) fn can_act(&self, i: usize) -> bool {
        // While a board callback is executing an attack we must wait for
        // its debuffs to settle before admitting further party inserts.
        self.moc.is_none() || self.board().is_some_and(|b| b.can_act(i))
    }
    pub(super) fn live_res(&self, i: usize) -> f64 {
        let bonus = if self.pearl_cb > 0. {
            self.unit(P).trace[1][2]
        } else {
            0.
        };
        (self.unit(i).res + bonus).min(1.)
    }
    pub(super) fn defense(&self, i: usize) -> f64 {
        let u = self.unit(i);
        (u.def
            + self
                .board()
                .map_or(0., |b| u.base_def * b.ally_def_ratio(i)))
        .max(0.)
    }
    fn take_board(&mut self) -> Box<StageBoard> {
        self.moc.as_mut().unwrap().board.take().unwrap()
    }
    pub(super) fn on_board<R>(&mut self, f: impl FnOnce(&mut BoardTurn<'_, '_>) -> R) -> R {
        // While the board is borrowed its callbacks may only affect the party.
        // The host remains in MoC mode, so a callback cannot trigger Pommy.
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
    /// Stable per-enemy effect slots include dead summons. New spawns begin
    /// without previously applied Woe, cone or Fox vulnerability.
    fn refresh_board(&mut self) {
        let m = self.moc.as_mut().unwrap();
        let b = m.board.as_deref_mut().unwrap();
        m.effects.resize_with(b.enemies().len(), || EnemyEffects {
            debt: self.c.floor,
            ..Default::default()
        });
        for (i, status) in m.effects.iter().enumerate() {
            if status.debt > 0. {
                b.cap_hp(i, b.enemies()[i].data.hp * (1. - status.debt))
            }
        }
        self.hp = b.enemy_hp();
        self.tough = b.enemies()[0].toughness;
        self.phase = b.phase() as usize;
        self.broken = b.enemies()[0].broken();
        self.done |= !b.stop().is_empty();
    }
    pub(super) fn finish_board(&mut self) {
        let result = self.on_board(|t| t.finish());
        let m = self.moc.as_mut().unwrap();
        m.guard
            .finish_recorded(self.rec.as_mut().and_then(|r| r.events.last_mut()));
        let label = match result {
            BoardOutcome::Ongoing => None,
            BoardOutcome::Victory => {
                self.cleared = true;
                None
            }
            BoardOutcome::Stopped(_) => {
                self.done = true;
                None
            }
            BoardOutcome::NewPhase => {
                let old = &mut self.moc.as_mut().unwrap().effects[0];
                let debt = (old.debt * self.c.data.debt[1])
                    .clamp(self.c.floor, self.c.data.debt[2].max(self.c.floor));
                *old = EnemyEffects {
                    debt,
                    ..Default::default()
                };
                Some("Next phase")
            }
            BoardOutcome::NewWave => {
                let m = self.moc.as_mut().unwrap();
                m.first_av = Some(self.av);
                m.guard = hsr_common::firewall::Firewall::new(self.c.global_sw);
                m.effects.clear();
                self.av = 0.;
                self.gauge.fill(10000.);
                self.zero_at.fill(0);
                self.zero_tick = 0;
                self.instant_gauge = 10000.;
                self.active = NONE;
                self.normal = NONE;
                self.extra = false;
                self.suspended.clear();
                self.declined = 0;
                self.q = Queue::default();
                self.wave_energy();
                self.on_board(|t| t.resolve_due_clocks());
                Some("Wave 2 begins")
            }
        };
        self.refresh_board();
        if let Some(label) = label {
            self.log("Stage", label, "", false);
            if let Some(r) = &mut self.rec {
                r.window = label.to_owned()
            }
        }
        if !self.cleared && !self.done {
            self.resolve()
        }
    }
    pub(super) fn board_clock(&mut self, event: BoardClock) {
        let actor = event.enemy.map_or("Stage", |i| self.add_name(i));
        self.on_board(|t| t.resolve(event));
        if let Some(i) = event.enemy {
            self.moc.as_mut().unwrap().effects[i].expire()
        }
        self.refresh_board();
        if self.rec.is_some() {
            let notes = std::mem::take(&mut self.moc.as_mut().unwrap().notes);
            let label = if notes.is_empty() {
                "Turn".into()
            } else {
                notes
                    .iter()
                    .map(|s| {
                        let s = s
                            .strip_prefix(actor)
                            .unwrap_or(s)
                            .trim_start_matches([' ', '·']);
                        s.replace(" -> ", " → ")
                    })
                    .collect::<Vec<_>>()
                    .join(" · ")
            };
            self.log(actor, &label, "", false);
        }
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
    pub(super) fn tag(&mut self, name: &'static str) {
        if let Some(m) = &mut self.moc {
            m.tag = name
        }
    }
    pub(super) fn board_cone(&mut self, i: usize) {
        let u = self.unit(i);
        let m = self.moc.as_mut().unwrap();
        for d in &mut m.effects {
            match u.lc {
                23058 => d.flowers = u.cone.values[2] as i32,
                21064 => d.mushy[i] = u.cone.values[2] as i32,
                _ => (),
            }
        }
    }
    pub(super) fn board_debuff(&mut self, slot: usize, turns: i32) {
        if let Some(m) = &mut self.moc {
            for d in &mut m.effects {
                match slot {
                    Y => d.woe = turns,
                    E => d.fox = turns,
                    P => d.ink = turns,
                    _ => unreachable!(),
                }
            }
        }
    }
    fn packet_tag(&self, elation: bool) -> &'static str {
        let tag = self.moc.as_ref().unwrap().tag;
        if elation && tag != "aha" {
            "elation"
        } else {
            tag
        }
    }
    pub(super) fn target_stats(
        &mut self,
        t: usize,
        actor: usize,
        i: usize,
        elation: bool,
    ) -> TargetStats {
        let tag = self.packet_tag(elation);
        self.on_board(|turn| turn.before_hit(t, actor, tag));
        let m = self.moc.as_ref().unwrap();
        let b = m.board.as_deref().unwrap();
        let e = &b.enemies()[t];
        let d = &m.effects[t];
        let mut vuln = e.vulnerability;
        if d.woe > 0 {
            vuln += 0.16
        }
        if d.fox > 0 {
            vuln += 0.12
        }
        if d.ink > 0 {
            vuln += self.unit(P).cone.values[3]
        }
        if d.flowers > 0 {
            vuln += self.flower_vuln
        }
        let elation_vuln = sum(ALL
            .into_iter()
            .filter(|&k| d.mushy[k] > 0)
            .map(|k| self.unit(k).cone.values[1]));
        TargetStats {
            res: e.data.res[ELEMENTS[actor] as usize],
            reduction: 1. - e.damage_scale,
            stance: e.stance_factor(),
            defense: e.data.defense,
            vuln,
            elation_vuln,
            can_crit: b.can_crit(t, actor),
            atk_bonus: b.ally_atk_ratio(i),
            dmg_bonus: b.ally_dmg_bonus(i)
                + if matches!(tag, "basic" | "eba") {
                    b.basic_bonus()
                } else {
                    0.
                },
            tough: e.toughness,
        }
    }
    pub(super) fn board_damage(
        &mut self,
        actor: usize,
        t: usize,
        dmg: f64,
        tough: f64,
        elation: bool,
        mitigation: f64,
    ) {
        let tag = self.packet_tag(elation);
        let packet = HitPacket {
            actor,
            target: t,
            element: ELEMENTS[actor],
            tag,
            elation,
            damage: dmg,
            toughness: tough,
            ignore_weakness: false,
            break_effect: self.unit(actor).be,
            break_mitigation: mitigation,
        };
        let result = self.on_board(|turn| turn.hit(packet));
        // Yabuli's SingleBlock has its own HP pool. Its absorbed damage
        // does not feed the Instant's Result_FinalDamageBase listener.
        // Damage banked on other enemies can still be split onto the boss.
        let recorded = if result.barrier_loss > 0. || tag == "true" {
            0.
        } else {
            dmg + result.break_damage
        };
        self.damage += if result.barrier_loss > 0. {
            result.barrier_loss
        } else {
            dmg + result.break_damage
        };
        if let Some(amount) = self.instant_damage.as_mut() {
            *amount += recorded
        }
        let m = self.moc.as_mut().unwrap();
        let b = m.board.as_deref().unwrap();
        // Shield absorption and stage-triggered HP loss on shatter do not
        // accrue Elation Debt. Only real HP damage by allied attacks counts.
        if result.hp_loss > 0. && result.barrier_loss == 0. {
            let d = &mut m.effects[t];
            d.debt =
                (d.debt + self.c.data.debt[0] * result.hp_loss / b.enemies()[t].data.hp).min(1.);
        }
        if result.killed && !(t == 0 && b.phase() < b.enemies()[0].data.phases) {
            self.converging = true
        }
        if let Some(r) = &mut self.rec {
            if r.trace {
                let row = json!({"actor":actor,"target":t,"name":b.enemies()[t].data.name,
                    "kind":tag,"action":m.tag,"elation":elation,"damage":dmg,"loss":result.hp_loss,
                    "instant_credit":if self.instant_damage.is_some(){recorded}else{0.},
                    "barrier_loss":result.barrier_loss,"break_damage":result.break_damage,
                    "broke":result.broke,"killed":result.killed,"tough":b.enemies()[t].toughness});
                if !r.extra["hits"].is_array() {
                    r.extra["hits"] = json!([]);
                }
                r.extra["hits"].as_array_mut().unwrap().push(row)
            }
        }
    }
    pub(super) fn board_post(&mut self, i: usize, targets: &[usize]) {
        let tag = self.moc.as_ref().unwrap().tag;
        self.on_board(|t| {
            t.settle_kills();
            t.after_attack(i, targets, tag)
        });
        self.refresh_board();
    }
}

#[cfg(test)]
#[path = "../../stages/tests/support/terror.rs"]
mod terror;
#[test]
fn terror_takes_one_turn_and_advances_duration_counters() {
    let cfg = Config::new(&json!({"stage":"hoolay","global_sw":true})).unwrap();
    let mut s = Sim::new(&cfg, 1, true, false);
    s.moc.as_mut().unwrap().board = Some(terror::marked(Y));
    s.q = Default::default();
    s.energy.fill(0.);
    s.wish = 0;
    s.gauge.fill(10000.);
    s.gauge[Y] = 0.;
    s.gauge[E] = 1.;
    s.respen[Y] = 2;
    s.settle();
    assert!(!s.can_act(Y));
    assert_ne!(s.active, Y);
    assert!(s.gauge[Y] > 9990.);
    assert_eq!(s.respen[Y], 1);
    assert!(s.moc.as_ref().unwrap().guard.protected(E));
    let row = s
        .rec
        .as_ref()
        .unwrap()
        .events
        .iter()
        .find(|r| r["action"] == "Turn skipped")
        .unwrap();
    assert_eq!(row["input"], false);
    s.on_board(|t| t.on_aha());
    assert!(s.can_act(Y));
}
