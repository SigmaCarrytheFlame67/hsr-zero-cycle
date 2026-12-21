//! Adapter for running the MoC enemy board from a party-owned action queue.
//! The caller owns the four avatars, techniques, resources, Instants, global
//! combat RNG and player input windows. The board owns enemies and event clocks.
use super::*;
mod breaks;
use breaks::Afflictions;

#[derive(Clone, Copy, Debug)]
pub struct PartyView {
    pub hp: [f64; 4],
    pub max_hp: [f64; 4],
    pub energy: [f64; 4],
    pub max_energy: [f64; 4],
    pub base_atk: [f64; 4],
    pub aggro: [f64; 4],
    pub names: [&'static str; 4],
    pub points: i32,
}

#[derive(Clone, Copy, Debug)]
pub struct IncomingHit {
    pub slot: usize,
    /// Pre-DEF, pre-vulnerability HP damage.
    pub raw: f64,
    /// Base Energy from the hit, apply own ERR once.
    pub energy: f64,
    pub err_bonus: f64,
    pub defense_constant: f64,
    pub def_ratio: f64,
    pub vulnerability: f64,
}

pub trait PartyHost {
    fn rng(&mut self) -> &mut PyRng;
    fn view(&self) -> PartyView;
    /// Handle Energy and incoming damage together, including shields and saves.
    fn receive(&mut self, hit: IncomingHit);
    /// Optional fifth target, inserted next to its owner in formation.
    /// Return None while it is absent, knocked out or untargetable.
    fn summon_aggro(&self) -> Option<f64> {
        None
    }
    fn summon_owner(&self) -> usize {
        R
    }
    fn summon_name(&self) -> &'static str {
        "Summon"
    }
    /// Host slot 4 is the summon. It never indexes the avatar arrays.
    fn receive_summon(&mut self, _hit: IncomingHit) {}
    fn advance_summon(&mut self, _gauge: f64) {}
    /// Aha only clears control on characters of the Elation path.
    fn is_elation(&self, _slot: usize) -> bool {
        true
    }
    fn cc_immune(&self, _slot: usize) -> bool {
        false
    }
    fn controlled(&mut self, _slot: usize) {}
    /// Energy from kills and other stage procs, separate from incoming hits.
    fn gain_energy(&mut self, slot: usize, base: f64, fixed: f64, err_bonus: f64);
    /// Distinguish kill-only kit listeners from other stage Energy gains.
    fn enemy_killed(&mut self, _slot: usize, _err_bonus: f64) {}
    /// Hosts with per-enemy kill listeners can consume the stable enemy ID.
    fn enemy_defeated(&mut self, slot: usize, _enemy: usize, err_bonus: f64) {
        self.enemy_killed(slot, err_bonus)
    }
    /// Absolute gauge distance, e.g. 10_000 = a whole action.
    fn advance_ally(&mut self, slot: usize, gauge: f64);
    /// Direct HP caps or drains bypass ordinary damage defenses.
    fn set_hp(&mut self, slot: usize, hp: f64);
    fn set_energy(&mut self, slot: usize, energy: f64);
    fn points(&mut self, change: i32);
    fn effect_res(&self, _slot: usize) -> f64 {
        0.
    }
    /// A delayed Break packet, with losses after shield and HP-floor checks.
    /// Immediate Break damage is reported instead through HitResult.
    fn break_tick(
        &mut self,
        _actor: usize,
        _target: usize,
        _damage: f64,
        _hp_loss: f64,
        _max_hp: f64,
    ) {
    }
    fn effect_hit_rate(&self, _slot: usize) -> f64 {
        0.
    }
    fn stage_note(&mut self, _message: &str) {}
}

#[derive(Clone, Copy, Debug)]
pub struct HitPacket<'s> {
    pub actor: usize,
    pub target: usize,
    pub element: Element,
    pub tag: &'s str,
    pub elation: bool,
    pub damage: f64,
    /// Toughness damage in display units, before applying weakness.
    pub toughness: f64,
    pub ignore_weakness: bool,
    /// Additional Break Effect as a ratio, e.g. 0.5.
    pub break_effect: f64,
    /// The product of defense, resistance, vulnerability and damage reduction
    /// for Break, distinct from the normal hit. Excludes the stance multiplier.
    pub break_mitigation: f64,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct HitResult {
    pub hp_loss: f64,
    pub barrier_loss: f64,
    pub broke: bool,
    pub break_damage: f64,
    pub killed: bool,
}

