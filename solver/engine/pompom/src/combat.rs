use super::*;

/// Distinguish the actual attacker from the source of scaling stats.
/// Pearl's Enhanced Basic borrows the archetype's sheet but keeps Ice.
#[derive(Clone, Copy)]
pub(super) struct Hit {
    pub coef: f64,
    pub tough: f64,
    pub elation: bool,
    pub pts: Option<f64>,
    pub mult: f64,
    pub merry: f64,
    pub skill: bool,
    pub ult: bool,
    pub limbo: bool,
    pub bounce: usize,
    pub borrow: usize,
    pub rider: bool,
}
impl Hit {
    pub fn ordinary(coef: f64, tough: f64) -> Self {
        Self {
            coef,
            tough,
            elation: false,
            pts: None,
            mult: 1.,
            merry: 0.,
            skill: false,
            ult: false,
            limbo: false,
            bounce: 0,
            borrow: NONE,
            rider: false,
        }
    }
    pub fn el(coef: f64, tough: f64) -> Self {
        Self {
            elation: true,
            ..Self::ordinary(coef, tough)
        }
    }
    pub fn points(self, n: f64) -> Self {
        Self {
            pts: Some(n),
            ..self
        }
    }
}

impl Sim<'_> {
    pub(super) fn mushy_bonus(&self, target: usize) -> f64 {
        sum(self
            .mushy
            .casters(target)
            .map(|k| self.unit(k).cone.values[1]))
    }
    pub(super) fn cones(&mut self, i: usize) {
        if self.moc.is_some() {
            self.board_cone(i);
        }
        let x = self.unit(i);
        if x.cavern == 130 {
            self.diviner = true;
        }
        if x.lc == 23058 {
            self.flower_vuln = x.cone.values[1];
            self.flowers = x.cone.values[2] as i32;
        } else if x.lc == 21064 && self.moc.is_none() {
            let turns = x.cone.values[2] as u8;
            self.mushy.grant(self.live(), i, turns);
        }
    }
    fn crit(&self, i: usize) -> (f64, f64) {
        let u = self.unit(i);
        let (mut cr, mut cd) = (u.cr, u.cd + self.c.king(0.30));
        if self.fortune > 0 {
            let f = &self.unit(self.c.fortune).cone.values;
            cr += f[1];
            cd += f[2]
        }
        cd = cd + u.cone.cd + self.c.team_cd;
        let keel = if self.moc.is_some() {
            0.1 * ALL
                .into_iter()
                .filter(|&k| self.unit(k).planar == 310 && self.live_res(k) >= 0.30 - 1e-6)
                .count() as f64
        } else {
            self.c.keel
        };
        cd += keel + self.dream.crit_damage(i);
        if self.aha_cd[i] > 0 {
            cd += self.unit(A).skills.talent[8]
        }
        if self.converging && self.c.converging {
            cd += 0.12
        }
        if u.cavern == 130 {
            cr += if u.panel_spd >= 160. {
                0.18
            } else if u.panel_spd >= 120. {
                0.10
            } else {
                0.
            }
        }
        cd += self.punk.crit_damage(i);
        match i {
            Y => {
                cd += 0.60;
            }
            E => {
                cr += 0.30;
                if u.e >= 2 {
                    cd += u.rank[2][0]
                }
            }
            A if self.ascend > 0 => cr += u.faces[2],
            _ => (),
        }
        (cr.min(1.), cd)
    }
    fn own(&self, i: usize) -> f64 {
        let x = self.unit(i);
        let mut v = x.el;
        let y = self.unit(Y);
        if self.zone > 0 && y.e >= 2 {
            v += y.rank[2][0]
        }
        if x.planar == 325 {
            v += 0.08
        }
        match i {
            Y => {
                let s = self.speed(i);
                if s >= 120. {
                    v += 0.30 + (s - 120.).floor().min(200.) * 0.01
                }
            }
            P => {
                let t = &x.trace[0];
                let excess = self.defense(P) - t[0];
                if excess >= 0. {
                    v += t[1] + (excess.min(t[4]) / t[2]).floor() * t[3]
                }
            }
            A => {
                let s = self.speed(i);
                v += if s >= 150. {
                    1.5
                } else if s >= 125. {
                    1.2
                } else {
                    0.
                }
            }
            E => v += x.skills.talent[4] * self.crit(E).1,
            _ => (),
        }
        if self.emanator == i {
            v += self.unit(A).skills.skill[0]
        }
        v += x.cone.flat
            + self.c.team_el
            + if self.unit(P).e >= 1 {
                self.unit(P).rank[1][2]
            } else {
                0.
            };
        if self.diviner && self.c.diviner {
            v += 0.1
        }
        if self.c.buff == Buff::Magic {
            v += 0.60
        }
        v + self.dream.elation(i)
    }
    pub(super) fn elation(&self, i: usize) -> f64 {
        self.own(i)
            + if self.zone > 0 {
                self.unit(Y).skills.skill[1] * self.own(Y)
            } else {
                0.
            }
    }
    pub(super) fn vulnerability(&self) -> f64 {
        let mut v = 0.;
        if self.woe > 0 {
            v += 0.16
        }
        if self.fox_vuln > 0 {
            v += 0.12
        }
        if self.flowers > 0 {
            v += self.flower_vuln
        }
        v
    }
    pub(super) fn roll(&mut self, initial: &[usize]) -> usize {
        let live = self.live();
        let pool = if live.is_empty() { initial } else { &live };
        let target = self.rng.choice(pool);
        if self.rolls.is_some() && pool.len() > 1 {
            self.record_bounce(target, pool)
        } else {
            target
        }
    }
    pub(super) fn hit(&mut self, attacker: usize, t: usize, h: Hit) {
        self.observe_planars();
        let i = if h.borrow != NONE { h.borrow } else { attacker };
        let u = self.unit(i);
        let element = ELEMENT[attacker];
        if (!h.limbo || self.moc.is_some()) && !self.alive(t) {
            return;
        }
        let stage = self
            .moc
            .is_some()
            .then(|| self.target_stats(t, attacker, i, h.elation));
        let mut vuln = stage
            .as_ref()
            .map_or_else(|| self.vulnerability(), |s| s.vuln);
        let (res, dr, tm) = if let Some(s) = &stage {
            (s.res, s.reduction, s.stance)
        } else if t == 0 {
            if self.immune(element) {
                self.blocked(attacker, t, h);
                return;
            }
            if self.broken {
                vuln += 1.
            }
            (
                if element == 4 { 0.60 } else { 0. },
                1. - (if self.broken { 1. } else { 0.50 }) * self.guard(),
                self.tough_mult(),
            )
        } else {
            let a = &self.adds[t - 1];
            let same = a.element == element;
            if same && a.field {
                self.blocked(attacker, t, h);
                return;
            }
            if a.exposed {
                vuln += 0.30
            }
            let res = if same {
                0.80 - if a.exposed { 0.60 } else { 0. }
            } else {
                0.
            };
            (res, if a.field { 0.75 } else { 0. }, 0.9)
        };
        let y = self.unit(Y);
        let p = self.unit(P);
        let aha = self.unit(A);
        let mut pen = if self.respen[i] > 0 {
            y.skills.ult[1]
        } else {
            0.
        };
        if i == E && u.e >= 1 {
            pen += 0.20
        }
        if self.learn > 0 && p.e >= 6 {
            pen += p.rank[6][0]
        }
        if stage.is_none() && self.ink[t] > 0 {
            vuln += p.cone.values[3]
        }
        let (rate, cd) = self.crit(i);
        let allowed = stage.as_ref().is_none_or(|s| s.can_crit);
        let mut critical = allowed && (rate >= 1. || self.rng.random() < rate);
        if self.rolls.is_some() && allowed && rate > 0. && rate < 1. {
            critical = self.record_crit(t, rate, critical);
        }
        let cm = if critical { 1. + cd } else { 1. };
        let mut ignore = self.cone_ignore + u.cone.ignore;
        if h.elation {
            if y.e >= 1 {
                ignore += 0.20
            }
            if u.cavern == 129 {
                ignore += 0.10 + (self.total_pl / 5).min(10) as f64 * 0.01
            }
            if u.lc == 23057 {
                ignore += 0.20 + 0.04 * (u.s - 1) as f64
            }
        }
        if self.ascend > 0 && matches!(i, E | A) {
            ignore += u.faces[1]
        }
        if i == E && u.e >= 4 {
            ignore += u.rank[4][0]
        }
        let defense =
            1000. / (1000. + stage.as_ref().map_or(1100., |s| s.defense) * (1. - ignore).max(0.));
        let break_mitigation = stage.as_ref().map_or(0., |s| {
            let mut base = self.cone_ignore + u.cone.ignore;
            if self.ascend > 0 && matches!(i, E | A) {
                base += u.faces[1]
            }
            if i == E && u.e >= 4 {
                base += u.rank[4][0]
            }
            1000. / (1000. + s.defense * (1. - base).max(0.))
                * (1. - (res - pen))
                * (1. + vuln)
                * (1. - dr)
        });
        let before = self.before_hit_detail(t);
        let mut factors = None;
        let dmg = if h.elation {
            let mut merry = h.merry;
            if p.e >= 2 {
                merry += p.rank[2][0]
            }
            vuln += stage
                .as_ref()
                .map_or_else(|| 0.15 + self.mushy_bonus(t), |s| s.elation_vuln);
            if aha.e >= 1 {
                merry += 0.15
            }
            if y.e >= 6 {
                merry += y.rank[6][0]
            }
            if i == E && u.e >= 6 {
                merry += u.rank[6][0] + (self.cb(E) / 100.).floor().min(10.) * u.rank[6][2]
            }
            let mult = if self.yao_instant && !h.rider {
                h.mult * y.rank[4][0]
            } else {
                h.mult
            };
            let mut points = h.pts.unwrap_or_else(|| self.cb(i));
            if attacker == A && aha.e >= 4 {
                points += aha.rank[4][0] * sum([E, Y, P].into_iter().map(|j| self.cb(j)))
            }
            let n = (points + 1e-8).floor();
            let mut el = self.elation(i);
            if h.rider {
                el = el.max(self.elation(Y))
            }
            if before.is_some() {
                factors = Some(json!({"base":7535.107, "mult":mult,"elation":el,
                    "points":n,"merry":merry}));
            }
            7535.107
                * h.coef
                * mult
                * cm
                * (1. + el)
                * (1. + 5. * n / (n + 240.))
                * (1. + merry)
                * defense
                * (1. - (res - pen))
                * (1. + vuln)
                * (1. - dr)
                * tm
        } else {
            if h.skill {
                vuln += self.c.king(0.25)
            }
            let boost = u.dmg
                + if self.c.buff == Buff::Banana && (h.skill || h.ult) {
                    0.50
                } else {
                    0.
                }
                + stage.as_ref().map_or(0., |s| s.dmg_bonus);
            let stat = if i == P {
                self.defense(i)
            } else {
                u.atk
                    + stage.as_ref().map_or(0., |s| s.atk_bonus * u.base_atk)
                    + self.city.attack(i) * u.base_atk
            };
            if before.is_some() {
                factors = Some(json!({"base":stat,"mult":h.mult,"boost":boost}));
            }
            stat * h.coef
                * h.mult
                * cm
                * (1. + boost)
                * defense
                * (1. - (res - pen))
                * (1. + vuln)
                * (1. - dr)
                * tm
        };
        if self.rec.as_ref().is_some_and(|r| r.trace) {
            let target = self.packet_target(t);
            let kind = if h.elation { "elation" } else { "ordinary" };
            let tough = stage.as_ref().map_or(self.tough, |s| s.tough);
            self.rec.as_mut().unwrap().packets.push(json!([
                attacker, target, kind, h.coef, critical, dmg, tough
            ]));
        }
        if stage.is_some() {
            self.board_damage(attacker, t, dmg, h.tough, h.elation, break_mitigation);
        } else {
            if let Some(amount) = self.instant_damage.as_mut() {
                *amount += dmg
            }
            let tough = if t == 0 && element != 4 { h.tough } else { 0. };
            self.apply(t, dmg, tough, attacker, h.elation, false);
        }
        if let Some(before) = before {
            let kind = if h.elation { "elation" } else { "ordinary" };
            self.finish_hit_detail(t,before,json!({"actor":attacker,"stats":i,"kind":kind,"damage":dmg,
                "bounce":h.bounce,"coef":h.coef,"crit":critical,"rate":rate,"cd":cd,"crit_mult":cm,
                "def_mult":defense,"res":res,"pen":pen,"vuln":vuln,"reduction":dr,"stance":tm,"factors":factors}));
        }
    }

    pub(super) fn post(&mut self, i: usize, targets: &[usize], spent: bool, mut elation: bool) {
        if !targets.is_empty() && self.pearl_proc[i] {
            self.pearl_proc[i] = false;
            let p = self.unit(P);
            let coef = p.skills.elation[3] * if p.e >= 4 { 1. + p.rank[4][0] } else { 1. };
            for (k, &t) in targets.iter().enumerate() {
                if !self.alive(t) || targets[..k].contains(&t) {
                    continue;
                }
                elation = true;
                self.hit(i, t, Hit::el(coef, 0.).points(self.cb(i)));
            }
        }
        let mut riders = 0u8;
        let yc = self.cb(Y);
        if yc > 0. && !targets.is_empty() {
            let mult = if self.ascend > 0 {
                1. + self.unit(Y).faces[0]
            } else {
                1.
            };
            for _ in 0..if spent { 2 } else { 1 } {
                let t = if self.moc.is_some() {
                    let pool = targets
                        .iter()
                        .copied()
                        .filter(|&t| self.alive(t))
                        .collect::<Vec<_>>();
                    if pool.is_empty() {
                        break;
                    }
                    self.rng.choice(&pool)
                } else {
                    let mut pool = [0; 5];
                    let mut n = 0;
                    for &t in targets {
                        if self.alive(t) {
                            pool[n] = t;
                            n += 1
                        }
                    }
                    if n == 0 {
                        break;
                    }
                    let t = self.rng.choice(&pool[..n]);
                    riders |= 1 << t;
                    t
                };
                self.hit(
                    i,
                    t,
                    Hit {
                        mult,
                        rider: true,
                        ..Hit::el(self.unit(Y).skills.talent[0], 0.).points(yc)
                    },
                );
            }
        }
        if self.moc.is_some() {
            self.board_post(i, targets);
            return;
        }
        let mut due = [0; 4];
        for &t in targets {
            if t == 0 {
                continue;
            }
            let a = &mut self.adds[t - 1];
            if a.field && !a.dead && a.tally < 16 {
                a.tally = (a.tally
                    + if elation || riders & (1 << t) != 0 {
                        2
                    } else {
                        1
                    })
                .min(16);
                if a.tally == 16 {
                    due[a.element] = t
                }
            }
        }
        for k in [3, 0, 2, 1] {
            if due[k] > 0 {
                self.q.request(Ability::Field(due[k]))
            }
        }
        self.settle_kills()
    }
}
