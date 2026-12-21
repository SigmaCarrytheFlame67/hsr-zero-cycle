//! Host callbacks during enemy attacks. No callback may advance the board.
use super::*;

impl State {
    fn short_name(&self, i: usize) -> &'static str {
        match self.role(i) {
            Role::Archer => "Archer",
            Role::Rin => "Rin",
            Role::Tribbie => "Tribbie",
            Role::Dhil => "Imbibitor Lunae",
            Role::Sparkle => "Sparkle",
            Role::Tingyun => "Tingyun",
            Role::Huohuo => "Huohuo",
            Role::Pela => "Pela",
            Role::RuanMei => "Ruan Mei",
            Role::Welt => "Welt",
            Role::Saber => "Saber",
            Role::Gilgamesh => "Gilgamesh",
            Role::Cerydra => "Cerydra",
            Role::Seele => "Seele",
            Role::Acheron => "Acheron",
            Role::Ashveil => "Ashveil",
        }
    }
    pub(crate) fn moc_cleanse(&mut self, i: usize) -> bool {
        if self.board().is_none() {
            return false;
        }
        let clean = self.on_board(|t| t.cleanse(i));
        if clean && self.events.is_some() {
            self.moc
                .as_mut()
                .unwrap()
                .notes
                .push(format!("Cleansed {}", self.cfg.actors[i].name));
        }
        clean
    }
}
impl PartyHost for State {
    fn rng(&mut self) -> &mut PyRng {
        &mut self.rng
    }
    fn view(&self) -> PartyView {
        PartyView {
            hp: self.hp,
            max_hp: self.max_hp,
            energy: self.energy,
            max_energy: std::array::from_fn(|i| self.u(i).energy_cap),
            base_atk: std::array::from_fn(|i| self.u(i).base_atk),
            aggro: std::array::from_fn(|i| {
                if self.hp[i] > 0. {
                    self.u(i).aggro * (1. + self.mods(Query::panel(i)).aggro).max(0.)
                } else {
                    0.
                }
            }),
            names: std::array::from_fn(|i| self.short_name(i)),
            points: self.points,
        }
    }
    fn receive(&mut self, h: IncomingHit) {
        if self.wiped || self.cleared {
            return;
        }
        let i = h.slot;
        self.first_hit.get_or_insert(i);
        if self.events.is_some() {
            self.targets.push(i);
        }
        self.with_err(i, h.energy, 0., h.err_bonus);
        let m = self.mods(Query::panel(i));
        let u = self.u(i);
        let defense = (u.defense + u.base_def * (m.def + h.def_ratio) + m.flat_def).max(0.);
        let c = h.defense_constant;
        let amount = h.raw * c / (c + defense) * (1. - m.dr).max(0.) * (1. + h.vulnerability);
        let source = self.moc.as_ref().unwrap().active_foe;
        self.take_hit(i, source, amount);
    }
    fn is_elation(&self, slot: usize) -> bool {
        self.u(slot).path == "Elation"
    }
    fn cc_immune(&self, slot: usize) -> bool {
        self.moc.as_ref().unwrap().protected[slot]
    }
    fn controlled(&mut self, _slot: usize) {
        let m = self.moc.as_mut().unwrap();
        if m.firewall {
            m.firewall = false;
            m.pending = true;
        }
    }
    fn gain_energy(&mut self, i: usize, base: f64, fixed: f64, bonus: f64) {
        self.with_err(i, base, fixed, bonus);
    }
    fn enemy_defeated(&mut self, actor: usize, target: usize, _bonus: f64) {
        self.converging = true;
        self.moc.as_mut().unwrap().deaths.push((actor, target));
    }
    fn advance_ally(&mut self, i: usize, amount: f64) {
        self.adv(i, amount)
    }
    fn set_hp(&mut self, i: usize, hp: f64) {
        let old = self.hp[i];
        self.hp[i] = hp.clamp(0., self.max_hp[i]);
        self.emit(Event::Hp {
            actor: i,
            source: NO_ACTOR,
            delta: self.hp[i] - old,
        });
    }
    fn set_energy(&mut self, i: usize, energy: f64) {
        let delta = energy - self.energy[i];
        self.with_err(i, 0., delta, 0.);
    }
    fn points(&mut self, delta: i32) {
        if delta > 0 {
            self.pl(delta)
        } else {
            self.points = (self.points + delta).max(0)
        }
    }
    fn effect_res(&self, i: usize) -> f64 {
        self.u(i).res
    }
    fn effect_hit_rate(&self, i: usize) -> f64 {
        self.u(i).ehr + self.mods(Query::panel(i)).ehr
    }
    fn break_tick(&mut self, actor: usize, target: usize, damage: f64, hp_loss: f64, _max_hp: f64) {
        self.damage += damage;
        if self.tracing() {
            self.moc.as_mut().unwrap().hits.push(json!({"actor":actor,"target":target,"kind":"break tick","damage":damage,"hp_loss":hp_loss}));
        }
    }
    fn stage_note(&mut self, message: &str) {
        if self.events.is_some() {
            self.moc.as_mut().unwrap().notes.push(message.to_owned());
        }
    }
}