#[derive(Clone, Copy, Debug)]
pub struct BoardClock {
    pub dt: f64,
    pub enemy: Option<usize>,
    event: Option<usize>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum BoardOutcome {
    Ongoing,
    NewWave,
    NewPhase,
    Victory,
    Stopped(String),
}

#[derive(Clone)]
pub struct StageBoard {
    board: Option<Battle<'static>>,
    afflictions: Afflictions,
}
pub struct BoardTurn<'a, 'host> {
    b: &'a mut Battle<'host>,
    afflictions: &'a mut Afflictions,
}

// A cloned search state never contains a borrowed party. The borrow lasts
// only for a single with_host call, so the caller can own both sides.
#[derive(Default)]
pub(super) struct Binding<'a> {
    pub host: Option<&'a mut dyn PartyHost>,
    pub view: Option<Box<PartyView>>,
}
impl Clone for Binding<'_> {
    fn clone(&self) -> Self {
        assert!(
            self.host.is_none(),
            "cannot snapshot an executing stage callback"
        );
        Self {
            host: None,
            view: self.view.clone(),
        }
    }
}

impl Battle<'_> {
    fn rebind<'a>(self, host: Option<&'a mut dyn PartyHost>) -> Battle<'a> {
        let view = self.bridge.view;
        Battle {
            bridge: Binding { host, view },
            ..self
        }
    }
    pub(super) fn is_external(&self) -> bool {
        self.bridge.view.is_some()
    }
    pub fn has_party_host(&self) -> bool {
        self.is_external()
    }
    pub fn cc_immune(&self, slot: usize) -> bool {
        slot < 4
            && self.bridge.host.as_ref().map_or_else(
                || self.account.firewall.protected(slot),
                |h| h.cc_immune(slot),
            )
    }
    pub fn controlled(&mut self, slot: usize) {
        if slot < 4 {
            self.push_party();
            if let Some(host) = &mut self.bridge.host {
                host.controlled(slot);
            } else {
                self.account.firewall.controlled();
            }
            self.pull_party();
        }
    }
    pub fn is_elation(&self, slot: usize) -> bool {
        slot < 4
            && self
                .bridge
                .host
                .as_ref()
                .is_some_and(|host| host.is_elation(slot))
    }
    pub fn effect_res(&self, slot: usize) -> f64 {
        // A summoned ally inherits its owner's RES. The internal MEM
        // target is never a valid index in the host's four actor panels.
        let slot = if slot == MEM {
            self.summon_owner()
        } else {
            slot
        };
        self.bridge
            .host
            .as_ref()
            .map_or(0., |h| h.effect_res(slot))
            .clamp(0., 1.)
    }
    pub fn random_stream(&mut self) -> &mut PyRng {
        if let Some(host) = &mut self.bridge.host {
            host.rng()
        } else {
            &mut self.rng
        }
    }
    pub fn actor_name(&self, slot: usize, default: &'static str) -> &'static str {
        if slot == MEM {
            return self
                .bridge
                .host
                .as_ref()
                .map_or(default, |host| host.summon_name());
        }
        self.bridge
            .view
            .as_ref()
            .and_then(|v| v.names.get(slot))
            .copied()
            .unwrap_or(default)
    }
    pub(super) fn pull_party(&mut self) {
        let Some(host) = &self.bridge.host else {
            return;
        };
        let v = host.view();
        self.ally_hp = v.hp;
        self.ally_max_hp = v.max_hp;
        self.energy = v.energy;
        self.points = v.points;
        if let Some(view) = &mut self.bridge.view {
            **view = v;
        } else {
            self.bridge.view = Some(Box::new(v));
        }
    }
    // A few enemy effects change HP caps, subtract flat Energy or award
    // Punchline directly. Flush before the next attack and at callback exit.
    pub(super) fn push_party(&mut self) {
        let (Some(host), Some(view)) = (&mut self.bridge.host, &self.bridge.view) else {
            return;
        };
        let mut changed = false;
        for slot in ALL {
            if self.ally_hp[slot] != view.hp[slot] {
                host.set_hp(slot, self.ally_hp[slot]);
                changed = true;
            }
            if self.energy[slot] != view.energy[slot] {
                host.set_energy(slot, self.energy[slot]);
                changed = true;
            }
        }
        if self.points != view.points {
            host.points(self.points - view.points);
            changed = true;
        }
        if changed {
            self.pull_party();
        }
    }
}

