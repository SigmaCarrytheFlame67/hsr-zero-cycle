//! Silver Wolf LV.999 and Sparxie. Rolls are consumed in combat order.
use super::*;

#[derive(Clone, Default, Debug)]
pub(super) struct Arcade {
    pub god: bool,
    pub mmr: i32,
    pub uses: i32,
    pub bank: i32,
    pub e2_pending: bool,
    resuming: bool,
    extended: bool,
    pub chain: Option<(usize, usize)>,
    pub sword: Option<f64>,
    pub city_ready: bool,
    city_basics: i32,
    box_rate: f64,
    item_weights: [f64; 3],
    pub thrill: i32,
    cd_stacks: i32,
    cd_turns: u8,
    e4_turns: u8,
    minor_streak: i32,
    grand: i32,
    minor: i32,
    normal: bool,
    pub clicks: i32,
}
impl State {
    pub(super) fn setup_arcade(&mut self) {
        self.arcade.city_ready = self.u(SW).lc == 23057;
        self.arcade.box_rate = 1.;
        self.arcade.item_weights = [1.; 3];
        self.reset_gifts();
    }
    pub(super) fn arcade_after_entry(&mut self) {
        if self.cfg.tech[SW] {
            self.q.request(Act::new("sw_bean", SW, -1));
        }
    }
    pub(super) fn arcade_mods(&self, i: usize) -> Mods {
        let mut m = Mods::default();
        let u = self.u(SPARX);
        if u.eid >= 1 {
            m.pen = u.rank(1, 2).min(self.points as f64 * u.rank(1, 1));
        }
        if i == SPARX {
            if u.eid >= 6 {
                m.pen += u.rank(6, 2);
            }
            if self.arcade.cd_turns > 0 {
                m.cd = self.arcade.cd_stacks as f64 * u.rank(2, 1);
            }
        }
        m
    }
    pub(super) fn arcade_sp(&mut self, _i: usize, delta: i32) {
        if delta < 0 && self.arcade.god && self.cb(SW) > 0. {
            for _ in 0..-delta {
                let rate = self.arcade.box_rate;
                if rate >= 1. || self.rng.random() < rate {
                    self.q.request(Act::new("sw_box", SW, -1));
                    self.arcade.box_rate *= self.p(SW, 3, 3);
                }
            }
        }
    }
    pub(super) fn arcade_turn_start(&mut self, turn: Turn) {
        if !turn.extra {
            self.arcade.extended = false;
            self.arcade.normal = turn.i == SPARX;
        }
        if turn.i == SW {
            self.arcade.resuming = turn.kind == "sw_chain";
            if turn.kind == "e2" && self.arcade.e2_pending {
                self.arcade.e2_pending = false;
                self.arcade.bank -= self.u(SW).rank(2, 0) as i32;
                self.arcade.uses += 1;
            }
        }
    }
    pub(super) fn arcade_turn_end(&mut self, turn: Turn) {
        if turn.i == SPARX && !turn.extra {
            self.arcade.normal = false;
            self.arcade.e4_turns = self.arcade.e4_turns.saturating_sub(1);
            self.arcade.cd_turns = self.arcade.cd_turns.saturating_sub(1);
            if self.arcade.cd_turns == 0 {
                self.arcade.cd_stacks = 0;
            }
        }
    }

