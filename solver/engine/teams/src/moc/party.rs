//! The board borrows the party only while executing a stage callback.
//! Incoming packets already carry the active enemy DEF and ERR modifiers.
use super::*;

impl PartyHost for State {
    fn rng(&mut self) -> &mut PyRng {
        &mut self.rng
    }
    fn view(&self) -> PartyView {
        PartyView {
            hp: self.hp,
            max_hp: self.max_hp,
            energy: self.energy,
            points: self.points,
            base_atk: std::array::from_fn(|i| self.u(i).base_atk),
            max_energy: std::array::from_fn(|i| self.u(i).max_energy),
            aggro: std::array::from_fn(|i| self.u(i).aggro),
            names: match self.cfg.team {
                Team::SilverWolf => ["Silver Wolf LV.999", "Yao Guang", "Sparxie", "Pearl"],
                Team::Nova => ["Himeko • Nova", "March 7th", "Tribbie", "Tingyun"],
                Team::Waveflair => [
                    "Aventurine • Waveflair",
                    "Robin • Summeretto",
                    "The Dahlia",
                    "Aeon ★ Aha",
                ],
            },
        }
    }
    fn receive(&mut self, hit: IncomingHit) {
        let i = hit.slot;
        self.track_target(i);
        self.energy(i, hit.energy, hit.energy * hit.err_bonus);
        self.cone_energy(i, Some(hit.err_bonus));
        let damage = self.incoming_damage(i, hit);
        self.take_damage(i, damage);
    }
    fn summon_aggro(&self) -> Option<f64> {
        (self.wave() && self.summer.robin.present).then_some(100.)
    }
    fn summon_owner(&self) -> usize {
        ROBIN
    }
    fn summon_name(&self) -> &'static str {
        "Summer Songbirds"
    }
    fn receive_summon(&mut self, hit: IncomingHit) {
        if self.summon_aggro().is_none() {
            return;
        }
        self.track_target(BIRD);
        self.energy(ROBIN, hit.energy, hit.energy * hit.err_bonus);
        self.bird_damage(self.incoming_damage(ROBIN, hit));
    }
    fn advance_summon(&mut self, gauge: f64) {
        if self.wave() && self.summer.robin.present {
            let r = &mut self.summer.robin;
            r.gauge = (r.gauge - gauge).max(0.);
        }
    }
    fn is_elation(&self, i: usize) -> bool {
        self.sw() || self.wave() && matches!(i, WAVE | AHA)
    }
    fn cc_immune(&self, i: usize) -> bool {
        i < 4
            && (self.moc.as_ref().unwrap().protected[i] || self.sw() && i == SW && self.arcade.god)
    }
    fn controlled(&mut self, _i: usize) {
        let m = self.moc.as_mut().unwrap();
        if m.firewall {
            m.firewall = false;
            m.protect_pending = true;
        }
    }
    fn gain_energy(&mut self, i: usize, base: f64, fixed: f64, err_bonus: f64) {
        self.energy(i, base, fixed + base * err_bonus);
        if self.events.is_some() && self.cfg.trace {
            self.moc
                .as_mut()
                .unwrap()
                .gains
                .push(json!([i, base, fixed]))
        }
    }
    fn enemy_killed(&mut self, i: usize, err_bonus: f64) {
        self.converging = true;
        if self.is_nova() {
            self.nova_kill(i, err_bonus);
        }
    }
    fn advance_ally(&mut self, slot: usize, gauge: f64) {
        self.adv(slot, gauge)
    }
    fn set_hp(&mut self, i: usize, hp: f64) {
        self.hp[i] = hp.clamp(0., self.max_hp[i]);
        self.wiped |= self.hp[i] <= 0.;
    }
    fn set_energy(&mut self, i: usize, energy: f64) {
        if !(self.sw() && i == SW || self.wave() && i == AHA) {
            self.energy[i] = energy;
            self.energy(i, 0., 0.);
        }
    }
    fn points(&mut self, n: i32) {
        if n > 0 {
            self.pl(n);
        } else {
            self.points = (self.points + n).max(0);
        }
    }
    fn effect_hit_rate(&self, i: usize) -> f64 {
        self.u(i).ehr
    }
    fn effect_res(&self, i: usize) -> f64 {
        let bonus = if self.sw() && self.pearl.cb > 0. {
            self.u(PE).t(102, 2)
        } else {
            0.
        };
        (self.u(i).res + bonus).min(1.)
    }
    fn break_tick(&mut self, actor: usize, target: usize, damage: f64, hp_loss: f64, max_hp: f64) {
        self.damage += damage;
        self.record_debt(target, hp_loss, max_hp);
        if self.events.is_some() && self.cfg.trace {
            self.moc.as_mut().unwrap().hits.push(json!({"kind":"break_tick","actor":actor,"target":target,"damage":damage,"loss":hp_loss}));
        }
    }
    fn stage_note(&mut self, message: &str) {
        if self.events.is_some() {
            self.moc.as_mut().unwrap().notes.push(message.to_owned());
        }
    }
}

impl State {
    fn incoming_damage(&self, i: usize, hit: IncomingHit) -> f64 {
        let def = (self.live_def(i) + self.u(i).base_def * hit.def_ratio).max(0.);
        hit.raw * (hit.defense_constant / (hit.defense_constant + def)) * (1. + hit.vulnerability)
    }
    pub(super) fn track_target(&mut self, i: usize) {
        self.first_hit.get_or_insert(i);
        if self.events.is_some() {
            self.targets.push(i);
        }
    }
}