impl StageBoard {
    pub fn new(stage: &'static dyn Stage, elite_energy: f64) -> Self {
        let config = Config {
            elite_energy,
            ..Config::default()
        };
        // No Nova entry technique, insert, Mem, Welt field or automatic Aha.
        let mut b = Battle::fresh(stage, config, 0, false);
        b.nova = Nova::default();
        b.ally_hp = [0.; 4];
        b.ally_max_hp = [0.; 4];
        b.energy = [0.; 4];
        Self {
            board: Some(b),
            afflictions: Afflictions::default(),
        }
    }
    fn b(&self) -> &Battle<'static> {
        self.board.as_ref().expect("outside callback")
    }
    /// Execute once before party techniques.
    pub fn start(&mut self, host: &mut dyn PartyHost) {
        self.with_host(host, |turn| {
            if turn.b.enemies.is_empty() {
                turn.b.start_wave(1)
            } else {
                turn.b.interrupt("Stage already started")
            }
        });
    }
    pub fn with_host<R>(
        &mut self,
        host: &mut dyn PartyHost,
        action: impl FnOnce(&mut BoardTurn<'_, '_>) -> R,
    ) -> R {
        let mut b = self
            .board
            .take()
            .expect("non-reentrant stage")
            .rebind(Some(host));
        b.pull_party();
        let result = action(&mut BoardTurn {
            b: &mut b,
            afflictions: &mut self.afflictions,
        });
        b.push_party();
        self.board = Some(b.rebind(None));
        result
    }
    pub fn enemies(&self) -> &[Enemy] {
        &self.b().enemies
    }
    /// Apply a lower Max Restorable HP limit. Elation Debt cannot kill.
    pub fn cap_hp(&mut self, i: usize, cap: f64) {
        let b = self.board.as_mut().expect("outside callback");
        if let Some(e) = b.enemies.get_mut(i) {
            if cap.is_finite() && !e.dead() {
                e.hp = e.hp.min(cap.max(1.));
            }
        }
    }
    pub fn live_targets(&self) -> Vec<usize> {
        self.b().live_targets()
    }
    pub fn targetable(&self, i: usize) -> bool {
        self.b().enemies.get(i).is_some_and(|e| !e.dead())
    }
    /// Player-kit slows and control expire on the host's turn clock.
    /// Stage haste, Break imprisonment and the remaining gauge are separate.
    pub fn set_enemy_effects(&mut self, i: usize, speed: f64, confined: bool) {
        if let Some(e) = self
            .board
            .as_mut()
            .expect("outside callback")
            .enemies
            .get_mut(i)
        {
            if speed.is_finite() {
                e.party_speed = speed;
                e.party_confined = confined;
            }
        }
    }
    /// A positive fraction adds gauge distance. Current SPD is unchanged.
    pub fn delay(&mut self, i: usize, fraction: f64) {
        let b = self.board.as_mut().expect("outside callback");
        if let Some(e) = b.enemies.get_mut(i) {
            if fraction.is_finite() && !e.dead() {
                e.gauge = (e.gauge + 10_000. * fraction).max(0.);
            }
        }
    }
    pub fn wave(&self) -> u8 {
        self.b().wave
    }
    pub fn phase(&self) -> u8 {
        self.b().phase
    }
    pub fn av(&self) -> f64 {
        self.b().av
    }
    pub fn enemy_hp(&self) -> f64 {
        self.b().stage.enemy_hp(self.b())
    }
    pub fn barrier(&self) -> f64 {
        self.b().stage.barrier(self.b())
    }
    pub fn remaining(&self) -> f64 {
        self.b().stage.remaining(self.b())
    }
    pub fn stop(&self) -> &str {
        &self.b().stop
    }
    pub fn level(&self) -> u32 {
        self.b().stage.level().into()
    }
    pub fn pl_per_ult(&self) -> i32 {
        self.b().stage.pl_per_ult()
    }
    pub fn basic_bonus(&self) -> f64 {
        self.b().stage.basic_bonus()
    }
    pub fn instant_base(&self) -> f64 {
        self.b().stage.instant_base()
    }
    pub fn can_crit(&self, i: usize, actor: usize) -> bool {
        self.targetable(i) && self.b().stage.can_crit(self.b(), i, actor)
    }
    /// Included automatically in ordinary Break packets. Only add this
    /// manually for a separate damage formula such as Super Break.
    pub fn break_effect_bonus(&self, actor: usize) -> f64 {
        self.b().stage.break_effect_bonus(self.b(), actor)
    }
    pub fn ally_atk_ratio(&self, actor: usize) -> f64 {
        self.b().stage.ally_atk_ratio(self.b(), actor)
    }
    pub fn ally_hp_limit(&self, actor: usize) -> f64 {
        self.b().stage.ally_hp_limit(self.b(), actor).clamp(0., 1.)
    }
    pub fn ally_def_ratio(&self, actor: usize) -> f64 {
        self.b().stage.ally_def_ratio(self.b(), actor)
    }
    pub fn ally_speed_ratio(&self, actor: usize) -> f64 {
        self.b().stage.ally_speed_ratio(self.b(), actor)
    }
    /// Before the turn, false blocks the actor's interrupts. Test again
    /// after on_player_turn_start: a false result on a normal turn means
    /// the host must reset the gauge and tick end effects without a command.
    pub fn can_act(&self, actor: usize) -> bool {
        actor < 4 && self.b().stage.can_act(self.b(), actor)
    }
    pub fn ally_dmg_bonus(&self, actor: usize) -> f64 {
        self.b().stage.ally_dmg_bonus(self.b(), actor)
    }
    pub fn ally_err_bonus(&self, actor: usize) -> f64 {
        self.b().stage.ally_err_bonus(self.b(), actor)
    }
    /// Excludes player and Aha clocks. Returns relative AV distance.
    pub fn next_event(&self) -> Option<BoardClock> {
        let b = self.b();
        if !b.stop.is_empty() || b.victory || b.change_bar {
            return None;
        }
        let enemies = b
            .enemies
            .iter()
            .enumerate()
            .filter(|(_, e)| !e.dead())
            .map(|(i, e)| {
                (
                    BoardClock {
                        dt: (e.gauge / b.enemy_speed(i)).max(0.),
                        enemy: Some(i),
                        event: None,
                    },
                    200 + i,
                )
            });
        let events = b.event_clocks.iter().enumerate().filter_map(|(i, clock)| {
            let (gauge, speed) = (*clock)?;
            (speed > 0.).then_some((
                BoardClock {
                    dt: (gauge / speed).max(0.),
                    enemy: None,
                    event: Some(i),
                },
                if i == 1 { 240 } else { 250 + i },
            ))
        });
        enemies
            .chain(events)
            .min_by(|(x, a), (y, c)| x.dt.total_cmp(&y.dt).then(a.cmp(c)))
            .map(|(clock, _)| clock)
    }
    /// Advance enemy clocks only. Caller must respect the strict <150 deadline.
    pub fn advance(&mut self, dt: f64) {
        let b = self.board.as_mut().expect("outside callback");
        if !dt.is_finite() || dt < 0. {
            b.interrupt("Invalid stage clock step");
            return;
        }
        if b.av + dt >= 150. - 1e-8 {
            b.av = 150.;
            b.interrupt("Cycle expired");
            return;
        }
        b.av += dt;
        for i in 0..b.enemies.len() {
            if b.enemies[i].dead() {
                continue;
            }
            let speed = b.enemy_speed(i);
            b.enemies[i].gauge = (b.enemies[i].gauge - speed * dt).max(0.);
        }
        for (gauge, speed) in b.event_clocks.iter_mut().flatten() {
            *gauge = (*gauge - dt * *speed).max(0.);
        }
    }
}