    fn reset_gifts(&mut self) {
        self.arcade.grand = self.p(SPARX, 2, 2) as i32;
        self.arcade.minor = self.p(SPARX, 2, 1) as i32 - self.arcade.grand;
    }
    pub(super) fn sparx_opening(&mut self) {
        let targets = self.live();
        for &t in &targets {
            self.hit(SPARX, t, Hit::new("tech", self.p(SPARX, 7, 1), 0.));
        }
        self.finish(SPARX, &targets, "tech", false, false);
        self.spend(SPARX, self.p(SPARX, 7, 0) as i32, false);
        self.actor_event(SPARX, "Technique", -10, false);
    }
    pub(super) fn sparx_team_cd(&self) -> f64 {
        let u = self.u(SPARX);
        u.t(103, 1).min(u.t(103, 0) * self.points as f64)
    }
    pub(super) fn sparx_bonus(&self) -> f64 {
        let u = self.u(SPARX);
        let steps = ((self.live_atk(SPARX) - u.t(101, 0)) / u.t(101, 1) + EPS)
            .floor()
            .max(0.);
        u.t(101, 3).min(steps * u.t(101, 2))
            + if self.arcade.e4_turns > 0 {
                u.rank(4, 1)
            } else {
                0.
            }
    }
    pub(super) fn sparx_payout(&mut self) {
        if self.eid(SPARX) >= 1 {
            self.pl(self.u(SPARX).rank(1, 0) as i32);
        }
        if self.eid(SPARX) >= 2 {
            self.q.enqueue(Act::new("Sparxie E2", SPARX, -1));
            self.arcade.thrill += self.u(SPARX).rank(2, 0) as i32;
        }
    }
    pub(super) fn sparx_actions(&self, out: &mut Vec<Act>) {
        let mut codes = self.t_codes();
        if !self.cfg.all_targets && self.moc.is_none() {
            codes.truncate(1);
        }
        if self.arcade.thrill + self.sp > 0 {
            let cap = self.p(SPARX, 2, 0) as i32;
            for &t in &codes {
                for clicks in (1..=cap).rev() {
                    if self.cfg.all_targets || clicks == cap || clicks == 1 {
                        out.push(Act::new("farm", SPARX, (-10 - t) * 100 + clicks));
                    }
                }
            }
        }
        out.extend(codes.into_iter().map(|t| Act::new("basic", SPARX, t)));
    }
    fn gift(&mut self) {
        if self.arcade.thrill > 0 {
            self.arcade.thrill -= 1;
            if self.eid(SPARX) >= 2 {
                self.arcade.cd_stacks =
                    (self.arcade.cd_stacks + 1).min(self.u(SPARX).rank(2, 3) as i32);
                self.arcade.cd_turns =
                    self.u(SPARX).rank(2, 2) as u8 + u8::from(self.arcade.normal);
            }
            self.spend(SPARX, -1, true);
        } else {
            self.spend(SPARX, -1, false);
        }
        let force =
            self.arcade.minor_streak >= self.p(SPARX, 2, 3) as i32 - 1 && self.arcade.grand > 0;
        let straight = force
            || self.rng.random()
                < self.arcade.grand as f64 / (self.arcade.grand + self.arcade.minor) as f64;
        let gain = if straight {
            self.arcade.grand -= 1;
            self.arcade.minor_streak = 0;
            self.spend(SPARX, self.p(SPARX, 9, 0) as i32, false);
            self.p(SPARX, 9, 2)
        } else {
            self.arcade.minor -= 1;
            self.arcade.minor_streak += 1;
            self.p(SPARX, 9, 1)
        };
        if self.arcade.minor + self.arcade.grand == 0 {
            self.reset_gifts();
        }
        self.pl(gain as i32);
    }
    pub(super) fn sparx_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.basic(SPARX, a.2);
            return;
        }
        let target = -10 - a.2 / 100;
        let limit = a.2 % 100;
        let mut clicks = 0;
        while clicks < limit && self.sp + self.arcade.thrill > 0 {
            self.gift();
            clicks += 1;
        }
        self.arcade.clicks = clicks;
        let group = self.blast(target);
        let cb = self.cb(SPARX);
        self.spend(SPARX, 1, false);
        self.energy(SPARX, 40., 0.);
        for (k, &t) in group.iter().enumerate() {
            let side = usize::from(k != 0);
            let coef = self.p(SPARX, 8, side) + clicks as f64 * self.p(SPARX, 9, 3 + side);
            self.hit(
                SPARX,
                t,
                Hit::new("basic", coef, if side == 1 { 5. } else { 10. }),
            );
        }
        if cb > 0. {
            for (k, &t) in group.iter().enumerate() {
                let coef = self.p(SPARX, 4, 2 + usize::from(k != 0));
                self.hit(
                    SPARX,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy("basic", coef, 0., cb)
                    },
                );
            }
            for _ in 0..clicks {
                let live: Vec<_> = group.iter().copied().filter(|&t| self.alive(t)).collect();
                let t = self
                    .rng
                    .choice(if live.is_empty() { &group } else { &live });
                self.hit(
                    SPARX,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy("basic", self.p(SPARX, 4, 0), 5., cb)
                    },
                );
            }
        }
        self.finish(SPARX, &group, "basic", true, cb > 0.);
        self.reset_gifts();
    }
    pub(super) fn sparx_ult(&mut self) {
        self.pay_ult(SPARX);
        if self.eid(SPARX) >= 4 {
            self.arcade.e4_turns = self.u(SPARX).rank(4, 2) as u8 + u8::from(self.arcade.normal);
            self.pl(self.u(SPARX).rank(4, 0) as i32);
        }
        self.pl((self.p(SPARX, 3, 0) + self.u(SPARX).t(102, 2)) as i32);
        self.arcade.thrill += self.u(SPARX).t(102, 5) as i32;
        let cb = self.cb(SPARX);
        let targets = self.live();
        let coef = self.p(SPARX, 3, 1) + self.p(SPARX, 3, 2) * self.elation(SPARX);
        for &t in &targets {
            self.hit(SPARX, t, Hit::new("ult", coef, 20.));
        }
        if cb > 0. {
            for &t in &targets {
                self.hit(
                    SPARX,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy("ult", self.p(SPARX, 4, 1), 0., cb)
                    },
                );
            }
        }
        self.finish(SPARX, &targets, "ult", false, cb > 0.);
    }
    pub(super) fn sparx_elation(&mut self, n: f64, merry: f64) {
        let targets = self.live();
        for &t in &targets {
            self.hit(
                SPARX,
                t,
                Hit {
                    merry,
                    ..Hit::joy("elation", self.p(SPARX, 20, 1), 20. / 3., n)
                },
            );
        }
        self.energy(SPARX, 5., 0.);
        self.arcade.thrill += self.p(SPARX, 20, 3) as i32;
        let mut count = self.p(SPARX, 20, 2) as usize;
        if self.eid(SPARX) >= 6 {
            count = (count + (n * self.u(SPARX).rank(6, 0)) as usize)
                .min(self.u(SPARX).rank(6, 1) as usize);
        }
        if !targets.is_empty() {
            for _ in 0..count {
                let t = self.bounce(&targets);
                self.hit(
                    SPARX,
                    t,
                    Hit {
                        limbo: true,
                        merry,
                        ..Hit::joy("elation", self.p(SPARX, 20, 0), 5. / 3., n)
                    },
                );
            }
        }
        self.finish(SPARX, &targets, "elation", false, true);
    }

    pub(super) fn sw_activate(&mut self) {
        self.mmr((self.p(SW, 4, 0) as i32 - self.arcade.mmr).max(0));
    }
    pub(super) fn sw_ready(&self) -> bool {
        !self.arcade.god && self.arcade.mmr >= self.p(SW, 4, 0) as i32
    }
    fn mmr_cap(&self) -> i32 {
        (self.p(SW, 4, 0) + self.p(SW, 4, 1)) as i32
    }
    pub(super) fn mmr(&mut self, n: i32) {
        if n <= 0 {
            return;
        }
        let prev = self.arcade.mmr;
        self.arcade.mmr = (prev + n).min(self.mmr_cap());
        if self.arcade.god && self.eid(SW) >= 2 {
            self.arcade.bank += self.arcade.mmr - prev;
            self.request_e2();
        }
    }
    pub(super) fn request_e2(&mut self) {
        if self.eid(SW) >= 2
            && self.arcade.god
            && !self.arcade.e2_pending
            && self.arcade.chain.is_none()
            && self.arcade.bank >= self.u(SW).rank(2, 0) as i32
        {
            self.arcade.e2_pending = true;
            self.q.enqueue(Act::new("e2", SW, -1));
        }
    }
    fn extend_sw(&mut self) {
        if self.revel.respen[SW] > 0 {
            self.revel.respen[SW] += 1;
        }
        self.dream.extend(SW);
        self.gear.extend(SW);
        for (_, d) in &mut self.revel.layers[SW] {
            *d += 1;
        }
    }
    pub(super) fn sw_crit(&self, cr: f64, mut cd: f64) -> (f64, f64) {
        let rate = self.p(SW, 4, 3);
        let used = (((1. - cr) / rate - EPS).ceil().max(0.) as i32).min(self.arcade.mmr);
        cd += self.p(SW, 4, 5) * (self.arcade.mmr - used) as f64;
        ((cr + rate * used as f64).min(1.), cd)
    }
    pub(super) fn sw_bonus(&self) -> f64 {
        let u = self.u(SW);
        let speed = self.spd[SW];
        if speed < u.t(101, 0) {
            return 0.;
        }
        let excess = u.t(101, 4).min(speed - u.t(101, 0));
        u.t(101, 1) + (excess / u.t(101, 2)).floor() * u.t(101, 3)
    }
    pub(super) fn sw_ult(&mut self) {
        self.arcade.mmr = (self.arcade.mmr - self.p(SW, 3, 0) as i32).max(0);
        if self.arcade.city_ready {
            self.arcade.city_ready = false;
            self.pl(self.u(SW).cone[2] as i32);
        }
        self.arcade.god = true;
        self.arcade.uses = self.p(SW, 4, 4) as i32;
        self.arcade.box_rate = 1.;
        if self.eid(SW) >= 2 {
            self.extend_sw();
            self.arcade.bank = self.arcade.mmr;
        }
        self.mmr(self.u(SW).t(103, 0) as i32);
        self.adv(SW, 10000.);
    }
    fn basic_used(&mut self) {
        if self.u(SW).lc == 23057 && !self.arcade.city_ready {
            self.arcade.city_basics += 1;
            if self.arcade.city_basics >= self.u(SW).cone[3] as i32 {
                self.arcade.city_ready = true;
                self.arcade.city_basics = 0;
            }
        }
    }
    pub(super) fn sw_actions(&self, out: &mut Vec<Act>) {
        if self.arcade.god {
            out.push(Act::new("eba", SW, -1));
            return;
        }
        if self.sp > 0 {
            out.push(Act::new("skill", SW, -1));
        }
        let n = if self.cfg.all_targets || self.moc.is_some() {
            usize::MAX
        } else {
            2
        };
        out.extend(
            self.t_codes()
                .into_iter()
                .take(n)
                .map(|t| Act::new("basic", SW, t)),
        );
    }
    pub(super) fn sw_act(&mut self, a: Act) {
        if a.0 == "eba" {
            self.enhanced();
            return;
        }
        let skill = a.0 == "skill";
        let targets = if skill {
            self.spend(SW, -1, false);
            self.pl(self.p(SW, 2, 1) as i32);
            self.live()
        } else {
            self.spend(SW, 1, false);
            self.target(a.2).into_iter().collect()
        };
        for &t in &targets {
            self.hit(
                SW,
                t,
                Hit::new(a.0, self.p(SW, if skill { 2 } else { 1 }, 0), 10.),
            );
        }
        let cb = self.cb(SW);
        if cb > 0. {
            for &t in &targets {
                self.hit(
                    SW,
                    t,
                    Hit {
                        limbo: true,
                        ..Hit::joy(a.0, self.p(SW, 4, 2), 0., cb)
                    },
                );
            }
        }
        self.finish(SW, &targets, a.0, skill, cb > 0.);
        if !skill {
            self.basic_used();
        }
    }
    pub(super) fn sw_elation(&mut self, n: f64, merry: f64) {
        let u = self.u(SW);
        let gains: i32 = (0..2)
            .filter(|&k| n >= u.t(102, k))
            .map(|k| u.t(102, k + 2) as i32)
            .sum();
        if !self.arcade.god {
            self.mmr(self.p(SW, 20, 0) as i32 + gains);
            return;
        }
        let live = self.live();
        let mut group = Vec::new();
        let used = if u.eid >= 4 {
            n * (1. + u.rank(4, 0))
        } else {
            n
        };
        if !live.is_empty() {
            for _ in 0..self.p(SW, 21, 1) as i32 {
                let t = self.bounce(&live);
                self.hit(
                    SW,
                    t,
                    Hit {
                        limbo: true,
                        merry,
                        ..Hit::joy("elation", self.p(SW, 21, 0), 10., used)
                    },
                );
                if !group.contains(&t) {
                    group.push(t);
                }
            }
        }
        self.finish(SW, &group, "elation", false, true);
        self.mmr(gains);
        self.arcade.box_rate = 1.;
    }

    pub(super) fn sw_resolve(&mut self, kind: &str) {
        match kind {
            "sw_exit"
                if self.arcade.uses == 0
                    && !self.arcade.e2_pending
                    && self.arcade.chain.is_none() =>
            {
                self.arcade.god = false;
                self.arcade.mmr = if self.eid(SW) >= 1 {
                    (self.u(SW).rank(1, 0) * self.arcade.mmr as f64 + EPS).floor() as i32
                } else {
                    0
                };
                self.arcade.bank = 0;
                self.actor_event(SW, "Godmode ends", -1, false);
            }
            "sw_bean" => self.loot(false, true),
            "sw_box" if self.arcade.god => self.loot(false, false),
            _ => {}
        }
    }
    fn roll_item(&mut self) -> usize {
        let mut w = self.arcade.item_weights;
        // SilverWolf999_00_RollItemIndex compares TDF_CurBP with TDF_MaxBP.
        // Sparxie's signature raises the cap. The lower threshold stays 4.
        w[1] *= if self.sp <= 1 {
            10.
        } else if self.sp >= self.cfg.sp_cap {
            0.001
        } else if self.sp >= 4 {
            0.1
        } else {
            1.
        };
        let target = self.p(SW, 8, 5) as i32;
        let n = self.arcade.mmr;
        w[2] *= if n < target {
            10.
        } else if n >= self.mmr_cap() {
            0.001
        } else if n >= 2 * target {
            0.1
        } else {
            1.
        };
        let roll = self.rng.random() * w.iter().sum::<f64>();
        let item = if roll < w[0] {
            0
        } else if roll < w[0] + w[1] {
            1
        } else {
            2
        };
        self.arcade.item_weights = [1.; 3];
        self.arcade.item_weights[item] = 0.01 * w[item];
        item
    }
    fn shot(&mut self, t: usize, coef: f64, tough: f64, loot: bool, tech: bool, enhanced: bool) {
        let points = if tech { self.p(SW, 7, 0) } else { self.cb(SW) };
        let mut h = Hit::joy(
            if enhanced { "basic" } else { "elation" },
            coef,
            tough,
            points,
        );
        h.joy = loot || points > 0.;
        if enhanced {
            let tiers = self.arcade.mmr / (self.p(SW, 8, 5) as i32);
            h.orig += self.p(SW, 8, 6).min(tiers as f64) * self.p(SW, 8, 7);
            if self.eid(SW) >= 6 {
                h.merry = self.u(SW).rank(6, 1);
            }
        }
        self.hit(SW, t, h);
    }
    fn loot(&mut self, embedded: bool, technique: bool) {
        let targets = self.live();
        if targets.is_empty() {
            return;
        }
        let item = if technique { 2 } else { self.roll_item() };
        match item {
            2 => self.pl(self.p(SW, 3, 5) as i32),
            1 => self.spend(SW, self.p(SW, 3, 6) as i32, false),
            _ => self.arcade.sword = Some(0.),
        }
        let count = targets.len() as f64;
        for &t in &targets {
            self.shot(
                t,
                self.p(SW, 3, 2) / count,
                10. / count,
                true,
                technique,
                embedded,
            );
        }
        if let Some(sum) = self.arcade.sword.take() {
            let dmg = sum * self.p(SW, 3, 4);
            if dmg > 0. {
                let hp = |t: usize| self.enemy_hp(t);
                // Python max selects the first largest target, even on ties.
                let top = self
                    .live()
                    .into_iter()
                    .reduce(|a, b| if hp(b) > hp(a) { b } else { a });
                if let Some(t) = top {
                    self.apply(t, dmg, 0., false, SW, false);
                }
            }
        }
        if !embedded {
            self.finish(SW, &targets, "elation", false, true);
            self.actor_event(
                SW,
                [
                    "Big Flipping Sword",
                    "Kaboom Eggsplosion",
                    "Funky Munch Bean",
                ][item],
                -1,
                false,
            );
        }
    }
    fn save_chain(&mut self, shots: usize, boxes: usize) {
        if self.phase > 1 && self.boss.hp <= 0. {
            return;
        }
        self.arcade.chain = Some((shots, boxes));
        if !self.arcade.extended {
            self.extend_sw();
            self.arcade.extended = true;
        }
        self.q.enqueue(Act::new("sw_chain", SW, -1));
    }
    fn enhanced(&mut self) {
        let targets = self.live();
        let (mut shots, mut boxes) = if self.arcade.resuming && self.arcade.chain.is_some() {
            self.arcade.resuming = false;
            self.arcade.chain.take().unwrap()
        } else {
            (self.p(SW, 8, 2) as usize, self.p(SW, 8, 4) as usize)
        };
        let batch = if boxes == 0 { 0 } else { shots.div_ceil(boxes) };
        while boxes != 0 {
            for _ in 0..shots.min(batch) {
                let live = self.live();
                if live.is_empty() {
                    break;
                }
                let t = self.rng.choice(&live);
                let count = self.p(SW, 8, 2);
                self.shot(t, self.p(SW, 8, 0) / count, 10. / count, false, false, true);
                shots -= 1;
            }
            if self.live().is_empty() {
                break;
            }
            boxes -= 1;
            self.loot(true, false);
            if self.live().is_empty() {
                break;
            }
        }
        let live = self.live();
        if live.is_empty() {
            self.finish(
                SW,
                &targets,
                "basic",
                false,
                self.cb(SW) > 0. || boxes < (self.p(SW, 8, 4) as usize),
            );
            self.save_chain(shots, boxes);
            return;
        }
        let n = live.len() as f64;
        for t in live {
            self.shot(t, self.p(SW, 8, 3) / n, 10. / n, false, false, true);
        }
        self.finish(SW, &targets, "basic", false, true);
        self.basic_used();
        self.arcade.uses -= 1;
        self.request_e2();
        if self.arcade.uses == 0 && !self.arcade.e2_pending && self.arcade.chain.is_none() {
            self.q.request(Act::new("sw_exit", SW, -1));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loot_checks_the_actual_sp_cap_before_the_four_point_threshold() {
        for (cone, cap) in [("21064", 5), ("23053", 8)] {
            let cfg = Config::new(&json!({"team":"silver-wolf","units":[{},{},
                {"cone_id":cone},{}]}))
            .unwrap();
            let mut s = State::new(cfg, 1, false);
            assert_eq!(s.cfg.sp_cap, cap);
            for sp in 0..=cap {
                s.sp = sp;
                // Make item 2 the only available roll. Its next weight is
                // exactly 1% of the conditional weight used here.
                s.arcade.item_weights = [0., 1., 0.];
                assert_eq!(s.roll_item(), 1);
                let expected = if sp <= 1 {
                    10.
                } else if sp >= cap {
                    0.001
                } else if sp >= 4 {
                    0.1
                } else {
                    1.
                };
                assert!((s.arcade.item_weights[1] - 0.01 * expected).abs() < 1e-12);
            }
        }
    }
}
