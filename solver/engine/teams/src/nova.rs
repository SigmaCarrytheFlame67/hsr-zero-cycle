//! Himeko • Nova and her fixed March / Tribbie / Tingyun party.
//! March is the only companion who changes protocol here (Decimation).
//! Calling Assist and executing the inserted attack are distinct actions.
use super::*;

#[derive(Clone, Default, Debug)]
pub(super) struct Nova {
    pub charge: i32,
    pub uses: i32,
    cap: i32,
    pub semaphore: u8,
    pub source: i32,
    max_source: i32,
    sail: i32,
    sail_turns: u8,
    pub quota: i32,
    pub remaining: i32,
    pub protocol: bool,
    auto_pending: bool,
    suppress: bool,
    driving: bool,
    pub co_drive: bool,
    in_assist: bool,
    continuation: Option<(u8, Option<u8>)>,
    pub march: i32,
    pub master: Option<usize>,
    pub enhanced: bool,
    sword_stacks: i32,
    sword_target: Option<usize>,
    in_eba: bool,
    e2_used: bool,
    pending: bool,
    buffs: [u8; 4],
    selected: i32,
    attacked: bool,
    pub numinosity: u8,
    pub zone: u8,
    stacks: u8,
    stack_time: u8,
    used: u8,
    damage: [f64; 4],
    pursued: f64,
    in_zone: bool,
    pub bene: Option<usize>,
    bene_turns: u8,
    haste: u8,
    bonus_atk: f64,
    pub ult_turns: [u8; 4],
    e1_turns: [u8; 4],
    e2_kill: [bool; 4],
}
impl State {
    pub(super) fn setup_nova(&mut self) {
        self.nova.cap = if self.eid(HIME) >= 2 { 2 } else { 1 };
        self.nova.uses = 1;
        self.nova.max_source = if self.eid(HIME) >= 6 {
            self.u(HIME).rank(6, 1)
        } else {
            self.p(HIME, 8, 2)
        } as i32;
        self.nova.quota = (self.p(HIME, 22, 7)
            + if self.eid(HIME) >= 1 {
                self.u(HIME).rank(1, 3)
            } else {
                0.
            }) as i32;
        self.nova.remaining = self.nova.quota;
        self.nova.selected = -1;
    }
    pub(super) fn nova_entry(&mut self) {
        let casts = if self.cfg.tech[TING] { 2 } else { 0 };
        let tech = i32::from(self.cfg.tech[HIME]) + i32::from(self.cfg.tech[TRI]) + casts;
        self.nova.march = (self.p(MARCH, 7, 0) as i32).min(tech);
        if self.cfg.tech[MARCH] {
            self.energy(MARCH, self.p(MARCH, 7, 1), 0.);
        }
        if self.cfg.tech[TRI] {
            self.nova.numinosity = self.p(TRI, 7, 0) as u8;
        }
        self.energy(TRI, self.u(TRI).t(103, 0), 0.);
        for _ in 0..casts {
            self.energy(TING, self.p(TING, 7, 0), 0.);
        }
    }
    pub(super) fn nova_targets(&self, i: usize) -> Vec<i32> {
        match i {
            HIME if self.cfg.all_targets => (0..64).map(|mask| -2000 - mask).collect(),
            MARCH => self.t_codes(),
            TING => SLOTS
                .filter(|&k| self.hp[k] > 0.)
                .map(|i| i as i32)
                .collect(),
            _ => vec![i as i32],
        }
    }
    pub(super) fn nova_actions(&self, i: usize, out: &mut Vec<Act>) {
        let enhanced = i == MARCH && self.nova.march >= self.p(MARCH, 4, 0) as i32;
        let attack = if enhanced { "eba" } else { "basic" };
        out.extend(self.t_codes().into_iter().map(|t| Act::new(attack, i, t)));
        if self.sp > 0 && !enhanced {
            match i {
                HIME if self.nova.semaphore == 0 => out.push(Act::new("skill", i, -1)),
                MARCH | TING => {
                    for j in SLOTS {
                        if self.hp[j] > 0. && (i != MARCH || j != MARCH) {
                            out.push(Act::new("skill", i, j as i32));
                        }
                    }
                }
                TRI => out.push(Act::new("skill", i, -1)),
                _ => {}
            }
        }
        if self.hp[HIME] > 0. && self.can_act(HIME) && (i == HIME || self.nova.uses > 0) {
            out.push(Act::new("assist", i, -1));
        }
    }
    pub(super) fn nova_act(&mut self, a: Act, turn: Turn) {
        if a.0 == "assist" {
            if turn.i != HIME {
                self.nova.uses -= 1;
            }
            self.q.enqueue(Act::new("nova_manual", HIME, turn.i as i32));
            if turn.i != HIME
                && turn.kind != "himeko_assist"
                && (turn.i == MARCH || self.eid(HIME) >= 2)
            {
                self.q.enqueue(Act::new("himeko_assist", turn.i, -1));
            }
            return;
        }
        match turn.i {
            HIME if a.0 == "basic" => self.basic(HIME, a.2),
            HIME => self.semaphore(false),
            MARCH => self.march_act(a),
            TRI => self.tribbie_act(a),
            TING => self.ting_act(a),
            _ => unreachable!(),
        }
    }
    pub(super) fn nova_ult(&mut self, a: Act) {
        let i = a.slot();
        self.pay_ult(i);
        match i {
            HIME => {
                self.nova.remaining = self.nova.quota;
                self.nova.source =
                    (self.nova.source + self.u(HIME).t(103, 0) as i32).min(self.nova.max_source);
                let mask = if (-2063..=-2000).contains(&a.2) {
                    Some((-2000 - a.2) as u8)
                } else {
                    None
                };
                self.starblazer(6, mask);
            }
            MARCH => {
                if let Some(t) = self.target(a.2) {
                    self.hit(MARCH, t, Hit::new("ult", self.p(MARCH, 3, 0), 30.));
                    self.nova.enhanced = true;
                    self.finish(MARCH, &[t], "ult", false, false);
                }
            }
            TRI => {
                self.nova.used = 0;
                self.nova.zone = self.p(TRI, 3, 3) as u8;
                self.refresh();
                let targets = self.live();
                for &t in &targets {
                    self.hit(TRI, t, Hit::new("ult", self.p(TRI, 3, 0), 20.));
                }
                self.finish(TRI, &targets, "ult", false, false);
                if self.eid(TRI) >= 6 {
                    self.q.request(Act::new("busy", TRI, TRI as i32));
                }
            }
            TING => {
                let t = a.2 as usize;
                self.nova.ult_turns[t] = self.p(TING, 3, 1) as u8;
                let bonus = if self.eid(TING) >= 6 {
                    self.u(TING).rank(6, 0)
                } else {
                    0.
                };
                self.energy(t, 0., self.p(TING, 3, 0) + bonus);
            }
            _ => unreachable!(),
        }
    }
    fn semaphore(&mut self, technique: bool) {
        if !technique {
            self.spend(HIME, -1, false);
        }
        self.nova.uses = self.nova.cap;
        self.nova.semaphore = self.p(HIME, 2, 1) as u8;
        self.energy(HIME, 30., 0.);
    }
    fn living(&self) -> Vec<usize> {
        if self.moc.is_some() {
            return self.live();
        }
        self.live()
            .into_iter()
            .filter(|&t| t == KING || self.adds[t - 1].hp > 0.)
            .collect()
    }
    fn cost(&self) -> i32 {
        (self.p(HIME, 26, 8)
            - if self.eid(HIME) > 0 {
                self.u(HIME).rank(1, 1)
            } else {
                0.
            }) as i32
    }
    fn trigger(&mut self) {
        let n = &self.nova;
        if !n.protocol
            || !self.can_act(HIME)
            || n.auto_pending
            || n.remaining <= 0
            || n.driving
            || n.continuation.is_some()
            || n.charge < self.cost()
            || self.living().is_empty()
        {
            return;
        }
        self.nova.auto_pending = true;
        self.q
            .enqueue(Act::new("nova_decimation", HIME, HIME as i32));
    }
    pub(super) fn nova_wave(&mut self) {
        self.nova.auto_pending = false;
        self.nova.pending = false;
        self.nova.selected = -1;
    }
    pub(super) fn nova_phase(&mut self) {
        if self.nova.continuation.is_some() {
            self.q.enqueue(Act::new("nova_restart", HIME, -1));
        } else {
            self.trigger();
        }
        self.nova.sword_target = None;
        self.nova.sword_stacks = 0;
        self.nova.damage = [0.; 4];
    }
    pub(super) fn nova_resolve(&mut self, a: Act) {
        match a.0 {
            "march_shifu" => self.march_follow(a.2),
            "busy" => self.busy(),
            "nova_restart" => {
                if let Some((left, mask)) = self.nova.continuation.take() {
                    self.starblazer(left, mask);
                    self.actor_event(HIME, "Starblazer resumes", -1, false);
                }
            }
            "nova_entry" => {
                if self.moc.is_some() {
                    self.on_board(|t| t.on_skill(HIME));
                }
                self.nova_before(HIME, "skill", -1);
                self.semaphore(true);
                self.nova_after(HIME, "skill");
                self.actor_event(HIME, "Technique · Navigator's Semaphore", -1, false);
            }
            "nova_manual" | "nova_decimation" => {
                let auto = a.0 == "nova_decimation";
                if auto {
                    self.nova.auto_pending = false;
                }
                if self.living().is_empty() {
                    return;
                }
                if auto {
                    if self.nova.remaining <= 0 {
                        return;
                    }
                    self.nova.remaining -= 1;
                    self.nova.charge = (self.nova.charge - self.cost()).max(0);
                }
                self.assist(a.2 as usize, auto);
                self.trigger();
            }
            _ => unreachable!("Unknown Nova action"),
        }
    }
    fn assist(&mut self, caller: usize, auto: bool) {
        let own = caller == HIME;
        if caller == MARCH {
            self.nova.protocol = true;
        }
        let sid = if auto || caller == MARCH { 26 } else { 22 };
        self.nova.co_drive = true;
        if self.moc.is_some() {
            self.on_board(|t| t.on_skill(HIME));
        }
        self.nova.in_assist = true;
        self.nova.suppress = auto;
        self.nova_before(HIME, "skill", -1);
        if self.u(HIME).lc == 23060 {
            self.energy(HIME, self.u(HIME).cone[1], 0.);
            self.nova.sail = (self.nova.sail + 1).min(self.u(HIME).cone[2] as i32);
            self.nova.sail_turns = 2 + u8::from(self.normal_owner == HIME);
        }
        if self.eid(HIME) >= 6 {
            self.nova.source = (self.nova.source + 1).min(self.nova.max_source);
        }
        if !own {
            self.energy(caller, self.p(HIME, sid, 6), 0.);
        }
        let targets = self.live();
        let k = if own { 3 } else { 0 };
        let area = self.p(HIME, sid, k);
        let bounces = (self.p(HIME, sid, k + 1)
            + if own && self.eid(HIME) > 0 {
                self.u(HIME).rank(1, 2)
            } else {
                0.
            }) as i32;
        let coef = self.p(HIME, sid, k + 2);
        for &t in &targets {
            self.hime_hit(t, area, 10., "skill");
        }
        self.energy(HIME, 18., 0.);
        for _ in 0..bounces {
            let t = self.bounce(&targets);
            self.hime_hit(t, coef, 5., "skill");
        }
        self.finish(HIME, &targets, "skill", false, false);
        self.nova.in_assist = false;
        self.nova.suppress = false;
        self.nova_after(HIME, "skill");
        self.actor_event(
            HIME,
            if auto {
                "Decimation"
            } else {
                "Starblazer Assist"
            },
            -1,
            false,
        );
    }
    fn hime_hit(&mut self, t: usize, coef: f64, tough: f64, tag: &'static str) {
        let orig = if self.eid(HIME) >= 2 {
            self.u(HIME).rank(2, 0)
        } else {
            1.
        };
        self.hit(
            HIME,
            t,
            Hit {
                orig,
                limbo: true,
                ..Hit::new(tag, coef, tough)
            },
        );
    }
    fn pulse(&mut self, targets: &[usize]) {
        let stock = std::mem::take(&mut self.nova.source);
        if stock > 1 {
            let extra = if stock >= self.u(HIME).t(103, 1) as i32 {
                self.u(HIME).t(103, 2)
            } else {
                0.
            };
            let coef = self.p(HIME, 9, 2) + extra;
            for _ in 0..stock {
                let t = self.bounce(targets);
                self.hime_hit(t, coef, 2., "ult");
            }
        }
        if self.eid(HIME) >= 6 && stock >= self.u(HIME).rank(6, 3) as i32 {
            for &t in targets {
                self.hime_hit(t, self.u(HIME).rank(6, 4), 0., "ult");
            }
        }
        for &t in targets {
            self.hime_hit(t, self.p(HIME, 9, 0), 2., "ult");
        }
    }
    fn starblazer(&mut self, mut left: u8, mask: Option<u8>) {
        let targets = self.live();
        if targets.is_empty() {
            return;
        }
        self.nova.driving = true;
        let mut first = true;
        while left > 0 {
            let threshold = if first {
                self.u(HIME).t(103, 1) as i32
            } else {
                self.nova.max_source
            };
            let fire = mask.map_or(self.nova.source >= threshold, |m| {
                m & (1 << (6 - left)) != 0
            });
            if fire && self.nova.source > 0 {
                self.pulse(&self.living());
                if self.living().is_empty() {
                    break;
                }
            }
            self.nova.source =
                (self.nova.source + self.p(HIME, 8, 1) as i32 + i32::from(self.eid(HIME) >= 6))
                    .min(self.nova.max_source);
            for t in self.living() {
                self.hime_hit(t, self.p(HIME, 8, 0), 2., "ult");
            }
            first = false;
            left -= 1;
            if self.living().is_empty() {
                break;
            }
        }
        if left == 0 && self.nova.source > 0 && !self.living().is_empty() {
            self.pulse(&self.living());
        }
        if left > 0 && self.phase == 1 && self.living().is_empty() {
            self.nova.continuation = Some((left, mask));
        }
        for _ in 0..self.p(HIME, 14, 0) as i32 {
            let t = self.bounce(&targets);
            self.hime_hit(t, self.p(HIME, 14, 1), 4., "ult");
        }
        self.finish(HIME, &targets, "ult", false, false);
        self.nova.driving = false;
        self.trigger();
    }

