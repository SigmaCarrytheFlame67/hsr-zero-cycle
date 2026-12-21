//! Per-packet modifiers and per-attack callbacks are intentionally separate.
//! A KO can affect later bounce selection but kill Energy arrives only after
//! riders and force-field tallies for this attack.
use super::*;

#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Mods {
    pub atk: f64,
    pub flat_atk: f64,
    pub def: f64,
    pub flat_def: f64,
    pub flat_hp: f64,
    pub spd: f64,
    pub hp: f64,
    pub crit: f64,
    pub be: f64,
    pub merry: f64,
    pub wbe: f64,
    pub final_mult: f64,
    pub cd: f64,
    pub dmg: f64,
    pub pen: f64,
    pub vuln: f64,
    pub ignore: f64,
    pub ignore_weak: bool,
}

#[derive(Clone, Copy, Debug)]
pub(super) struct Hit {
    pub tag: &'static str,
    pub coef: f64,
    pub tough: f64,
    pub elem: Option<Elem>,
    pub flat: Option<f64>,
    pub memo: bool,
    pub joy: bool,
    pub force_atk: bool,
    pub points: Option<f64>,
    pub orig: f64,
    pub merry: f64,
    pub limbo: bool,
    pub owner: Option<usize>,
    pub elation: Option<f64>,
    pub flat_true: Option<f64>,
}
impl Hit {
    pub(super) fn new(tag: &'static str, coef: f64, tough: f64) -> Self {
        Self {
            tag,
            coef,
            tough,
            elem: None,
            flat: None,
            memo: false,
            joy: false,
            force_atk: false,
            points: None,
            orig: 1.,
            merry: 0.,
            limbo: false,
            owner: None,
            elation: None,
            flat_true: None,
        }
    }
    pub(super) fn joy(tag: &'static str, coef: f64, tough: f64, n: f64) -> Self {
        Self {
            joy: true,
            points: Some(n),
            ..Self::new(tag, coef, tough)
        }
    }
}
fn defense(ignore: f64) -> f64 {
    1000. / (1000. + 1100. * (1. - ignore).max(0.))
}

