//! Dahlia's stance recorder, weakness implants and Dance Partners.
//! Fixed Toughness loss runs ahead of the whole-attack Super Break conversion.
use super::*;

#[derive(Clone, Default, Debug)]
pub(crate) struct Dahlia {
    pub zone: u8,
    pub ready: bool,
    pub partner: Option<usize>,
    pub casts: i32,
    cone_partner: Option<usize>,
    cone_ready: bool,
    entry: bool,
    shared: f64,
    pub funeral: [u8; 4],
    pub espouse: [u8; 4],
    pub e4: Vec<u8>,
    pub wilt: Vec<u8>,
    pub gear: Vec<u8>,
    used: Vec<bool>,
    pub marks: Vec<usize>,
    stance: [Vec<f64>; 4],
}

impl State {
    pub(super) fn setup_dahlia(&mut self) {
        if self.moc.is_none() {
            self.dahlia_resize(5);
        }
        self.summer.dahlia.ready = true;
        self.summer.dahlia.cone_ready = self.u(DAHLIA).lc == 23050;
    }
    fn dahlia_resize(&mut self, size: usize) {
        let d = &mut self.summer.dahlia;
        d.e4.resize(size, 0);
        d.wilt.resize(size, 0);
        d.gear.resize(size, 0);
        d.used.resize(size, false);
        for hits in &mut d.stance {
            hits.resize(size, 0.);
        }
    }
    pub(crate) fn dahlia_spawns(&mut self, old: usize, size: usize) {
        self.dahlia_resize(size);
        if old == 0 {
            self.dahlia_phase();
        } else if self.eid(DAHLIA) >= 2 {
            for t in old..size {
                self.wilt(t, self.u(DAHLIA).rank(2, 1) as u8, false);
            }
        }
    }
    pub(crate) fn dahlia_bar(&mut self) {
        let d = &mut self.summer.dahlia;
        d.e4[0] = 0;
        d.wilt[0] = 0;
        d.gear[0] = 0;
        d.used[0] = false;
        for hits in &mut d.stance {
            hits[0] = 0.;
        }
        if self.eid(DAHLIA) >= 2 {
            self.wilt(0, self.u(DAHLIA).rank(2, 1) as u8, false);
        }
    }
    fn dancer(&self, i: usize) -> bool {
        i == DAHLIA || self.summer.dahlia.partner == Some(i)
    }
    fn break_effect(&self, i: usize) -> f64 {
        self.u(i).be + self.mods(i, None, "panel").be
    }
    fn find_partner(&self) -> Option<usize> {
        SLOTS
            .filter(|&i| i != DAHLIA && self.hp[i] > 0.)
            .reduce(|a, b| {
                if self.break_effect(b) > self.break_effect(a) {
                    b
                } else {
                    a
                }
            })
    }
    pub(crate) fn dahlia_replace(&mut self, i: usize) {
        if self.dancer(i) {
            self.summer.dahlia.partner = self.find_partner();
        }
    }
    pub(super) fn dahlia_entry(&mut self) {
        let first = if self.cfg.starter != DAHLIA {
            Some(self.cfg.starter)
        } else {
            self.find_partner()
        };
        self.summer.dahlia.partner = first;
        self.summer.dahlia.cone_partner = first;
        self.energy(DAHLIA, self.p(DAHLIA, 4, 3), 0.);
        self.summer.dahlia.shared =
            self.u(DAHLIA).t(101, 0) * self.break_effect(DAHLIA) + self.u(DAHLIA).t(101, 2);
        for i in SLOTS {
            if i != DAHLIA {
                self.summer.dahlia.funeral[i] = self.u(DAHLIA).t(101, 1) as u8;
            }
        }
        if self.cfg.tech[DAHLIA] && matches!(self.cfg.dimension, -1 | 2) {
            self.summer.dahlia.zone = self.p(DAHLIA, 2, 1) as u8;
            self.summer.dahlia.entry = true;
        }
        if self.moc.is_none() && self.eid(DAHLIA) >= 2 {
            self.wilt(KING, self.u(DAHLIA).rank(2, 1) as u8, false);
        }
    }
    pub(super) fn dahlia_opening_end(&mut self) {
        if !self.summer.dahlia.entry {
            return;
        }
        let i = self.cfg.starter;
        if self.moc.is_some() {
            // A non-attacking technique opener uses its normal entrance hit.
            for t in self.live() {
                if self.wave_weakness(t, self.u(i).elem)
                    && !self.board().unwrap().enemies()[t].locked
                {
                    let amount = 10. * (1. + self.mods(i, Some(t), "tech").wbe);
                    self.fixed(i, t, amount);
                    let held = std::mem::take(&mut self.summer.dahlia.stance[i][t]);
                    self.super_break(i, t, held, self.p(DAHLIA, 7, 1));
                }
            }
            self.summer.dahlia.entry = false;
            return;
        }
        if self.summer.dahlia.stance[i][KING] == 0. && self.wave_weakness(KING, self.u(i).elem) {
            let amount = 10. * (1. + self.mods(i, Some(KING), "tech").wbe);
            let was_broken = self.boss.broken;
            self.apply(KING, 0., amount, false, i, false);
            self.dahlia_record(i, KING, amount, was_broken, true, "tech");
        }
        let held = std::mem::take(&mut self.summer.dahlia.stance[i][KING]);
        self.super_break(i, KING, held, self.p(DAHLIA, 7, 1));
        self.summer.dahlia.entry = false;
    }
    pub(super) fn dahlia_after_entry(&mut self) {
        if self.eid(DAHLIA) >= 2 {
            for t in 1..=self.adds.len() {
                self.wilt(t, self.u(DAHLIA).rank(2, 1) as u8, false);
            }
        }
        self.summer.dahlia.entry = false;
    }
    pub(crate) fn dahlia_phase(&mut self) {
        let d = &mut self.summer.dahlia;
        for hits in &mut d.stance {
            hits.fill(0.);
        }
        d.used.fill(false);
        d.marks.clear();
        d.e4.fill(0);
        d.wilt.fill(0);
        d.gear.fill(0);
        if self.eid(DAHLIA) >= 2 {
            for t in self.live() {
                self.wilt(t, self.u(DAHLIA).rank(2, 1) as u8, false);
            }
        }
    }
    fn wilt(&mut self, t: usize, turns: u8, ult: bool) {
        let d = &mut self.summer.dahlia;
        d.wilt[t] = d.wilt[t].max(turns);
        if ult || self.acting == DAHLIA {
            if !d.marks.contains(&t) {
                d.marks.push(t);
            }
        }
        if d.cone_ready {
            d.cone_ready = false;
            self.spend(DAHLIA, 1, false);
        }
        self.summer.dahlia.espouse[DAHLIA] =
            self.u(DAHLIA).t(103, 3) as u8 + u8::from(self.normal_owner == DAHLIA);
    }
    pub(crate) fn wave_weakness(&self, t: usize, e: Elem) -> bool {
        if let Some(b) = self.board() {
            if b.enemies()[t].data.weak.contains(&e.element()) {
                return true;
            }
        } else if t == KING && e.weak()
            || t != KING && self.adds[t - 1].disheartened && self.adds[t - 1].elem == e
        {
            return true;
        }
        self.summer.dahlia.wilt[t] > 0 && (0..4).any(|j| self.dancer(j) && self.u(j).elem == e)
    }
    fn super_break(&mut self, i: usize, t: usize, amount: f64, ratio: f64) {
        if amount == 0. || ratio <= 0. {
            return;
        }
        let bonus = self.board().map_or(0., |b| b.break_effect_bonus(i));
        let flat = 3767.5535 * amount / 10. * (1. + self.break_effect(i) + bonus) * ratio;
        self.hit(
            i,
            t,
            Hit {
                flat: Some(flat),
                ..Hit::new("break", 0., 0.)
            },
        );
    }
    pub(crate) fn dahlia_record(
        &mut self,
        i: usize,
        t: usize,
        amount: f64,
        was_broken: bool,
        matched: bool,
        tag: &str,
    ) {
        if matches!(tag, "break" | "additional")
            || !was_broken && !(self.summer.dahlia.zone > 0 && matched)
        {
            return;
        }
        if !self.dancer(i) && self.eid(DAHLIA) < 1 {
            return;
        }
        self.summer.dahlia.stance[i][t] += amount;
        if i == DAHLIA && tag == "fua" {
            self.super_break(i, t, amount, self.p(DAHLIA, 4, 2));
        }
    }
    fn fixed(&mut self, i: usize, t: usize, n: f64) {
        if self
            .board()
            .is_some_and(|b| !b.targetable(t) || b.enemies()[t].locked)
        {
            return;
        }
        let was = self
            .board()
            .map_or(t == KING && self.boss.broken, |b| b.enemies()[t].broken());
        self.apply(t, 0., n, false, i, false);
        self.dahlia_record(i, t, n, was, true, "fixed");
    }
    fn e1_fixed(&mut self, i: usize, t: usize) {
        if self.summer.dahlia.used[t] {
            return;
        }
        let max = if let Some(b) = self.board() {
            if !b.targetable(t) || b.enemies()[t].locked {
                return;
            }
            b.enemies()[t].data.toughness
        } else {
            if t == KING && self.protected() && !self.boss.broken
                || t != KING && self.adds[t - 1].field
            {
                return;
            }
            if t == KING {
                self.boss.max_tough
            } else {
                160.
            }
        };
        self.summer.dahlia.used[t] = true;
        let u = self.u(DAHLIA);
        let chunk = (u.rank(1, 0) * max).clamp(u.rank(1, 1), u.rank(1, 2));
        self.fixed(i, t, chunk);
    }
    pub(super) fn dahlia_attack_end(&mut self, i: usize, targets: &[usize]) {
        let partner = self.dancer(i);
        let marks = if i == DAHLIA {
            std::mem::take(&mut self.summer.dahlia.marks)
        } else {
            Vec::new()
        };
        let opener = self.summer.dahlia.entry && i == self.cfg.starter;
        if opener {
            self.summer.dahlia.entry = false;
        }
        if partner
            && i != DAHLIA
            && self.summer.dahlia.ready
            && self.can_act(DAHLIA)
            && !self.live().is_empty()
        {
            self.summer.dahlia.ready = false;
            self.q.request(Act::new("dance", DAHLIA, -1));
        }
        // The only multi-hit non-AoE attack is Dance, which has already
        // reduced its target list to first contact per enemy.
        for &t in targets {
            if partner && self.eid(DAHLIA) >= 1 {
                self.e1_fixed(i, t);
            }
            if marks.contains(&t) {
                self.fixed(i, t, self.u(DAHLIA).t(103, 4));
            }
        }
        if !marks.is_empty() {
            let max = self.u(i).max_energy;
            let remaining = (max * self.u(DAHLIA).t(103, 0) - self.energy[i]).max(0.);
            self.energy(i, 0., remaining.min(max * self.u(DAHLIA).t(103, 1)));
        }
        let mut ratio = if partner || self.eid(DAHLIA) >= 1 {
            self.p(DAHLIA, 4, 4)
        } else {
            0.
        };
        if partner && self.eid(DAHLIA) >= 1 {
            ratio += self.u(DAHLIA).rank(1, 3);
        }
        for &t in targets {
            let amount = std::mem::take(&mut self.summer.dahlia.stance[i][t]);
            self.super_break(i, t, amount, ratio);
            if opener {
                self.super_break(i, t, amount, self.p(DAHLIA, 7, 1));
            }
        }
        self.summer.dahlia.stance[i].fill(0.);
    }
    pub(super) fn dahlia_dance(&mut self) {
        let live = self.live();
        if live.is_empty() {
            self.summer.dahlia.ready = true;
            return;
        }
        let mut count = self.p(DAHLIA, 4, 1) as usize;
        if self.eid(DAHLIA) >= 4 {
            count += self.u(DAHLIA).rank(4, 2) as usize;
            for &t in &live {
                self.summer.dahlia.e4[t] =
                    self.summer.dahlia.e4[t].max(self.u(DAHLIA).rank(4, 1) as u8);
            }
        }
        if self.summer.dahlia.casts % self.u(DAHLIA).t(102, 0) as i32 == 0 {
            self.spend(DAHLIA, 1, false);
        }
        self.summer.dahlia.casts += 1;
        if self.eid(DAHLIA) >= 6 {
            let adv = 10000. * self.u(DAHLIA).rank(6, 1);
            self.adv(DAHLIA, adv);
            if let Some(j) = self.summer.dahlia.partner {
                self.adv(j, adv);
            }
        }
        self.city_followup(DAHLIA);
        let mut targets = Vec::new();
        for _ in 0..count {
            let t = self.bounce(&live);
            if !targets.contains(&t) {
                targets.push(t);
            }
            self.energy(DAHLIA, 2., 0.);
            self.hit(
                DAHLIA,
                t,
                Hit {
                    limbo: true,
                    ..Hit::new("fua", self.p(DAHLIA, 4, 0), 3.)
                },
            );
        }
        self.finish(DAHLIA, &targets, "fua", false, false);
        self.actor_event(DAHLIA, "Dance Partners follow-up", -1, false);
    }
    pub(super) fn dahlia_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.basic(DAHLIA, a.2);
            return;
        }
        self.spend(DAHLIA, -1, false);
        self.energy(DAHLIA, 30., 0.);
        self.summer.dahlia.zone = self.p(DAHLIA, 2, 1) as u8;
        let targets = self.blast(a.2);
        for &t in &targets {
            self.hit(DAHLIA, t, Hit::new("skill", self.p(DAHLIA, 2, 0), 10.));
        }
        self.finish(DAHLIA, &targets, "skill", true, false);
    }
    pub(super) fn dahlia_ult(&mut self) {
        self.pay_ult(DAHLIA);
        self.summer.dahlia.cone_ready = self.u(DAHLIA).lc == 23050;
        let live = self.live();
        if live.is_empty() {
            return;
        }
        for &t in &live {
            self.wilt(t, self.p(DAHLIA, 3, 1) as u8, true);
        }
        for &t in &live {
            self.hit(
                DAHLIA,
                t,
                Hit::new("ult", self.p(DAHLIA, 3, 0) / live.len() as f64, 20.),
            );
        }
        self.finish(DAHLIA, &live, "ult", false, false);
    }
    fn apply_cone_debuff(&mut self, t: usize, chance: f64, duration: u8) {
        if !self.alive(t) {
            return;
        }
        let res = self.board().map_or_else(
            || if t == KING { 0.4 } else { 0.3 },
            |b| b.enemies()[t].data.effect_res,
        );
        let rate = chance * (1. + self.u(DAHLIA).ehr) * (1. - res);
        if rate >= 1. || self.rng.random() < rate {
            self.summer.dahlia.gear[t] = duration;
        }
    }
    // Resolution checks each hit until the target is Ensnared. Holiday
    // checks once per affected enemy after the entire attack.
    pub(crate) fn dahlia_cone_hit(&mut self, t: usize) {
        let u = self.u(DAHLIA);
        if u.lc == 21015 && self.summer.dahlia.gear[t] == 0 {
            self.apply_cone_debuff(t, u.cone[0], u.cone[2] as u8);
        }
    }
    pub(crate) fn dahlia_cone_attack(&mut self, targets: &[usize]) {
        let u = self.u(DAHLIA);
        if u.lc != 21061 {
            return;
        }
        let (chance, duration) = (u.cone[1], u.cone[3] as u8);
        for (index, &t) in targets.iter().enumerate() {
            if !targets[..index].contains(&t) {
                self.apply_cone_debuff(t, chance, duration);
            }
        }
    }
    pub(super) fn dahlia_mods(&self, m: &mut Mods, i: usize, t: Option<usize>, tag: &str) {
        let d = &self.summer.dahlia;
        let u = self.u(DAHLIA);
        if d.zone > 0 {
            m.wbe = u.p(2, 2);
        }
        if d.funeral[i] > 0 {
            m.be = d.shared;
        }
        if d.espouse[i] > 0 {
            m.spd += u.t(103, 2);
        }
        if u.eid >= 2 {
            m.pen += u.rank(2, 0);
        }
        if u.eid >= 6 && self.dancer(i) {
            m.be += u.rank(6, 0);
        }
        if let Some(t) = t {
            if d.gear[t] > 0 {
                match u.lc {
                    21015 => m.ignore += u.cone[1],
                    21061 => m.vuln += u.cone[2],
                    _ => {}
                }
            }
            if d.wilt[t] > 0 {
                if u.lc == 21044 && i == DAHLIA {
                    m.cd += u.cone[1];
                }
                m.ignore += u.p(3, 2);
            }
            if d.e4[t] > 0 {
                m.vuln += u.rank(4, 0);
            }
        }
        if u.lc == 23050 && tag == "break" && (i == DAHLIA || d.cone_partner == Some(i)) {
            m.final_mult = u.cone[1];
        }
    }
}