impl BoardTurn<'_, '_> {
    /// One enemy bounce of a neutral Aha Instant. The party owns the roll,
    /// mitigation and ally bounces. Use settle_kills and after_aha once the
    /// sequence is complete. The event actor earns no kill Energy.
    pub fn neutral_aha_damage(&mut self, i: usize, damage: f64) {
        if i >= self.b.enemies.len() || !damage.is_finite() || damage < 0. {
            self.b.interrupt("Invalid neutral Aha packet");
        } else if self.b.stop.is_empty() {
            self.b.subtract(i, damage, -1);
        }
    }
    pub fn resolve(&mut self, event: BoardClock) {
        let b = &mut *self.b;
        if !b.stop.is_empty() || b.victory {
            return;
        }
        if let Some(i) = event.enemy {
            if b.enemies.get(i).is_none_or(|e| e.dead() || e.gauge > 1e-5) {
                b.interrupt("Enemy clock is not ready");
                return;
            }
            if !self.afflictions.skip_turn(b, i) {
                b.enemy_turn(i);
            }
        } else if let Some(i) = event.event {
            let Some((gauge, speed)) = b.event_clocks[i] else {
                b.interrupt("Stage clock was cancelled");
                return;
            };
            if gauge > 1e-5 || speed <= 0. {
                b.interrupt("Stage clock is not ready");
                return;
            }
            b.event_clocks[i] = Some((10000., speed));
            b.stage.clock_event(b, i);
        }
    }
    /// Resolve only forced battle events due right now, e.g. Lysisgenesis
    /// before player entry attacks. Leave ordinary monster turns pending.
    pub fn resolve_due_clocks(&mut self) {
        for _ in 0..16 {
            if !self.b.stop.is_empty() {
                return;
            }
            let next = self
                .b
                .event_clocks
                .iter()
                .enumerate()
                .filter(|(_, e)| e.is_some_and(|(g, s)| s > 0. && g <= 1e-5))
                .map(|(i, _)| i)
                .min_by_key(|&i| if i == 1 { 240 } else { 250 + i });
            let Some(i) = next else { return };
            self.resolve(BoardClock {
                dt: 0.,
                enemy: None,
                event: Some(i),
            });
        }
        self.b.interrupt("Too many consecutive stage events");
    }
    pub fn before_hit(&mut self, i: usize, actor: usize, tag: &str) {
        if actor < 4 && self.b.enemies.get(i).is_some_and(|e| !e.dead()) {
            self.b.stage.before_hit(self.b, i, actor, tag);
        }
    }
    /// Must follow before_hit. Calls after_hit and any on_break. Death
    /// settlement, after_attack and phase change are explicit calls.
    pub fn hit(&mut self, packet: HitPacket<'_>) -> HitResult {
        let b = &mut *self.b;
        let HitPacket {
            actor,
            target: i,
            element,
            tag,
            elation,
            damage,
            toughness,
            ignore_weakness,
            break_effect,
            break_mitigation,
        } = packet;
        let mut result = HitResult::default();
        if actor >= 4
            || !damage.is_finite()
            || !toughness.is_finite()
            || !break_effect.is_finite()
            || !break_mitigation.is_finite()
        {
            b.interrupt("Invalid player hit");
            return result;
        }
        if !b.stop.is_empty() || b.enemies.get(i).is_none_or(|e| e.dead()) {
            return result;
        }
        let hp = b.enemies[i].hp;
        let barrier = b.stage.barrier(b);
        let locked = b.enemies[i].locked;
        let actual = if tag == "true" {
            b.stage.on_true_packet(b, i, actor, damage.max(0.))
        } else {
            b.stage.on_packet(b, i, actor, damage.max(0.), elation)
        };
        b.direct_damage(i, actual, actor as i32);
        let e = &mut b.enemies[i];
        if toughness > 0.
            && !locked
            && !e.dead()
            && !e.broken()
            && (ignore_weakness || e.data.weak.contains(&element))
        {
            e.toughness = (e.toughness - toughness).max(0.);
            if e.broken() {
                result.broke = true;
                e.gauge += 2500.;
                let scale = match element {
                    Physical | Fire => 2.,
                    Wind => 1.5,
                    Quantum | Imaginary => 0.5,
                    _ => 1.,
                };
                let tough_mult = 0.5 + e.data.toughness / 40.;
                let be = break_effect + b.stage.break_effect_bonus(b, actor);
                let strength = 3767.5535 * (1. + be) * break_mitigation;
                result.break_damage = strength * scale * tough_mult;
                let actual = b.stage.on_packet(b, i, actor, result.break_damage, false);
                b.direct_damage(i, actual, actor as i32);
                self.afflictions.apply(b, &packet, be);
                b.stage.on_break(b, i, actor, element);
            }
        }
        b.stage.after_hit(b, i, actor, tag, damage);
        result.hp_loss = (hp - b.enemies[i].hp).max(0.);
        result.barrier_loss = (barrier - b.stage.barrier(b)).max(0.);
        result.killed = b.enemies[i].dead();
        result
    }
    pub fn settle_kills(&mut self) {
        self.b.settle_kills();
    }
    pub fn cleanse(&mut self, actor: usize) -> bool {
        actor < 4 && self.b.stage.cleanse(self.b, actor)
    }
    pub fn after_attack(&mut self, actor: usize, targets: &[usize], tag: &str) {
        if actor >= 4 || targets.iter().any(|&i| i >= self.b.enemies.len()) {
            self.b.interrupt("Invalid attack target");
            return;
        }
        let mut unique = Vec::with_capacity(targets.len());
        for &i in targets {
            if !unique.contains(&i) {
                unique.push(i)
            }
        }
        self.afflictions.after_attack(&unique);
        self.b.stage.after_attack(self.b, actor, &unique, tag);
    }
    pub fn on_aha(&mut self) {
        self.b.stage.on_aha(self.b)
    }
    pub fn after_aha(&mut self) {
        self.b.stage.after_aha(self.b)
    }
    /// The host applies pl_per_ult itself in the kit's Ultimate sequence.
    pub fn on_ultimate(&mut self, actor: usize) {
        self.b.stage.on_ultimate(self.b, actor)
    }
    pub fn on_skill(&mut self, actor: usize) {
        self.b.stage.on_skill(self.b, actor)
    }
    /// Hosts with no separate Phase1 listeners can resolve both steps together.
    pub fn on_player_turn_start(&mut self, actor: usize, extra: bool) {
        self.begin_player_turn(actor, extra);
        if !extra {
            self.expire_turn_control(actor);
        }
    }
    pub fn begin_player_turn(&mut self, actor: usize, extra: bool) {
        self.b.stage.on_player_turn_start(self.b, actor, extra)
    }
    pub fn expire_turn_control(&mut self, actor: usize) {
        self.b.stage.expire_turn_control(self.b, actor)
    }
    pub fn on_player_turn_end(&mut self, actor: usize, extra: bool) {
        self.b.stage.on_player_turn_end(self.b, actor, extra)
    }
    /// Call after settling attacks. Performs at most one bar or wave change.
    /// NewWave resets board AV to zero. Caller resets its own gauges and AV.
    pub fn finish(&mut self) -> BoardOutcome {
        let b = &mut *self.b;
        b.settle_kills();
        if !b.stop.is_empty() {
            return BoardOutcome::Stopped(b.stop.clone());
        }
        if b.change_bar {
            self.afflictions.reset_bar();
            b.next_bar();
            return BoardOutcome::NewPhase;
        }
        if b.stage.foes_finished(b) {
            if b.wave == 1 {
                *self.afflictions = Afflictions::default();
                b.start_wave(2);
                return BoardOutcome::NewWave;
            }
            b.victory = true;
            return BoardOutcome::Victory;
        }
        BoardOutcome::Ongoing
    }
}
