//! Player kits and equipment for the two Himeko Nova loadout variants.
use super::*;
use services::{IMPRISON, SLOW, WEIGHTLESS};

fn tick(x: &mut u8) {
    *x = x.saturating_sub(1);
}
fn unique(targets: &mut Vec<usize>, i: usize) {
    if !targets.contains(&i) {
        targets.push(i);
    }
}

impl Battle<'_> {
    pub(super) fn refresh(&mut self) {
        for i in ALL {
            let u = self.config.units[i];
            let mut speed = if i == T && self.ting.haste > 0 {
                0.2
            } else {
                0.
            };
            if self.ting.e1[i] > 0 {
                speed += 0.2;
            }
            if self.mem.present {
                speed += 0.08;
            }
            if self.config.globals.shared_shadow {
                speed += self.stage.ally_speed_ratio(self, i);
            }
            self.spd[i] = u.spd + speed * u.base_spd;
            let cap = u.hp
                + if self.mem.deliverer && i == R {
                    0.24 * u.base_hp
                } else {
                    0.
                };
            if self.ally_max_hp[i] != cap {
                // Changing maximum HP alone is not a Mooncocoon rescue.
                if self.account.cocoon[i] == 0 || self.ally_hp[i] > 1. {
                    self.ally_hp[i] = (self.ally_hp[i] * cap / self.ally_max_hp[i]).min(cap);
                }
                self.ally_max_hp[i] = cap;
            }
        }
    }
    pub(super) fn begin(&mut self, a: usize, extra: bool) {
        self.active = Some(a);
        self.extra = extra;
        if !extra {
            self.gauge[a] = 0.;
            self.zero_at[a] = 0;
            if a == H {
                self.nova.sees = (self.nova.sees - 1).max(0);
                if self.nova.semaphore > 0 {
                    self.nova.uses = self.config.nova_cap();
                    self.nova.semaphore -= 1;
                }
                if self.nova.uses >= self.config.nova_cap() {
                    self.gain_energy(H, 5., 0.);
                }
            }
            self.ting.current = Some(a);
            self.ting.e2[a] = false;
            if a == T {
                self.gain_energy(T, 5., 0.);
            }
        }
        self.stage.on_player_turn_start(self, a, extra);
        if !extra {
            self.stage.expire_turn_control(self, a);
        }
        if !extra && !self.account_start(a) {
            return;
        }
        if !extra && self.stop.is_empty() && !self.stage.can_act(self, a) {
            // A disabled turn still consumes its clock and ticks turn effects,
            // without issuing an attack or adding a command to the plan.
            self.active = None;
            self.gauge[a] = 10000.;
            self.end_turn(a, false);
            self.refresh();
            if self.record {
                self.note(format!("{} turn skipped", short(a)));
            }
            return;
        }
        self.refresh();
        if self.record {
            self.note(format!(
                "{} {}",
                short(a),
                if extra { "extra" } else { "turn" }
            ));
        }
    }
    pub(super) fn end_turn(&mut self, a: usize, extra: bool) {
        if !extra {
            tick(&mut self.ting.life[a]);
            if self.ting.life[a] == 0 {
                self.ting.sacerdos[a] = 0;
            }
            tick(&mut self.welt.life[a]);
            if self.welt.life[a] == 0 {
                self.welt.retribution[a] = 0;
            }
            tick(&mut self.mem.support[a]);
            self.ting.current = None;
            tick(&mut self.ting.ult[a]);
            tick(&mut self.ting.e1[a]);
            if a == T {
                tick(&mut self.ting.haste);
            }
            if self.ting.bene == Some(a) {
                tick(&mut self.ting.bene_turns);
                if self.ting.bene_turns == 0 {
                    self.ting.bene = None;
                    self.ting.flat = 0.;
                }
            }
        }
        self.stage.on_player_turn_end(self, a, extra);
        self.account.firewall.end_turn(a, extra);
    }
    fn sacerdos(&mut self, target: usize) {
        self.ting.sacerdos[target] = (self.ting.sacerdos[target] + 1).min(2);
        self.ting.life[target] = 2;
    }
    pub(super) fn turn(&mut self, kind: Kind, a: usize, arg: i32) {
        if !self.extra {
            self.gauge[a] = 10000.;
        }
        if kind == Skill {
            self.stage.on_skill(self, a);
        }
        let e = self.config.e;
        match (a, kind) {
            (_, Assist) => self.press_assist(a),
            (H, Skill) => self.nova_skill(false),
            (W, Skill) => {
                self.sp -= 1;
                let mut targets = vec![];
                for j in 0..5 {
                    let i = if j == 0 {
                        index(arg)
                    } else {
                        let live = self.live_targets();
                        if live.is_empty() {
                            break;
                        }
                        self.draw("Edge of the Void", &live)
                    };
                    self.gain_energy(W, 6., 0.);
                    self.welt_hit(
                        i,
                        if e[W] >= 3 { 0.792 } else { 0.72 },
                        "skill",
                        10.,
                        &mut targets,
                    );
                }
                self.finish(W, &targets, "skill");
            }
            (R, Skill) => {
                self.sp -= 1;
                if self.mem.present {
                    self.mem.fraction =
                        (self.mem.fraction + if e[R] >= 3 { 0.66 } else { 0.6 }).min(1.);
                    self.charge(0.1);
                } else {
                    self.summon_mem();
                }
                self.gain_energy(R, 30., 0.);
                self.mem.deliverer = self.mem.present;
            }
            (T, Skill) => {
                let target = arg as usize;
                self.sacerdos(target);
                self.sp -= 1;
                self.gain_energy(T, 30., 0.);
                self.ting.haste = 1 + u8::from(self.ting.current == Some(T));
                let (scale, cap) = if e[T] >= 5 { (0.55, 0.27) } else { (0.5, 0.25) };
                self.ting.flat =
                    (self.config.units[target].base_atk * scale).min(self.atk(T) * cap);
                self.ting.bene = Some(target);
                self.ting.bene_turns = 3 + u8::from(self.ting.current == Some(target));
            }
            (R, Basic) if arg == -1 => {
                self.mem.joint = true;
                self.mem.epic -= 1;
                self.sp = (self.sp + 1).min(5);
                self.gain_energy(R, 30., 0.);
                let targets = self.live_targets();
                for &i in &targets {
                    let coef = if e[R] >= 5 { 1.32 } else { 1.2 };
                    self.hit(R, i, coef, "basic", 5.);
                    self.sprite_hit(i, coef, "basic", 5.);
                }
                self.finish(R, &targets, "basic");
                self.finish(R, &targets, "basic");
                self.charge(0.1);
                self.mem.deliverer = self.mem.present;
                self.mem.joint = false;
            }
            (_, Basic) => {
                let i = index(arg);
                self.sp = (self.sp + 1).min(5);
                self.gain_energy(a, 20., 0.);
                let coef = self.config.basic(a);
                match a {
                    W => self.welt_hit(i, coef, "basic", 10., &mut vec![]),
                    T => {
                        for part in [0.3, 0.7] {
                            self.hit(T, i, coef * part, "basic", 10. * part);
                        }
                    }
                    _ => self.hit(a, i, coef, "basic", 10.),
                }
                self.finish(a, &[i], "basic");
                if a == R {
                    self.mem.deliverer = self.mem.present;
                }
            }
            _ => unreachable!(),
        }
        if kind == Assist && a == H {
            self.closing = true;
        } else {
            self.end_turn(a, self.extra);
        }
        self.active = None;
        self.extra = false;
        self.refresh();
        if self.record {
            self.note(format!("{} {}", short(a), kind.label()));
        }
    }
    pub(super) fn ultimate(&mut self, a: usize, arg: usize) {
        if a == H {
            self.nova.remaining = self.config.nova_quota();
        } else if self.nova.protocol == Protocol::Verdict {
            self.nova.verdict = (self.nova.verdict + 1).min(2);
            self.trigger_nova();
        }
        self.points += self.stage.pl_per_ult();
        self.stage.on_ultimate(self, a);
        if a == T {
            self.sacerdos(arg);
        }
        self.energy[a] = 0.;
        if a != R {
            self.gain_energy(a, if a == W { 10. } else { 5. }, 0.);
        }
        match a {
            H => {
                self.nova.source = (self.nova.source + 3).min(self.config.nova_source());
                self.starblazer(6);
                self.nova.sees = (self.nova.sees - 1).max(0);
            }
            W => {
                let targets = self.live_targets();
                let mut seen = vec![];
                let (coef, delay) = self.config.welt_ult();
                for p in [0.1, 0.9] {
                    for &i in &targets {
                        self.welt_hit(i, p * coef, "ult", 20. * p, &mut seen);
                    }
                }
                for &i in &targets {
                    if self.debuff(i, IMPRISON) {
                        self.enemies[i].gauge += 10000. * delay;
                    }
                }
                self.finish(W, &targets, "ult");
                for i in self.live_targets() {
                    self.debuff(i, WEIGHTLESS);
                }
            }
            R => {
                self.summon_mem();
                self.charge(0.4);
                let live = self.live_targets();
                for &i in &live {
                    self.sprite_hit(
                        i,
                        if self.config.e[R] >= 5 { 2.64 } else { 2.4 },
                        "ult",
                        20.,
                    );
                }
                self.finish(R, &live, "ult");
                self.gain_energy(R, 5., 0.);
                self.mem.epic = (self.mem.epic + 1).min(2);
            }
            T => {
                self.ting.ult[arg] = 2;
                self.gain_energy(arg, 0., if self.config.e[T] >= 6 { 60. } else { 50. });
            }
            _ => unreachable!(),
        }
        if self.config.e[T] >= 1 && self.ting.bene == Some(a) {
            self.ting.e1[a] = 1 + u8::from(self.ting.current == Some(a));
        }
        if a == W {
            self.adv_gauge(a, 2500.);
        }
        if a == T {
            let distance = 10000. * [0.16, 0.18, 0.20, 0.22, 0.24][self.config.s[T] - 1];
            for i in ALL {
                self.adv_gauge(i, distance);
            }
            if self.mem.present {
                self.adv_gauge(MEM, distance);
            }
        }
        self.refresh();
        if self.record {
            self.note(format!("{} ult", short(a)));
        }
    }
    fn welt_hit(&mut self, i: usize, coef: f64, tag: &str, tough: f64, seen: &mut Vec<usize>) {
        let slowed = self.speed_mod(i) < 0.;
        let e = self.config.e[W];
        let boost = e >= 6 && matches!(tag, "skill" | "ult") && slowed;
        self.welt_packet(i, coef, tag, tough, boost);
        if !seen.contains(&i) {
            seen.push(i);
            if matches!(tag, "basic" | "skill") {
                self.welt_packet(
                    i,
                    coef * if tag == "skill" { 1.2 } else { 0.8 },
                    "additional",
                    0.,
                    boost,
                );
            }
            if e >= 1 && tag != "basic" && self.enemies[i].debuffs[WEIGHTLESS] > 0 {
                self.welt_packet(i, 0.4 * self.config.welt_ult().0, "additional", 0., boost);
            }
        }
        if slowed {
            self.welt_packet(i, if e >= 5 { 1.1 } else { 1. }, "additional", 0., boost);
            if e >= 2 {
                self.gain_energy(W, 3., 0.);
            }
        }
        if tag == "skill" {
            self.debuff(i, SLOW);
        }
    }
    pub(super) fn dimension(&mut self) {
        let targets = self.live_targets();
        for &i in &targets {
            self.enemies[i].gauge += 5000.;
            self.hit(R, i, 1., "tech", 0.);
        }
        self.finish(R, &targets, "tech");
    }
    fn summon_mem(&mut self) {
        if self.mem.present {
            return;
        }
        self.mem.present = true;
        self.mem.gauge = 10000.;
        self.mem.fraction = 1.;
        self.charge(if self.mem.first { 0.9 } else { 0.5 });
        self.mem.first = false;
    }
    pub(super) fn mem_turn(&mut self) {
        self.mem.gauge = 10000.;
        if self.mem.charge >= 1. {
            self.mem.prompt = true;
            self.note("Mem ready");
            return;
        }
        self.charge(0.05);
        let mut targets = vec![];
        for _ in 0..4 {
            let live = self.live_targets();
            if live.is_empty() {
                break;
            }
            let i = self.draw("Mem", &live);
            self.sprite_hit(
                i,
                if self.config.e[R] >= 5 { 0.396 } else { 0.36 },
                "summon",
                5.,
            );
            unique(&mut targets, i);
        }
        for i in self.live_targets() {
            self.sprite_hit(
                i,
                if self.config.e[R] >= 5 { 0.99 } else { 0.9 },
                "summon",
                10.,
            );
            unique(&mut targets, i);
        }
        self.finish(R, &targets, "summon");
        self.gain_energy(R, 10., 0.);
        tick(&mut self.mem.support[MEM]);
        self.mem_attacks += 1;
        self.note("Mem attack");
    }
    pub(super) fn support(&mut self, arg: usize) {
        self.mem.prompt = false;
        self.mem.charge = 0.;
        self.mem.support[arg] = 3;
        if arg != MEM {
            self.adv_gauge(arg, 10000.);
        }
        self.gain_energy(R, 10., 0.);
        tick(&mut self.mem.support[MEM]);
        self.refresh();
        if self.record {
            self.note(format!("Mem support {}", short(arg)));
        }
    }
}