impl State {
    pub(super) fn mods(&self, i: usize, t: Option<usize>, tag: &str) -> Mods {
        let mut mods = if self.sw() {
            self.arcade_mods(i)
        } else if self.wave() {
            self.summer_mods(i, t, tag)
        } else {
            self.nova_mods(i, t, tag)
        };
        self.cone_mods(&mut mods, i, tag);
        mods.atk += self.city.attack(i);
        mods
    }
    fn crit_stats(&self, i: usize) -> (f64, f64) {
        let u = self.u(i);
        let mut cr = u.cr;
        let mut cd = u.cd + if self.moc.is_some() { 0. } else { 0.30 };
        if self.sw() && self.revel.fortune > 0 {
            cr += self.u(YG).cone[1];
            cd += self.u(YG).cone[2];
        }
        cd += self.cfg.keel + self.dream.crit_damage(i);
        self.cone_crit(i, &mut cr, &mut cd);
        if self.sw() {
            cd += self.sparx_team_cd();
        }
        if self.wave() && self.summer.aha.cd[i] > 0 {
            cd += self.p(AHA, 4, 8);
        }
        if self.converging && self.cfg.city {
            cd += 0.12;
        }
        if u.cavern == 130 {
            cr += if u.spd >= 160. {
                0.18
            } else if u.spd >= 120. {
                0.10
            } else {
                0.
            };
        }
        cd += self.punk.crit_damage(i);
        if self.sw() {
            if i == SW {
                (cr, cd) = self.sw_crit(cr, cd);
            } else if i == YG {
                cd += 0.60;
            }
        }
        if self.wave() && i == AHA && self.summer.aha.ascend > 0 {
            cr += self.faces(AHA, 2);
        }
        (cr.min(1.), cd)
    }
    pub(super) fn vuln(&self) -> f64 {
        let mut value = if self.revel.woe > 0 { 0.16 } else { 0. };
        if self.sw() && self.eid(SW) >= 1 && self.arcade.god {
            value += self.u(SW).rank(1, 1);
        }
        value
    }
    pub(super) fn hit(&mut self, i: usize, t: usize, h: Hit) -> f64 {
        self.observe_planars();
        let su = h.owner.unwrap_or(i);
        let elem = h.elem.unwrap_or_else(|| self.u(i).elem);
        let is_true = h.flat_true.is_some();
        if self.wave()
            && !is_true
            && matches!(
                h.tag,
                "basic" | "skill" | "fua" | "ult" | "elation" | "summon" | "tech" | "farm"
            )
        {
            self.bird_attack_start(i, h.memo);
        }
        let (mut res, dr, mut vuln, tough_mult);
        let tag = self.moc_tag(&h);
        let board = if self.moc.is_some() {
            if !self.alive(t) {
                return 0.;
            }
            Some(self.moc_target(t, i, elem, tag))
        } else {
            None
        };
        let def = |ignore: f64| {
            board.as_ref().map_or_else(
                || defense(ignore),
                |e| 1000. / (1000. + e.defense * (1. - ignore).max(0.)),
            )
        };
        if let Some(e) = board.as_ref() {
            res = e.res;
            dr = 1. - e.scale;
            vuln = e.vuln;
            tough_mult = e.stance;
        } else if t == KING {
            if (!h.limbo && self.boss.hp <= 0.) || (!is_true && self.immune(elem)) {
                return 0.;
            }
            res = if elem.weak() { 0. } else { 0.60 };
            dr = 1. - if self.boss.broken { 1. } else { 0.5 } * self.boss.antibac();
            vuln = self.vuln() + if self.boss.broken { 1. } else { 0. };
            tough_mult = self.boss.multiplier();
            if self.sw() && self.eid(SW) >= 6 {
                res = if res == 0. {
                    -self.u(SW).rank(6, 0)
                } else {
                    0.
                };
            }
        } else {
            let a = &self.adds[t - 1];
            let same = elem == a.elem && (!is_true || h.memo);
            if (!h.limbo && a.dead) || (a.field && same) {
                return 0.;
            }
            res = if same {
                0.80 - if a.disheartened { 0.60 } else { 0. }
            } else {
                0.
            };
            dr = if a.field { 0.75 } else { 0. };
            vuln = self.vuln() + if a.disheartened { 0.30 } else { 0. };
            tough_mult = 0.9;
            if self.sw() && self.eid(SW) >= 6 {
                res = if same {
                    if a.disheartened {
                        -0.60
                    } else {
                        0.
                    }
                } else {
                    -self.u(SW).rank(6, 0)
                };
            }
        }
        if self.sw() && self.moc.is_none() && self.gear.ink[t] > 0 {
            vuln += self.u(PE).cone[3];
        }
        if self.wave() && i == DAHLIA && !is_true && h.tag != "break" {
            self.dahlia_cone_hit(t);
        }
        let mut pen = if self.revel.respen[su] > 0 {
            self.p(YG, 3, 1)
        } else {
            0.
        };
        if self.is_nova() && su == HIME && self.eid(HIME) >= 6 && elem == Elem::Fire {
            pen += self.u(HIME).rank(6, 0);
        }
        let mut m = self.mods(su, Some(t), h.tag);
        if self.is_nova() && i == MARCH {
            self.sword_before(t, &mut m);
        }
        if h.memo {
            self.bird_delta(&mut m);
        }
        let (cr, base_cd) = self.crit_stats(su);
        let cd = base_cd + m.cd;
        let cr = cr + m.crit;
        pen += m.pen;
        vuln += m.vuln;
        if self.pearl.learn > 0 {
            pen += self.pearl.pen;
        }
        let crit = !is_true
            && h.tag != "break"
            && board.as_ref().is_none_or(|e| e.can_crit)
            && (cr >= 1. || self.rng.random() < cr);
        let crit_m = if crit { 1. + cd } else { 1. };
        let u = self.u(su);
        let mut shared_ignore = 0.;
        if self.wave() {
            shared_ignore = self.summer.aha.aura;
            if su == AHA && self.summer.aha.ascend > 0 {
                shared_ignore += self.faces(AHA, 1);
            }
        }
        let mut damage = if let Some(flat) = h.flat_true {
            flat
        } else if h.joy {
            let mut merry = h.merry + m.merry + self.pearl.merry;
            vuln += board
                .as_ref()
                .map_or_else(|| 0.15 + self.mushy_bonus(t), |e| e.elation_vuln);
            let mut ignore = shared_ignore
                + if self.sw() && self.eid(YG) >= 1 {
                    0.20
                } else {
                    0.
                };
            if u.cavern == 129 {
                ignore += 0.10 + (self.pl_total / 5).min(10) as f64 * 0.01;
            }
            ignore += self.cone_ignore(su);
            if self.sw() && self.eid(YG) >= 6 {
                merry += self.u(YG).rank(6, 0);
            }
            if self.wave() && self.eid(AHA) >= 1 {
                merry += 0.15;
            }
            let mut original = h.orig;
            if self.revel.yao_instant && h.tag != "rider" {
                original *= self.u(YG).rank(4, 0);
            }
            let mut pts = h.points.unwrap_or_else(|| self.cb(su));
            if self.wave() && i == AHA && self.eid(AHA) >= 4 {
                pts += self.u(AHA).rank(4, 0)
                    * SLOTS
                        .filter(|&j| j != AHA && self.hp[j] > 0.)
                        .map(|j| self.cb(j))
                        .sum::<f64>();
            }
            let n = (pts + 1e-8).floor();
            let el = h.elation.unwrap_or_else(|| self.elation(su));
            ignore += m.ignore;
            7535.107
                * h.coef
                * original
                * crit_m
                * (1. + el)
                * (1. + 5. * n / (n + 240.))
                * (1. + merry)
                * def(ignore)
                * (1. - (res - pen))
                * (1. + vuln)
                * (1. - dr)
                * tough_mult
        } else {
            let skill = h.tag == "skill";
            if skill && board.is_none() {
                vuln += 0.25;
            }
            let mut boost = u.bonus;
            if self.cfg.buff == Buff::Banana && (skill || h.tag == "ult") {
                boost += 0.5;
            }
            if let Some(e) = board.as_ref() {
                boost += e.basic_bonus + self.board().unwrap().ally_dmg_bonus(su);
            }
            boost += m.dmg;
            if h.tag == "break" {
                boost = 0.;
            }
            let base = if h.flat.is_some() {
                0.
            } else if self.sw() && su == PE {
                if board.is_some() {
                    self.live_def(su)
                } else {
                    u.defense + 240. + u.base_def * m.def + m.flat_def
                }
            } else if (self.is_nova() && su == TRI && !h.force_atk) || (self.wave() && su == ROBIN)
            {
                self.max_hp[su]
            } else {
                self.raw_atk(su) + u.base_atk * m.atk + m.flat_atk
            };
            let ignore = shared_ignore
                + if self.is_nova() && su == HIME && u.lc == 23060 {
                    u.cone[6]
                } else {
                    0.
                };
            (base * h.coef + h.flat.unwrap_or(0.))
                * h.orig
                * crit_m
                * (1. + boost)
                * def(ignore + m.ignore)
                * (1. - (res - pen))
                * (1. + vuln)
                * (1. - dr)
                * tough_mult
        };
        if !is_true && m.final_mult != 0. {
            damage *= (1. + m.final_mult).max(0.);
        }
        if let Some(e) = board.as_ref() {
            let effective = h.tough * (1. + m.wbe);
            let weak = e.weak || m.ignore_weak || self.wave() && self.wave_weakness(t, elem);
            let break_mods = self.mods(i, Some(t), "break");
            let mitigation = def(shared_ignore + break_mods.ignore)
                * (1. - res + pen)
                * (1. + e.vuln + break_mods.vuln)
                * e.scale
                * (1. + break_mods.final_mult);
            let recorded = self.moc_packet(
                hsr_stages::HitPacket {
                    actor: i,
                    target: t,
                    element: elem.element(),
                    tag,
                    elation: h.joy,
                    damage,
                    toughness: effective,
                    ignore_weakness: weak,
                    break_effect: self.u(i).be + break_mods.be,
                    break_mitigation: mitigation,
                },
                crit,
            );
            if self.sw() {
                if let Some(amount) = self.arcade.sword.as_mut() {
                    *amount += recorded;
                }
            } else if self.is_nova() {
                self.nova_hit(i, t, h.tag, recorded);
            } else if !is_true {
                self.summer_hit(recorded);
                if effective > 0. && !h.memo && !e.locked {
                    self.dahlia_record(i, t, effective, e.broken, weak, h.tag);
                }
            }
            return damage;
        }
        let weak = if self.wave() {
            self.wave_weakness(t, elem)
        } else {
            elem.weak() || m.ignore_weak || (self.sw() && self.eid(SW) >= 6)
        };
        let was_broken = t == KING && self.boss.broken;
        let effective = h.tough * (1. + m.wbe);
        let tough = if t == KING && weak { effective } else { 0. };
        if self.wave() && !is_true {
            self.summer_hit(damage);
        }
        self.apply(t, damage, tough, false, i, h.joy);
        if self.sw() {
            if !is_true {
                if let Some(sum) = self.arcade.sword.as_mut() {
                    *sum += damage;
                }
            }
        } else if self.is_nova() {
            self.nova_hit(i, t, h.tag, damage);
        } else if effective > 0. && !h.memo {
            self.dahlia_record(i, t, effective, was_broken, weak, h.tag);
        }
        damage
    }

