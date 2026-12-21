//! Apocalyptic Shadow IV 420564. Keep fractional bars until display.
use super::*;

const LV_HP: f64 = 236.53471;
const KING_HP: f64 = 32550. * 1.142857 * LV_HP * 2.2;
pub(super) const KING_SPD: f64 = 175.4;
pub(super) const RANGER_SPD: f64 = 158.;
const KING_ATK: f64 = 18. * 36.821384;
const SPAWN_ORDER: [Elem; 4] = [Elem::Fire, Elem::Physical, Elem::Quantum, Elem::Imaginary];

#[derive(Clone, Debug)]
pub(super) struct Boss {
    pub hp: f64,
    pub max: f64,
    pub tough: f64,
    pub max_tough: f64,
    pub stacks: u8,
    pub gauge: f64,
    pub broken: bool,
    pub inherited: bool,
    pub steam: bool,
    pub prep_used: bool,
    pub prep: bool,
    pub dr: f64,
}
impl Boss {
    pub(super) fn new(phase: u8, inherited: bool) -> Self {
        let (max, tough, stacks, dr) = if phase == 1 {
            (KING_HP, 480., 0, 0.44)
        } else {
            (KING_HP * 1.2, 840., 4, 0.22)
        };
        Self {
            hp: max,
            max,
            tough,
            max_tough: tough,
            stacks,
            gauge: 10000.,
            broken: false,
            inherited,
            steam: phase == 2,
            prep_used: false,
            prep: false,
            dr,
        }
    }
    pub(super) fn antibac(&self) -> f64 {
        1. - self.dr * f64::from(self.stacks)
    }
    pub(super) fn multiplier(&self) -> f64 {
        if self.broken || self.inherited {
            1.
        } else {
            0.9
        }
    }
}

#[derive(Clone, Debug)]
pub(super) struct Add {
    pub elem: Elem,
    pub hp: f64,
    pub max: f64,
    pub gauge: f64,
    pub tally: i32,
    pub field: bool,
    pub disheartened: bool,
    pub dead: bool,
    pub debt: f64,
    pub corrupted: bool,
    pub second: bool,
    pub pending: bool,
    pub suppressed: f64,
}
impl Add {
    fn new(elem: Elem, phase: u8) -> Self {
        let hp = if matches!(elem, Elem::Physical | Elem::Fire) {
            6045.
        } else {
            5115.
        } * LV_HP
            * 2.2;
        let corrupted = matches!(
            (phase, elem),
            (1, Elem::Fire) | (2, Elem::Physical | Elem::Quantum)
        );
        Self {
            elem,
            hp,
            max: hp,
            gauge: 10000.,
            tally: 0,
            field: true,
            disheartened: false,
            dead: false,
            debt: 0.,
            corrupted,
            second: false,
            pending: false,
            suppressed: 0.,
        }
    }
    /// Hold the defeated bar through all bounces. A fractional drain applies to the
    /// replacement bar and accumulates across later Voracity refills.
    fn hit(&mut self, damage: f64, elation: bool, debt: f64) -> bool {
        if self.dead || self.pending || damage <= 0. {
            return false;
        }
        let factor = if !self.second {
            0.
        } else if elation {
            3.
        } else {
            1.
        };
        let actual = damage.min(self.hp / (1. + factor));
        self.debt += actual * debt / self.max;
        self.suppressed += actual * factor / self.max;
        self.hp -= actual * (1. + factor);
        if self.hp > 1e-7 {
            return false;
        }
        self.hp = 0.;
        if self.corrupted && (!self.second || self.debt + self.suppressed < 0.6) {
            self.pending = true;
            return false;
        }
        self.dead = true;
        self.field = false;
        true
    }
    fn refill(&mut self) {
        if !self.pending {
            return;
        }
        self.pending = false;
        if !self.second {
            self.max *= 0.8;
            self.second = true;
        }
        self.hp = self.max * (1. - self.debt - self.suppressed).max(0.);
    }
}

