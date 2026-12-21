//! Aventurine • Waveflair, Robin • Summeretto, The Dahlia and Aeon ★ Aha.
//! These three kit listeners fire in party order. The stage and the Aha
//! Instant use the same queue and actor clocks as the other two teams.
use super::*;

mod aeon;
mod aventurine;
mod dahlia;
mod robin;
use aeon::Aeon;
use aventurine::Aventurine;
use dahlia::Dahlia;
use robin::Robin;

#[derive(Clone, Default, Debug)]
pub(crate) struct Summer {
    pub avent: Aventurine,
    pub robin: Robin,
    pub dahlia: Dahlia,
    pub aha: Aeon,
}

impl State {
    pub(crate) fn setup_summer(&mut self) {
        self.setup_aeon();
        self.setup_aventurine();
        self.setup_dahlia();
        self.setup_robin();
    }
    // MEquip_23064_Main.OnEnterBattle, priority -80. Unlike Robin's
    // signature, this callback has no WaveCount == 1 predicate.
    fn summer_rides_the_surf(&mut self) {
        if self.u(WAVE).lc == 23064 {
            self.spend(WAVE, 1, false);
        }
    }
    pub(crate) fn summer_entry(&mut self) {
        self.summer_rides_the_surf();
        self.robin_entry();
        self.dahlia_entry();
    }
    pub(crate) fn summer_opening(&mut self) {
        self.adv(AHA, 3000.);
        if self.cfg.tech[AHA] && matches!(self.cfg.dimension, -1 | 3) {
            self.q.enqueue(Act::new("instant", AHA, 20));
        }
        for i in [WAVE, AHA] {
            self.add_cb(i, 20., false);
        }
        self.add_pl(2, false, false);
        if self.cfg.starter == WAVE && self.cfg.tech[WAVE] {
            self.avent_opening();
        }
        self.dahlia_opening_end();
    }
    pub(crate) fn summer_after_entry(&mut self) {
        self.dahlia_after_entry();
    }
    pub(crate) fn summer_wave(&mut self) {
        self.summer_new_turn();
        self.summer_rides_the_surf();
        self.robin_wave();
    }
    pub(crate) fn summer_targets(&self, i: usize) -> Vec<i32> {
        if i == ROBIN {
            SLOTS
                .filter(|&k| k != ROBIN && self.hp[k] > 0.)
                .map(|k| k as i32)
                .collect()
        } else {
            vec![i as i32]
        }
    }
    pub(crate) fn summer_actions(&self, i: usize, out: &mut Vec<Act>) {
        if i == ROBIN && self.summer.robin.fever {
            return;
        }
        if i == AHA && self.sp > 0 {
            out.extend(
                SLOTS
                    .filter(|&j| j != AHA && self.hp[j] > 0.)
                    .map(|j| Act::new("skill", i, j as i32)),
            );
        }
        out.extend(self.t_codes().into_iter().map(|t| Act::new("basic", i, t)));
        if self.sp > 0 {
            match i {
                DAHLIA => out.extend(self.t_codes().into_iter().map(|t| Act::new("skill", i, t))),
                WAVE | ROBIN => out.push(Act::new("skill", i, -1)),
                _ => {}
            }
        }
    }
    pub(crate) fn summer_act(&mut self, a: Act) {
        match a.slot() {
            WAVE => self.avent_act(a),
            ROBIN => self.robin_act(a),
            DAHLIA => self.dahlia_act(a),
            AHA => self.aha_act(a),
            _ => unreachable!(),
        }
    }
    pub(crate) fn summer_ult(&mut self, a: Act) {
        match a.slot() {
            WAVE => self.avent_ult(),
            ROBIN => self.robin_ult(a.2 as usize),
            DAHLIA => self.dahlia_ult(),
            AHA => self.aha_ult(),
            _ => unreachable!(),
        }
    }
    pub(crate) fn summer_resolve(&mut self, a: Act) {
        match a.0 {
            "fever" => self.robin_fever(),
            "dance" => self.dahlia_dance(),
            "cheers" => self.avent_resolve(),
            "emanator" => self.aha_emanator(),
            "aha_crit" => self.aha_crit(),
            _ => unreachable!(),
        }
    }
    pub(crate) fn summer_after(&mut self, i: usize) {
        if i != WAVE {
            self.avent_a6();
        }
        self.summer.dahlia.marks.clear();
    }
    pub(crate) fn summer_attack(&mut self, i: usize, tag: &str, targets: &[usize]) {
        let summon = tag == "summon";
        if i != WAVE {
            self.avent_ally_attack(tag);
        }
        self.bird_attack_end(i, summon);
        if !summon {
            self.dahlia_attack_end(i, targets);
        }
    }
    pub(crate) fn summer_hit(&mut self, damage: f64) {
        if let Some(total) = self.summer.aha.instant.as_mut() {
            *total += damage;
        }
        if self.summer.robin.present && self.eid(ROBIN) >= 1 {
            self.summer.robin.tally += self.u(ROBIN).rank(1, 2) * damage.max(0.);
        }
    }
    pub(crate) fn summer_turn_start(&mut self, turn: Turn) {
        self.summer_new_turn();
        if !turn.extra {
            let i = turn.i;
            let count = &mut self.summer.robin.guests[i];
            *count = count.saturating_sub(1);
            if i == DAHLIA {
                self.summer.dahlia.zone = self.summer.dahlia.zone.saturating_sub(1);
                self.summer.dahlia.ready = true;
            }
        }
    }
    fn summer_new_turn(&mut self) {
        let r = &mut self.summer.robin;
        r.spent = false;
        r.sustained = 0;
        r.e2_used = 0;
    }
    fn summer_tick(&mut self, i: usize, retire: bool) {
        let w = &mut self.summer.avent;
        let r = &mut self.summer.robin;
        for timer in [&mut w.gilded[i], &mut w.sunlight[i], &mut r.chord[i].turns] {
            *timer = if retire { 0 } else { timer.saturating_sub(1) };
        }
        if r.chord[i].turns == 0 {
            r.chord[i] = Default::default();
        }
        if i == BIRD {
            self.dream.summon_tick(retire);
            return;
        }
        if i == WAVE {
            w.speed = w.speed.saturating_sub(1);
        }
        if i == ROBIN {
            r.melody = r.melody.saturating_sub(1);
        }
        r.intro[i] = r.intro[i].saturating_sub(1);
        let d = &mut self.summer.dahlia;
        d.funeral[i] = d.funeral[i].saturating_sub(1);
        d.espouse[i] = d.espouse[i].saturating_sub(1);
    }
    pub(crate) fn summer_turn_end(&mut self, turn: Turn) {
        if !turn.extra {
            self.summer_tick(turn.i, false);
            let cd = &mut self.summer.aha.cd[turn.i];
            *cd = cd.saturating_sub(1);
        }
    }
    pub(crate) fn summer_enemy_end(&mut self, t: usize) {
        self.summer_new_turn();
        let d = &mut self.summer.dahlia;
        d.wilt[t] = d.wilt[t].saturating_sub(1);
        d.e4[t] = d.e4[t].saturating_sub(1);
        d.gear[t] = d.gear[t].saturating_sub(1);
    }
    pub(crate) fn summer_mods(&self, i: usize, t: Option<usize>, tag: &str) -> Mods {
        let mut mods = Mods::default();
        self.avent_mods(&mut mods, i);
        self.robin_mods(&mut mods, i);
        self.dahlia_mods(&mut mods, i, t, tag);
        mods
    }
    pub(crate) fn summer_elation(&self, i: usize) -> f64 {
        let mut bonus = self.u(i).elation;
        if self.u(i).planar == 325 {
            bonus += 0.08;
        }
        if i == AHA {
            bonus += if self.spd[i] >= 150. {
                1.50
            } else if self.spd[i] >= 125. {
                1.20
            } else {
                0.
            };
        }
        bonus += self.avent_bonus(i);
        bonus += self.dream.elation(i) + self.cone_elation(i);
        if self.revel.diviner {
            bonus += 0.1;
        }
        if self.summer.aha.emanator == Some(i) {
            bonus += self.p(AHA, 2, 0);
        }
        if self.cfg.buff == Buff::Magic {
            bonus += 0.20;
        }
        bonus
    }
    pub(crate) fn summer_instant(&mut self, fixed: i32) {
        let n = if fixed == 0 {
            self.aha_gauge = 10000.;
            std::mem::take(&mut self.points)
        } else {
            fixed
        };
        self.moc_instant_start();
        self.gear.instant = true;
        self.summer.aha.instant = Some(0.);
        self.summer_new_turn();
        if self.events.is_some() {
            let source = if fixed > 0 { "Technique" } else { "Natural" };
            self.event("Aha", &format!("{source} Instant ({n} PL)"), "", false);
        }
        self.avent_elation(n);
        self.revel.diviner |= self.u(AHA).cavern == 130;
        self.continue_instant();
        self.elation_cone(AHA);
        self.aha_elation(n);
        self.gear.active = None;
        self.gear.instant = false;
        self.summer.aha.instant = None;
        self.moc_instant_end();
        for i in [WAVE, AHA] {
            self.add_cb(i, n as f64, false);
        }
        self.pl(2);
        if fixed == 0 {
            if self.summer.aha.ascend > 0 && n > 0 {
                self.pl((self.faces(AHA, 0) * n as f64) as i32);
            }
            self.summer.aha.threshold = false;
        }
        self.aha_speed -= self.summer.avent.aha_bonus;
        self.summer.avent.aha_bonus = 0.;
        self.event("Aha", "Instant payout", "", false);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn waveflair_instant_bonus_survives_speed_refresh_and_expires_once() {
        let cfg = Config::new(&json!({"team":"waveflair"})).unwrap();
        let mut s = State::new(cfg, 7, false);
        let base = s.aha_speed;
        s.summer.aha.ascend = 1;
        s.refresh();
        for _ in 0..8 {
            s.avent_ally_attack("basic");
        }
        assert_eq!(s.summer.avent.aha_bonus, 200.);
        s.summer.aha.ascend = 0;
        s.refresh();
        assert!((s.aha_speed - base - 200.).abs() < 1e-9);
        s.summer_instant(20);
        // Cheers! can change Waveflair's own SPD in this Instant.
        let (a, b) = (s.spd[WAVE], s.spd[AHA]);
        let next = s.cfg.aha_base + a.max(b) * 0.2 + a.min(b) * 0.1;
        assert!((s.aha_speed - next).abs() < 1e-9);
        assert_eq!(s.summer.avent.aha_bonus, 0.);
    }

    #[test]
    fn summer_rides_the_surf_restores_one_sp_per_wave_and_respects_the_cap() {
        // Remove The Dahlia's signature to isolate the first-wave grant.
        for (cone, bonus) in [("23064", 1), ("21064", 0)] {
            let cfg = Config::new(&json!({"team":"waveflair", "stage":"yabuli",
                "units":[{"cone_id":cone},{},{"cone_id":"21044"},{}],
                "use_tech":[false,false,false,false]}))
            .unwrap();
            let mut s = State::new(cfg, 1, false);
            assert_eq!(s.sp, 3 + bonus);
            s.sp = 1;
            s.summer_wave();
            assert_eq!(s.sp, 1 + bonus);
            s.sp = s.cfg.sp_cap;
            s.summer_wave();
            assert_eq!(s.sp, s.cfg.sp_cap);
        }
    }

    #[test]
    fn wave_transition_emits_surf_sp_before_the_remaining_instant_actions() {
        let r = dispatch(&json!({"team":"waveflair","stage":"yabuli","op":"search",
            "seed":1,"width":1}))
        .unwrap();
        let log = r["events"].as_array().unwrap();
        let split = log
            .iter()
            .position(|row| row["action"] == "Wave 2 begins")
            .unwrap();
        let old = log[split - 1]["sp"].as_u64().unwrap();
        assert!(old < 5);
        assert_eq!(log[split]["sp"], old + 1);
    }

    #[test]
    fn summer_rides_the_surf_does_not_refund_at_king_phase_two() {
        let cfg = Config::new(&json!({"team":"waveflair", "stage":"pompom"})).unwrap();
        let mut s = State::new(cfg, 1, false);
        assert_eq!(s.u(WAVE).lc, 23064);
        s.sp = 1;
        s.boss.hp = 0.;
        s.finish_action();
        assert_eq!(s.phase, 2);
        assert_eq!(s.sp, 1);
    }

    #[test]
    fn dimensions_never_stack() {
        for (requested, aha, dahlia) in [(-1, true, false), (2, false, true), (3, true, false)] {
            let cfg =
                Config::new(&json!({"team":"waveflair","active_dim_slot":requested})).unwrap();
            let s = State::new(cfg, 24, false);
            assert_eq!(s.summer.dahlia.zone > 0, dahlia);
            assert_eq!(s.q.actions.iter().any(|a| a.0 == "instant"), aha);
        }
    }
}