    pub(super) fn nova_mods(&self, i: usize, t: Option<usize>, tag: &str) -> Mods {
        let n = &self.nova;
        let (h, m, b, y) = (self.u(HIME), self.u(MARCH), self.u(TRI), self.u(TING));
        let mut out = Mods::default();
        if n.semaphore > 0 {
            out.dmg = h.p(2, 0);
        }
        if n.co_drive {
            if i == HIME {
                out.cd += h.p(4, 0);
                out.pen += h.p(4, 1) + if h.eid >= 4 { h.rank(4, 0) } else { 0. };
                out.ignore_weak = true;
            } else if h.eid >= 4 {
                out.pen += h.p(4, 1);
            }
        }
        if n.protocol {
            out.cd += h.p(26, 7) + if tag == "skill" { h.p(26, 9) } else { 0. };
        }
        if i == HIME {
            if n.in_assist && tag == "skill" {
                if h.eid >= 6 {
                    out.dmg += h.rank(6, 2);
                }
                if h.lc == 23060 {
                    out.dmg += h.cone[3] * n.sail as f64;
                }
            } else if h.lc == 23060 && tag == "ult" && n.sail >= h.cone[4] as i32 {
                out.dmg += h.cone[5] * n.sail as f64;
            }
        }

        let master = self.master();
        if i == MARCH {
            if master.is_some() && m.eid > 0 {
                out.spd = m.rank(1, 0);
            }
            if n.march >= m.p(4, 0) as i32 {
                out.dmg += m.p(4, 1);
            }
            if n.in_eba && n.enhanced && m.eid >= 6 && tag == "basic" {
                out.cd += m.rank(6, 0);
            }
            if let (Some(j), Some(target)) = (master, t) {
                let elem = self.u(j).elem;
                if let Some(board) = self.board() {
                    out.ignore_weak = board.enemies()[target].data.weak.contains(&elem.element());
                } else if target == KING {
                    out.ignore_weak = elem.weak();
                } else {
                    let a = &self.adds[target - 1];
                    out.ignore_weak = a.disheartened && a.elem == elem;
                }
            }
        }
        if master == Some(i) {
            out.spd = m.p(2, 0);
        }
        if n.buffs[i] > 0 {
            out.cd += m.t(103, 0);
            out.be += m.t(103, 1);
        }

        if n.numinosity > 0 {
            out.pen += b.p(2, 0);
            if b.eid >= 4 {
                out.ignore = b.rank(4, 0);
            }
        }
        if n.zone > 0 {
            out.vuln = b.p(3, 1);
            if i == TRI && tag == "panel" {
                let total: f64 = SLOTS
                    .filter(|&j| self.hp[j] > 0.)
                    .map(|j| self.u(j).hp + if self.moc.is_some() { 0. } else { 600. })
                    .sum();
                out.flat_hp = b.t(102, 0) * total;
            }
        }
        if i == TRI {
            out.dmg += n.stacks as f64 * b.t(101, 0)
                + if tag == "fua" && b.eid >= 6 {
                    b.rank(6, 0)
                } else {
                    0.
                };
        }
        if n.bene == Some(i) && n.bene_turns > 0 {
            out.flat_atk = n.bonus_atk;
        }
        let mut dmg = if n.ult_turns[i] > 0 { y.p(3, 2) } else { 0. };
        if i == TING && tag == "basic" {
            dmg += y.t(102, 0);
        }
        out.dmg += dmg;
        let mut spd = if i == TING && n.haste > 0 {
            y.t(101, 0)
        } else {
            0.
        };
        if n.e1_turns[i] > 0 {
            spd += y.rank(1, 0);
        }
        out.spd += spd;
        out
    }
    pub(super) fn nova_turn_start(&mut self, turn: Turn) {
        if turn.extra {
            return;
        }
        let i = turn.i;
        if i == HIME {
            if self.nova.semaphore > 0 {
                self.nova.uses = self.nova.cap;
                self.nova.semaphore -= 1;
            }
            if self.nova.uses >= self.nova.cap {
                self.energy(HIME, self.u(HIME).t(101, 0), 0.);
            }
        }
        if i == MARCH && self.eid(MARCH) >= 4 {
            self.energy(MARCH, self.u(MARCH).rank(4, 0), 0.);
        }
        if i == TRI {
            self.nova.numinosity = self.nova.numinosity.saturating_sub(1);
            self.nova.zone = self.nova.zone.saturating_sub(1);
            self.nova.damage = [0.; 4];
        }
        self.nova.e2_kill[i] = false;
        if i == TING {
            self.energy(TING, self.u(TING).t(103, 0), 0.);
        }
    }
    pub(super) fn nova_turn_end(&mut self, turn: Turn) {
        if turn.extra {
            return;
        }
        let n = &mut self.nova;
        let i = turn.i;
        if i == HIME {
            n.sail_turns = n.sail_turns.saturating_sub(1);
            if n.sail_turns == 0 {
                n.sail = 0;
            }
        }
        n.buffs[i] = n.buffs[i].saturating_sub(1);
        if i == MARCH {
            n.e2_used = false;
        }
        if i == TRI {
            n.stack_time = n.stack_time.saturating_sub(1);
            if n.stack_time == 0 {
                n.stacks = 0;
            }
        }
        n.ult_turns[i] = n.ult_turns[i].saturating_sub(1);
        n.e1_turns[i] = n.e1_turns[i].saturating_sub(1);
        if i == TING {
            n.haste = n.haste.saturating_sub(1);
        }
        if n.bene == Some(i) {
            n.bene_turns = n.bene_turns.saturating_sub(1);
            if n.bene_turns == 0 {
                n.bene = None;
                n.bonus_atk = 0.;
            }
        }
    }
    pub(super) fn nova_before(&mut self, i: usize, tag: &str, arg: i32) {
        if self.master() == Some(i) {
            self.nova.attacked = false;
            self.nova.selected = arg;
        }
        self.nova.damage = [0.; 4];
        if tag == "ult" && i == HIME {
            self.nova.remaining = self.nova.quota;
        }
    }
    pub(super) fn nova_after(&mut self, i: usize, tag: &str) {
        if tag == "ult" {
            if self.master() == Some(i) && !self.nova.attacked {
                self.add_march(1);
            }
            if i != TRI && self.nova.used & (1 << i) == 0 && self.can_act(TRI) {
                self.nova.used |= 1 << i;
                self.q.request(Act::new("busy", TRI, i as i32));
            }
            if self.nova.bene == Some(i) && self.eid(TING) > 0 {
                self.nova.e1_turns[i] = 1 + u8::from(self.normal_owner == i);
            }
        }
        self.nova.damage = [0.; 4];
    }
    pub(super) fn sword_before(&mut self, t: usize, mods: &mut Mods) {
        if self.u(MARCH).lc != 21010 {
            return;
        }
        if self.nova.sword_target != Some(t) {
            self.nova.sword_target = Some(t);
            self.nova.sword_stacks = 0;
        }
        mods.dmg += self.nova.sword_stacks as f64 * self.u(MARCH).cone[0];
    }
    pub(super) fn nova_hit(&mut self, i: usize, _t: usize, tag: &str, damage: f64) {
        if i == MARCH && self.u(MARCH).lc == 21010 {
            self.nova.sword_stacks = (self.nova.sword_stacks + 1).min(self.u(MARCH).cone[1] as i32);
        }
        if self.nova.zone > 0 && self.eid(TRI) >= 1 {
            if self.nova.in_zone {
                if i == TRI && tag == "additional" {
                    self.nova.pursued += damage;
                }
            } else if tag != "true" {
                self.nova.damage[i] += damage;
            }
        }
    }
    pub(super) fn nova_attack(&mut self, i: usize, tag: &str, targets: &[usize]) {
        let mut unique = Vec::with_capacity(targets.len());
        for &t in targets {
            if !unique.contains(&t) {
                unique.push(t);
            }
        }
        if self.nova.protocol && !self.nova.suppress {
            self.nova.charge =
                (self.nova.charge + unique.len() as i32).min(self.p(HIME, 26, 8) as i32);
            self.trigger();
        }
        if self.master() == Some(i) {
            self.nova.attacked = true;
            self.add_march(1);
            if self.eid(MARCH) >= 2
                && matches!(tag, "basic" | "skill")
                && !self.nova.pending
                && !self.nova.e2_used
                && self.can_act(MARCH)
            {
                self.nova.pending = true;
                let arg = if targets.len() == 1 {
                    code(targets[0])
                } else if self.nova.selected <= -10 {
                    self.nova.selected
                } else {
                    -1
                };
                self.q.request(Act::new("march_shifu", MARCH, arg));
            }
        }
        self.zone_attack(i, &unique);
        if let Some(beneficiary) = self.nova.bene {
            if i == beneficiary {
                let live: Vec<_> = targets.iter().copied().filter(|&t| self.alive(t)).collect();
                if !live.is_empty() {
                    let target = if live.len() == 1 {
                        live[0]
                    } else {
                        self.rng.choice(&live)
                    };
                    let coef = self.p(TING, 2, 0)
                        + if self.eid(TING) >= 4 {
                            self.u(TING).rank(4, 0)
                        } else {
                            0.
                        };
                    self.hit(
                        beneficiary,
                        target,
                        Hit {
                            force_atk: true,
                            elem: Some(Elem::Lightning),
                            ..Hit::new("additional", coef, 0.)
                        },
                    );
                }
            }
            if i == TING && tag == "basic" {
                let coef = self.p(TING, 4, 0);
                self.hit(
                    beneficiary,
                    targets[0],
                    Hit {
                        force_atk: true,
                        elem: Some(Elem::Lightning),
                        ..Hit::new("additional", coef, 0.)
                    },
                );
            }
        }
    }
    pub(super) fn nova_kill(&mut self, i: usize, err_bonus: f64) {
        if self.nova.bene == Some(i) && self.eid(TING) >= 2 && !self.nova.e2_kill[i] {
            self.nova.e2_kill[i] = true;
            let base = self.u(TING).rank(2, 0);
            self.energy(i, base, base * err_bonus);
        }
    }