impl State {
    pub(super) fn spawn_adds(&mut self) {
        use Elem::*;
        let lineup: &[Elem] = if self.phase == 1 {
            &[Physical, Fire]
        } else {
            &[Physical, Imaginary, Quantum, Fire]
        };
        self.adds = lineup.iter().map(|&e| Add::new(e, self.phase)).collect();
        if self.wave() {
            let floor = self.summer.aha.floor;
            for a in &mut self.adds {
                a.debt = floor;
                a.hp = a.hp.min(a.max * (1. - floor));
            }
        }
    }
    pub(super) fn alive(&self, t: usize) -> bool {
        if let Some(board) = self.board() {
            return board.targetable(t);
        }
        if t == KING {
            self.boss.hp > 0.
        } else {
            self.adds.get(t - 1).is_some_and(|a| !a.dead)
        }
    }
    pub(super) fn live(&self) -> Vec<usize> {
        if let Some(board) = self.board() {
            return board.live_targets();
        }
        (0..=self.adds.len()).filter(|&t| self.alive(t)).collect()
    }
    pub(super) fn t_codes(&self) -> Vec<i32> {
        let mut v: Vec<_> = self.live().into_iter().map(code).collect();
        if v.is_empty() {
            v.push(-10)
        }
        v
    }
    pub(super) fn target(&self, arg: i32) -> Option<usize> {
        if let Some(board) = self.board() {
            if arg <= -10 && board.targetable((-10 - arg) as usize) {
                return Some((-10 - arg) as usize);
            }
            return board.live_targets().first().copied();
        }
        if (-14..=-10).contains(&arg) {
            let t = (-10 - arg) as usize;
            if self.alive(t) {
                return Some(t);
            }
        }
        (0..=self.adds.len()).find(|&t| self.alive(t))
    }
    pub(super) fn blast(&self, arg: i32) -> Vec<usize> {
        let Some(center) = self.target(arg) else {
            return Vec::new();
        };
        let formation;
        let layout: &[usize] = if let Some(board) = self.board() {
            formation = board.live_targets();
            &formation
        } else {
            match self.adds.len() {
                2 => &[1, 0, 2],
                4 => &[1, 2, 0, 3, 4],
                _ => &[0],
            }
        };
        let k = layout.iter().position(|&t| t == center).unwrap();
        let mut out = vec![center];
        if k > 0 && self.alive(layout[k - 1]) {
            out.push(layout[k - 1]);
        }
        if k + 1 < layout.len() && self.alive(layout[k + 1]) {
            out.push(layout[k + 1]);
        }
        out
    }
    pub(super) fn bounce(&mut self, initial: &[usize]) -> usize {
        let live = self.live();
        self.rng
            .choice(if live.is_empty() { initial } else { &live })
    }
    pub(super) fn immune(&self, elem: Elem) -> bool {
        self.adds
            .iter()
            .any(|a| a.field && !a.dead && a.elem == elem)
    }
    pub(super) fn protected(&self) -> bool {
        self.boss.prep || self.adds.iter().any(|a| a.field && !a.dead)
    }
    pub(super) fn apply(
        &mut self,
        t: usize,
        damage: f64,
        tough: f64,
        bypass: bool,
        killer: usize,
        elation: bool,
    ) {
        if self.moc.is_some() {
            self.moc_ally_damage(killer, t, damage, tough);
            return;
        }
        if self.events.is_some() {
            self.damage += damage;
        }
        if t != KING {
            let debt = if self.wave() && killer != NO_ACTOR {
                self.p(AHA, 31, 0)
            } else {
                0.
            };
            if self.adds[t - 1].hit(damage, elation, debt) {
                self.converging = true;
                if killer != NO_ACTOR {
                    self.credits.push((killer, t));
                }
                self.charge(80, true);
            } else if self.adds[t - 1].pending {
                self.refills_pending = true;
            }
            return;
        }
        if self.boss.hp <= 0. {
            return;
        }
        let dealt = self.boss.hp.min(damage.max(0.));
        self.boss.hp -= dealt;
        if self.wave() && killer != NO_ACTOR {
            self.summer.aha.debt += self.p(AHA, 31, 0) * dealt / self.boss.max;
        }
        if self.boss.hp == 0. && self.phase == 2 && killer != NO_ACTOR {
            self.credits.push((killer, t));
        }
        if tough > 0. && !self.boss.broken && (bypass || !self.protected()) {
            self.boss.tough = (self.boss.tough - tough).max(0.);
            if self.boss.tough <= 1e-6 {
                self.break_king();
            }
        }
        if self.phase == 2
            && !self.boss.steam
            && !self.boss.broken
            && !self.boss.prep_used
            && self.boss.hp > 0.
            && self.boss.hp <= 0.5 * self.boss.max
        {
            self.boss.prep_used = true;
            self.boss.prep = true;
        }
    }
    fn break_king(&mut self) {
        self.boss.broken = true;
        self.boss.prep = false;
        self.boss.gauge = 150. * KING_SPD;
        for i in SLOTS {
            if self.hp[i] > 0. {
                self.heal(i, 0.5 * self.max_hp[i]);
            }
        }
        for i in SLOTS {
            if self.sw() && i == SW {
                self.sw_activate();
            } else if self.wave() && i == AHA {
                self.summer.aha.wish = self.summer.aha.wish.max(8);
            } else {
                self.energy(i, 0., (self.u(i).max_energy - self.energy[i]).max(0.));
            }
        }
    }
    pub(super) fn settle_kills(&mut self) {
        if self.moc.is_some() {
            self.on_board(|t| t.settle_kills());
            self.refresh_board();
            return;
        }
        if self.refills_pending {
            for a in &mut self.adds {
                a.refill();
            }
            self.refills_pending = false;
        }
        for (i, _) in std::mem::take(&mut self.credits) {
            self.energy(i, 10., 0.);
            if self.is_nova() {
                self.nova_kill(i, 0.);
            }
        }
    }
    pub(super) fn tally(&mut self, targets: &[usize], elation: bool, riders: u8) {
        let mut pending = 0u8;
        for &t in targets {
            if t == KING {
                continue;
            }
            let a = &mut self.adds[t - 1];
            if !a.dead && a.field && a.tally < 16 {
                let inc = if elation || riders & (1 << t) != 0 {
                    2
                } else {
                    1
                };
                a.tally = (a.tally + inc).min(16);
                if a.tally == 16 {
                    pending |= 1 << t;
                }
            }
        }
        if pending != 0 {
            for elem in SPAWN_ORDER {
                if let Some(j) = self.adds.iter().position(|a| a.elem == elem) {
                    if pending & (1 << (j + 1)) != 0 {
                        self.q.request(Act("field", -1, (j + 1) as i32));
                    }
                }
            }
        }
    }
    pub(super) fn collapse(&mut self, t: usize) {
        let a = &mut self.adds[t - 1];
        if !a.dead && a.field && a.tally >= 16 {
            a.field = false;
            a.disheartened = true;
            a.hp = (a.hp - 0.3 * a.max).max(1.);
            if self.events.is_some() {
                self.event(&self.label(code(t)), "Force field removed", "", false);
            }
        }
    }
    pub(super) fn finish_action(&mut self) {
        if self.cfg.castorice {
            self.moon_group = false;
            for i in SLOTS {
                self.check_moon(i, false);
            }
        }
        self.refresh();
        if self.moc.is_some() {
            self.finish_board();
            return;
        }
        self.settle_kills();
        if self.boss.hp > 0. {
            return;
        }
        self.q.abilities.retain(|a| a.0 != "field");
        if self.phase == 2 {
            self.cleared = true;
            return;
        }
        self.phase = 2;
        self.phase_change = Some(self.av);
        self.boss = Boss::new(2, self.boss.broken);
        if self.wave() {
            self.aha_apply_debt();
        }
        self.spawn_adds();
        self.opening = 1;
        self.revel.woe = 0;
        self.revel.mushy = Default::default();
        self.gear.ink = [0; 5];
        if self.is_nova() {
            self.nova_phase();
        }
        if self.wave() {
            self.dahlia_phase();
        }
        self.refresh();
        self.event("King Pom-Pom", "Phase 2", "", false);
    }
    pub(super) fn pommy_fire(&mut self) {
        // The true + Quantum pair precedes each Toughness packet. Keep all
        // stacks through five groups even when the boss breaks mid-shot.
        let value = self.vuln();
        let true_base = self.boss.max * 0.015;
        let normal = 90. * LV_HP * 3.;
        let break_base = 6020.884 * 0.5 * (0.5 + self.boss.max_tough / 40.);
        let quantum = if self.immune(Elem::Quantum) {
            0.
        } else {
            0.5 * self.boss.antibac()
        };
        let mut tough = self.boss.tough;
        for share in [0.2, 0.1, 0.1, 0.1, 0.5] {
            let broken = tough == 0.;
            let safeguard = if broken { 1. } else { 0.5 };
            let taken = 1. + value + if broken { 1. } else { 0. };
            let multiplier = quantum
                * safeguard
                * taken
                * if broken || self.boss.inherited {
                    1.
                } else {
                    0.9
                };
            let amount = 100. * share;
            tough -= amount;
            if tough <= 1e-6 {
                tough = 0.;
            }
            let burst = if !broken && tough == 0. {
                break_base * multiplier
            } else {
                0.
            };
            self.apply(
                KING,
                true_base * share + normal * share * multiplier + burst,
                amount,
                true,
                NO_ACTOR,
                false,
            );
        }
        if self.boss.stacks == 1 && self.boss.hp > 0. {
            self.boss.steam = false;
            self.apply(KING, self.boss.max * 0.1, 0., false, NO_ACTOR, false);
        }
        self.boss.stacks = self.boss.stacks.saturating_sub(1);
        self.pending_pommy = false;
        self.charge(-80, false);
        self.event("Alloy Pommy", "Enhanced Basic", "King Pom-Pom", false);
    }

