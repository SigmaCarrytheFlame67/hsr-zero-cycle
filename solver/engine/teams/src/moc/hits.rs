//! Convert the parties' existing packets to MoC damage and Toughness.
//! The stage resolves barriers, on-hit reactions and elemental Breaks.
use super::*;

impl Elem {
    pub(crate) fn element(self) -> Element {
        match self {
            Elem::Fire => Element::Fire,
            Elem::Physical => Element::Physical,
            Elem::Quantum => Element::Quantum,
            Elem::Imaginary => Element::Imaginary,
            Elem::Ice => Element::Ice,
            Elem::Lightning => Element::Lightning,
            Elem::Wind => Element::Wind,
        }
    }
}

pub(crate) struct Target {
    pub res: f64,
    pub scale: f64,
    pub vuln: f64,
    pub elation_vuln: f64,
    pub stance: f64,
    pub defense: f64,
    pub can_crit: bool,
    pub basic_bonus: f64,
    pub broken: bool,
    pub locked: bool,
    pub weak: bool,
}
impl State {
    pub(crate) fn woe_debuff(&mut self, turns: u8) {
        if let Some(m) = &mut self.moc {
            for d in &mut m.foes {
                d.woe = turns;
            }
        }
    }
    pub(crate) fn mushy_debuff(&mut self, caster: usize, turns: u8) {
        if let Some(m) = &mut self.moc {
            for d in &mut m.foes {
                d.mushy[caster] = turns;
            }
        }
    }
    pub(crate) fn ink_debuff(&mut self, turns: u8) {
        for t in self.live() {
            if let Some(m) = &mut self.moc {
                m.foes[t].ink = turns;
            } else {
                self.gear.ink[t] = turns;
            }
        }
    }
    pub(crate) fn moc_tag(&self, h: &Hit) -> &'static str {
        if h.flat_true.is_some() {
            "true"
        } else if h.joy && self.moc.as_ref().is_some_and(|m| m.instant) {
            "aha"
        } else if h.joy {
            "elation"
        } else {
            h.tag
        }
    }
    pub(crate) fn moc_target(&mut self, t: usize, actor: usize, elem: Elem, tag: &str) -> Target {
        self.on_board(|turn| turn.before_hit(t, actor, tag));
        let m = self.moc.as_ref().unwrap();
        let b = m.board.as_deref().unwrap();
        let e = &b.enemies()[t];
        let d = &m.foes[t];
        let mut vuln = e.vulnerability;
        if d.woe > 0 {
            vuln += 0.16;
        }
        if self.sw() && self.eid(SW) >= 1 && self.arcade.god {
            vuln += self.u(SW).rank(1, 1);
        }
        if d.ink > 0 {
            vuln += self.u(PE).cone[3];
        }
        let elation_vuln = SLOTS
            .filter(|&i| d.mushy[i] > 0)
            .map(|i| self.u(i).cone[1])
            .sum();
        let mut res = e.data.res[elem.element() as usize];
        let implant = self.sw() && self.eid(SW) >= 6;
        if implant {
            res = if res == 0. {
                -self.u(SW).rank(6, 0)
            } else {
                0.
            };
        }
        Target {
            res,
            scale: e.damage_scale,
            vuln,
            elation_vuln,
            stance: e.stance_factor(),
            defense: e.data.defense,
            can_crit: b.can_crit(t, actor),
            basic_bonus: if matches!(tag, "basic" | "eba" | "farm") {
                b.basic_bonus()
            } else {
                0.
            },
            weak: implant || e.data.weak.contains(&elem.element()),
            broken: e.broken(),
            locked: e.locked,
        }
    }
    pub(crate) fn record_debt(&mut self, t: usize, loss: f64, max: f64) {
        if self.wave() && loss > 0. && max > 0. {
            let extra = self.p(AHA, 31, 0) * loss / max;
            let d = &mut self.moc.as_mut().unwrap().foes[t];
            d.debt = (d.debt + extra).min(1.);
        }
    }
    /// Returns the amount credited to damage-recording skills. SingleBlock
    /// absorbs the initiating hit. True damage never recursively feeds a copy.
    pub(crate) fn moc_packet(&mut self, packet: HitPacket<'_>, crit: bool) -> f64 {
        let t = packet.target;
        let result = self.on_board(|turn| turn.hit(packet));
        let total = packet.damage + result.break_damage;
        let credited = if result.barrier_loss > 0. || packet.tag == "true" {
            0.
        } else {
            total
        };
        let b = self.board().unwrap();
        let max = b.enemies()[t].data.hp;
        if result.killed && !(t == 0 && b.phase() < b.enemies()[0].data.phases) {
            self.converging = true;
        }
        if result.barrier_loss == 0. {
            self.record_debt(t, result.hp_loss, max);
        }
        if self.events.is_some() {
            let m = self.moc.as_mut().unwrap();
            self.damage += if result.barrier_loss > 0. {
                result.barrier_loss
            } else {
                total
            };
            m.absorbed += result.barrier_loss;
            if self.cfg.trace {
                let e = &m.board.as_ref().unwrap().enemies()[t];
                m.hits.push(json!({"target":t,"name":e.data.name,"actor":packet.actor,"kind":packet.tag,
                    "elation":packet.elation,"crit":crit,"damage":packet.damage,"loss":result.hp_loss,
                    "recorded":credited,"barrier_loss":result.barrier_loss,"broke":result.broke,
                    "break_damage":result.break_damage,"tough":e.toughness,"killed":result.killed}));
            }
        }
        if self.board().unwrap().enemies().len() != self.moc.as_ref().unwrap().foes.len() {
            self.refresh_board();
        }
        credited
    }
    pub(crate) fn moc_ally_damage(&mut self, i: usize, t: usize, damage: f64, tough: f64) {
        if !self.alive(t) {
            return;
        }
        if tough == 0. {
            self.on_board(|turn| turn.before_hit(t, i, "true"));
            self.moc_packet(
                HitPacket {
                    actor: i,
                    target: t,
                    element: self.u(i).elem.element(),
                    tag: "true",
                    elation: false,
                    damage,
                    toughness: 0.,
                    ignore_weakness: false,
                    break_effect: 0.,
                    break_mitigation: 1.,
                },
                false,
            );
            return;
        }
        // Fixed, untyped Toughness loss (The Dahlia) has no ordinary hit,
        // Break Efficiency or crit roll. It can trigger an elemental Break.
        let elem = self.u(i).elem;
        let stats = self.moc_target(t, i, elem, "fixed");
        let m = self.mods(i, Some(t), "break");
        let mitigation = 1000.
            / (1000. + stats.defense * (1. - self.summer.aha.aura - m.ignore).max(0.))
            * (1. - stats.res + m.pen)
            * (1. + stats.vuln + m.vuln)
            * stats.scale
            * (1. + m.final_mult);
        let credit = self.moc_packet(
            HitPacket {
                actor: i,
                target: t,
                element: elem.element(),
                tag: "fixed",
                elation: false,
                damage: 0.,
                toughness: tough,
                ignore_weakness: true,
                break_effect: self.u(i).be + m.be,
                break_mitigation: mitigation,
            },
            false,
        );
        if credit > 0. {
            self.summer_hit(credit);
        }
    }
    pub(crate) fn moc_instant_start(&mut self) {
        if let Some(m) = &mut self.moc {
            m.instant = true;
            self.on_board(|turn| turn.on_aha());
            self.refresh_board();
        }
    }
    pub(crate) fn moc_instant_end(&mut self) {
        if let Some(m) = &mut self.moc {
            m.instant = false;
            self.on_board(|turn| {
                turn.settle_kills();
                turn.after_aha()
            });
            self.refresh_board();
        }
    }
    pub(crate) fn neutral_instant(&mut self) {
        self.aha_gauge = 10000.;
        let points = std::mem::take(&mut self.points);
        self.moc_instant_start();
        let p = points as f64;
        let mult = 1. + 5. * p / (p + 240.);
        for _ in 0..10 {
            let targets = self.live();
            if self.wiped || targets.is_empty() {
                break;
            }
            if self.rng.random() < 0.5 {
                let slot = self.rng.randbelow(4);
                // Allied bounces are 1 pre-DEF damage and two base Energy.
                self.track_target(slot);
                self.energy(slot, 2., 0.);
                let c = 200. + 10. * f64::from(self.board().unwrap().level());
                self.take_damage(slot, c / (c + self.live_def(slot).max(0.)));
            } else {
                let i = self.rng.choice(&targets);
                let b = self.board().unwrap();
                let e = &b.enemies()[i];
                let c = 200. + 10. * f64::from(b.level());
                let zone = if self.nova.zone > 0 {
                    self.p(TRI, 3, 1)
                } else {
                    0.
                };
                let damage = b.instant_base()
                    * 3.
                    * mult
                    * (1. - e.data.res[Element::Quantum as usize])
                    * e.stance_factor()
                    * c
                    / (c + e.data.defense)
                    * (1. + e.vulnerability + zone)
                    * e.damage_scale;
                let barrier = b.barrier();
                self.on_board(|t| t.neutral_aha_damage(i, damage));
                let absorbed = (barrier - self.board().unwrap().barrier()).max(0.);
                self.damage += if absorbed > 0. { absorbed } else { damage };
                let m = self.moc.as_mut().unwrap();
                m.absorbed += absorbed;
                if self.events.is_some() && self.cfg.trace {
                    m.hits.push(json!({"actor":-1,"target":i,"kind":"aha","damage":damage,"barrier_loss":absorbed}));
                }
            }
        }
        self.moc_instant_end();
        if self.events.is_some() {
            self.event("Aha", &format!("Neutral Instant ({points} PL)"), "", false);
        }
    }
}