    pub(super) fn finish(
        &mut self,
        i: usize,
        targets: &[usize],
        tag: &'static str,
        spent: bool,
        mut elation: bool,
    ) {
        if targets.is_empty() {
            return;
        }
        let mut riders = 0u8;
        if self.sw() {
            if self.pearl_rider(i, targets) {
                elation = true;
            }
            let held = self.cb(YG);
            if held > 0. {
                for _ in 0..if spent { 2 } else { 1 } {
                    let live: Vec<_> = targets.iter().copied().filter(|&t| self.alive(t)).collect();
                    if live.is_empty() {
                        break;
                    }
                    let t = self.rng.choice(&live);
                    if self.moc.is_none() {
                        riders |= 1 << t;
                    }
                    let bonus = self.elation(i).max(self.elation(YG));
                    self.hit(
                        i,
                        t,
                        Hit {
                            elation: Some(bonus),
                            ..Hit::joy("rider", self.p(YG, 4, 0), 0., held)
                        },
                    );
                }
            }
        }
        if self.moc.is_none() {
            self.tally(targets, elation || tag == "elation", riders);
        }
        if self.is_nova() {
            self.cone_energy(i, None);
            self.nova_attack(i, tag, targets);
        }
        if self.wave() {
            if i == DAHLIA {
                self.dahlia_cone_attack(targets);
            }
            self.summer_attack(i, tag, targets);
        }
        if self.moc.is_some() {
            self.on_board(|t| {
                t.settle_kills();
                t.after_attack(i, targets, tag)
            });
            self.refresh_board();
        } else {
            self.settle_kills();
        }
    }
    pub(super) fn basic(&mut self, i: usize, arg: i32) {
        self.spend(i, 1, false);
        self.energy(i, 20., 0.);
        if let Some(t) = self.target(arg) {
            self.hit(i, t, Hit::new("basic", self.p(i, 1, 0), 10.));
            self.finish(i, &[t], "basic", false, false);
        }
    }
}