    pub(super) fn check_moon(&mut self, i: usize, turn: bool) {
        if let Some((first, shield)) = self.moon[i] {
            if self.hp[i] > 1. || self.shield[i] > shield {
                self.moon[i] = None;
            } else if turn && first {
                self.moon[i] = Some((false, shield));
            } else if turn {
                self.moon[i] = None;
                self.hp[i] = 0.;
                self.wiped = true;
            }
        }
    }
    pub(super) fn heal(&mut self, i: usize, amount: f64) {
        if amount <= 0. {
            return;
        }
        let limit = self.board().map_or(1., |b| b.ally_hp_limit(i));
        self.hp[i] = (self.hp[i] + amount).min(self.max_hp[i] * limit);
        if self.cfg.castorice {
            self.check_moon(i, false);
        }
    }
    fn enemy_hit(&mut self, i: usize, raw: f64) {
        if self.wiped || self.cleared {
            return;
        }
        self.take_damage(i, raw * (1100. / (1100. + self.live_def(i))));
        self.cone_energy(i, Some(0.));
    }
    pub(super) fn take_damage(&mut self, i: usize, mut dmg: f64) {
        if self.wiped || self.cleared {
            return;
        }
        if self.sw() {
            dmg = self.pearl_protect(dmg, self.hp[i] / self.max_hp[i]);
        }
        let absorbed = dmg.min(self.shield[i]);
        self.shield[i] -= absorbed;
        dmg -= absorbed;
        self.hp[i] -= self.hp[i].min(dmg);
        if self.hp[i] <= 0. && self.sw() {
            self.pearl_revive(i);
        }
        if self.hp[i] <= 0. && self.wave() {
            self.dahlia_replace(i);
        }
        if self.hp[i] <= 0. && (self.moon_ready || self.moon_group) {
            self.moon_ready = false;
            self.moon_group = true;
            self.moon[i] = Some((true, self.shield[i]));
            self.hp[i] = 1.;
        }
        if self.hp[i] <= 0. {
            self.wiped = true;
        }
    }
    fn single(&mut self, raw: f64) -> hsr_common::targeting::TargetRoll {
        let weights = if self.sw() || self.wave() {
            [100.; 4]
        } else {
            std::array::from_fn(|i| self.u(i).aggro)
        };
        let flock = self.wave() && self.summer.robin.present;
        let pin = match self.cfg.forced.get(self.hit_index).copied().flatten() {
            Some(4) if flock => Some(11),
            Some(4) => None,
            other => other,
        };
        let roll = hsr_common::targeting::TargetRoll::draw(&mut self.rng, weights, flock, pin);
        let slot = roll.slot;
        self.hit_index += 1;
        self.first_hit.get_or_insert(slot);
        if self.events.is_some() {
            self.targets.push(slot);
        }
        if slot == 11 {
            self.hit_birds(raw);
        } else {
            self.energy(slot, 10., 0.);
            self.enemy_hit(slot, raw);
        }
        roll
    }
    pub(super) fn open_boss(&mut self) {
        self.gear.spent = 0;
        if self.phase == 1 {
            self.opening = 0;
            let roll = self.single(3. * KING_ATK);
            let slot = roll.slot;
            self.boss.stacks = 2;
            self.boss.steam = true;
            if self.events.is_some() {
                self.event(
                    "King Pom-Pom",
                    "Soulmend Shears",
                    &self.label(slot as i32),
                    false,
                );
                roll.annotate(self.events.as_mut().unwrap());
            }
        } else {
            let first = self.opening == 1;
            self.opening = if first { 2 } else { 0 };
            let scale = if first { 1.5 } else { 3. };
            for i in SLOTS {
                self.energy(i, 10., 0.);
                self.enemy_hit(i, scale * 1.3 * KING_ATK);
                if first {
                    self.bliss[i] = true;
                }
            }
            if self.wave() {
                self.hit_birds(scale * 1.3 * KING_ATK);
            }
            self.pl(if first { 2 } else { 3 });
            self.event(
                "King Pom-Pom",
                if first {
                    "Potent Foam Soap"
                } else {
                    "Zero-Blind-Spot Cleanse"
                },
                "All allies",
                false,
            );
        }
        // The second phase opens with two attacks in the same turn.
        if self.opening == 0 {
            self.gear.charged = 0;
        }
    }
    pub(super) fn king_turn(&mut self) {
        self.gear.ink[KING] = self.gear.ink[KING].saturating_sub(1);
        self.boss.gauge = 10000.;
        let recovery = self.boss.broken;
        if recovery {
            self.boss.broken = false;
            self.boss.tough = self.boss.max_tough;
        }
        self.boss.prep = false;
        self.revel.woe = self.revel.woe.saturating_sub(1);
        for i in SLOTS {
            self.energy(i, 10., 0.);
            self.enemy_hit(i, 2400.);
        }
        if self.wave() {
            self.hit_birds(2400.);
            self.summer_enemy_end(KING);
        }
        if self.phase == 2 {
            self.pl(2);
        }
        self.revel.mushy.end_turn(KING);
        self.event(
            "King Pom-Pom",
            if recovery {
                "Recovers and attacks"
            } else {
                "Attack"
            },
            "All allies",
            false,
        );
    }
    pub(super) fn ranger_turn(&mut self, t: usize) {
        self.gear.ink[t] = self.gear.ink[t].saturating_sub(1);
        self.adds[t - 1].gauge = 10000.;
        let roll = self.single(1500.);
        let slot = roll.slot;
        self.revel.mushy.end_turn(t);
        if self.wave() {
            self.summer_enemy_end(t);
        }
        if self.events.is_some() {
            self.event(
                &self.label(code(t)),
                "Attack",
                &self.label(slot as i32),
                false,
            );
            roll.annotate(self.events.as_mut().unwrap());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn daybreaks_tick_mushy_without_shortening_other_targets() {
        let cfg = Config::new(&json!({"team":"silver-wolf","units":[{},{},{},
            {"cone_id":"21064","superimposition":1}]}))
        .unwrap();
        let mut s = State::new(cfg, 1, false);
        s.revel.mushy = Default::default();
        s.elation_cone(PE);
        assert_eq!(s.mushy_bonus(KING), 0.06);
        s.ranger_turn(1);
        assert_eq!(s.mushy_bonus(1), 0.06);
        s.ranger_turn(1);
        assert_eq!(s.mushy_bonus(1), 0.);
        assert_eq!(s.mushy_bonus(2), 0.06);
        assert_eq!(s.mushy_bonus(KING), 0.06);
        s.boss.hp = 0.;
        s.finish_action();
        assert!(s.live().into_iter().all(|t| s.mushy_bonus(t) == 0.));
    }

    #[test]
    fn voracity_defers_then_locks() {
        let mut fire = Add::new(Elem::Fire, 1);
        let old = fire.max;
        assert!(!fire.hit(old * 2., false, 0.));
        assert!(fire.pending);
        assert!(!fire.hit(old * 2., false, 0.));
        fire.refill();
        assert_eq!(fire.hp, old * 0.8);
        assert!(!fire.hit(old, false, 0.));
        fire.refill();
        assert_eq!(fire.hp, old * 0.4);
        assert!(fire.hit(old, false, 0.));
        assert!(!fire.hit(old, false, 0.));
    }
}