    fn master(&self) -> Option<usize> {
        self.nova.master.filter(|&i| self.hp[i] > 0.)
    }
    fn add_march(&mut self, amount: i32) {
        let prior = self.nova.march;
        self.nova.march = (prior + amount).clamp(0, self.p(MARCH, 4, 2) as i32);
        let threshold = self.p(MARCH, 4, 0) as i32;
        if prior < threshold && self.nova.march >= threshold {
            self.adv(MARCH, 10000.);
        }
    }
    fn path_hit(&mut self, t: usize, parts: &[f64], coef: f64, mut tough: f64, tag: &'static str) {
        let master = self.master();
        if master.is_some() && master != Some(HIME) {
            tough *= 1. + self.p(MARCH, 2, 2);
        }
        for &ratio in parts {
            self.hit(MARCH, t, Hit::new(tag, coef * ratio, tough * ratio));
        }
        if master == Some(HIME) {
            self.hit(
                MARCH,
                t,
                Hit {
                    elem: Some(Elem::Fire),
                    ..Hit::new("additional", self.p(MARCH, 2, 1), 0.)
                },
            );
        }
    }
    fn march_act(&mut self, a: Act) {
        if a.0 == "skill" {
            self.spend(MARCH, -1, false);
            self.nova.master = Some(a.2 as usize);
            self.energy(MARCH, 30., 0.);
            return;
        }
        let Some(t) = self.target(a.2) else { return };
        if a.0 == "basic" {
            self.spend(MARCH, 1, false);
            self.energy(MARCH, 20., 0.);
            self.path_hit(t, &[0.4, 0.6], self.p(MARCH, 1, 0), 10., "basic");
            self.finish(MARCH, &[t], "basic", false, false);
            self.add_march(self.p(MARCH, 1, 1) as i32);
            return;
        }
        let mut count = (self.p(MARCH, 8, 3)
            + if self.nova.enhanced {
                self.p(MARCH, 3, 1)
            } else {
                0.
            }) as i32;
        let odds = self.p(MARCH, 8, 1)
            + if self.nova.enhanced {
                self.p(MARCH, 3, 2)
            } else {
                0.
            };
        for _ in 0..self.p(MARCH, 8, 2) as i32 {
            if self.rng.random() >= odds {
                break;
            }
            count += 1;
        }
        self.nova.in_eba = true;
        self.energy(MARCH, 30., 0.);
        for _ in 0..count {
            self.path_hit(t, &[1.], self.p(MARCH, 8, 0), 5., "basic");
        }
        self.finish(MARCH, &[t], "basic", false, false);
        self.nova.in_eba = false;
        self.nova.enhanced = false;
        self.add_march(-(self.p(MARCH, 4, 0) as i32));
        if let Some(j) = self.master() {
            self.nova.buffs[j] = self.u(MARCH).t(103, 2) as u8 + u8::from(self.normal_owner == j);
        }
    }
    fn march_follow(&mut self, arg: i32) {
        self.nova.pending = false;
        let targets = self.living();
        if targets.is_empty() || self.nova.e2_used {
            return;
        }
        let t = targets
            .iter()
            .copied()
            .find(|&t| code(t) == arg)
            .unwrap_or_else(|| self.rng.choice(&targets));
        self.nova.e2_used = true;
        self.city_followup(MARCH);
        self.path_hit(
            t,
            &[0.4, 0.6],
            self.u(MARCH).rank(2, 0),
            self.u(MARCH).rank(2, 3) / 3.,
            "fua",
        );
        self.energy(MARCH, self.u(MARCH).rank(2, 1), 0.);
        self.finish(MARCH, &[t], "fua", false, false);
        self.add_march(self.u(MARCH).rank(2, 2) as i32);
        self.actor_event(MARCH, "Shifu follow-up", code(t), false);
    }
    fn tribbie_act(&mut self, a: Act) {
        if a.0 == "skill" {
            self.spend(TRI, -1, false);
            self.nova.numinosity = self.p(TRI, 2, 1) as u8;
            self.energy(TRI, 30., 0.);
        } else {
            let group = self.blast(a.2);
            self.spend(TRI, 1, false);
            self.energy(TRI, 20., 0.);
            for (k, &t) in group.iter().enumerate() {
                self.hit(
                    TRI,
                    t,
                    Hit::new(
                        "basic",
                        self.p(TRI, 1, usize::from(k != 0)),
                        if k == 0 { 10. } else { 5. },
                    ),
                );
            }
            self.finish(TRI, &group, "basic", false, false);
        }
    }
    fn busy(&mut self) {
        if self.hp[TRI] <= 0. || self.cleared {
            return;
        }
        let live = self.live();
        if live.is_empty() {
            return;
        }
        self.city_followup(TRI);
        for &t in &live {
            self.hit(TRI, t, Hit::new("fua", self.p(TRI, 4, 0), 5.));
        }
        self.finish(TRI, &live, "fua", false, false);
        self.energy(TRI, 5., 0.);
        self.nova.stacks = (self.nova.stacks + 1).min(self.u(TRI).t(101, 1) as u8);
        self.nova.stack_time = self.u(TRI).t(101, 2) as u8;
        self.actor_event(TRI, "Busy as Tribbie", -1, false);
    }
    fn zone_attack(&mut self, i: usize, unique: &[usize]) {
        let total = std::mem::take(&mut self.nova.damage[i]);
        let mut count = unique.len();
        if count == 0 {
            return;
        }
        if i != TRI {
            self.energy(TRI, count as f64 * self.u(TRI).t(103, 1), 0.);
        }
        if self.nova.zone == 0 {
            return;
        }
        let mut max = 0.;
        let mut tied = Vec::new();
        for &t in unique {
            let hp = self.enemy_hp(t);
            if hp <= 0. || !self.alive(t) {
                continue;
            }
            if hp > max {
                max = hp;
                tied.clear();
            }
            if hp == max {
                tied.push(t);
            }
        }
        if tied.is_empty() {
            return;
        }
        let t = if tied.len() == 1 {
            tied[0]
        } else {
            self.rng.choice(&tied)
        };
        let mut rate = self.p(TRI, 3, 2);
        if self.eid(TRI) >= 2 {
            rate *= self.u(TRI).rank(2, 0);
            count += self.u(TRI).rank(2, 1) as usize;
        }
        self.nova.in_zone = true;
        self.nova.pursued = 0.;
        for _ in 0..count {
            self.hit(TRI, t, Hit::new("additional", rate, 0.));
        }
        if self.eid(TRI) >= 1 {
            let flat = self.u(TRI).rank(1, 0) * (total + self.nova.pursued);
            if flat > 0. {
                self.hit(
                    TRI,
                    t,
                    Hit {
                        flat_true: Some(flat),
                        ..Hit::new("true", 0., 0.)
                    },
                );
            }
        }
        self.nova.in_zone = false;
        self.nova.pursued = 0.;
    }
    fn ting_act(&mut self, a: Act) {
        if a.0 == "basic" {
            self.spend(TING, 1, false);
            self.energy(TING, 20., 0.);
            if let Some(t) = self.target(a.2) {
                for ratio in [0.3, 0.7] {
                    self.hit(
                        TING,
                        t,
                        Hit::new("basic", self.p(TING, 1, 0) * ratio, 10. * ratio),
                    );
                }
                self.finish(TING, &[t], "basic", false, false);
            }
        } else {
            let j = a.2 as usize;
            self.spend(TING, -1, false);
            self.energy(TING, 30., 0.);
            self.nova.haste = 1 + u8::from(self.normal_owner == TING);
            self.nova.bonus_atk = (self.u(j).base_atk * self.p(TING, 2, 1))
                .min(self.live_atk(TING) * self.p(TING, 2, 3));
            self.nova.bene = Some(j);
            self.nova.bene_turns = self.p(TING, 2, 2) as u8 + u8::from(self.normal_owner == j);
        }
    }
}
