//! Per-packet resolution. A single attack may include multiple packets, a
//! Benediction rider and a break. The kill ledger settles at attack end.
use super::*;
use services::{DELAYS, HOLIDAY, IMPRISON, SLOW, WEIGHTLESS};
use sha2::{Digest, Sha512};

#[derive(Clone, Copy, PartialEq)]
enum Source {
    Ordinary,
    Memosprite,
    WeltCrit,
    Benediction,
}

fn display_rng(seed: u64) -> PyRng {
    // The display-only stream follows Random(f"limbo-{seed}") in CPython.
    // Live combat never consumes this stream. Python feeds its MT initializer
    // little-endian 32-bit words of the big-endian string+SHA512 integer.
    let mut text = format!("limbo-{seed}").into_bytes();
    let digest = Sha512::digest(&text);
    text.extend_from_slice(&digest);
    text.reverse();
    text.resize(text.len().next_multiple_of(4), 0);
    let words: Vec<_> = text
        .chunks_exact(4)
        .map(|c| u32::from_le_bytes(c.try_into().unwrap()))
        .collect();
    PyRng::from_words(&words)
}

impl Battle<'_> {
    pub(super) fn draw(&mut self, name: &str, options: &[usize]) -> usize {
        let target = if options.len() == 1 {
            options[0]
        } else {
            self.rng.choice(options)
        };
        if self.record {
            self.log.draws.push(json!((name, target)));
        }
        target
    }
    pub(super) fn bounce(&mut self, name: &str, pool: &[usize]) -> usize {
        let living: Vec<_> = pool
            .iter()
            .copied()
            .filter(|&i| !self.enemies[i].dead())
            .collect();
        self.draw(name, if living.is_empty() { pool } else { &living })
    }
    pub(super) fn debuff(&mut self, i: usize, key: usize) -> bool {
        let e = &mut self.enemies[i];
        let (name, chance, turns) = match key {
            SLOW => (
                "Edge of the Void",
                if self.config.e[W] >= 3 { 0.77 } else { 0.75 },
                2,
            ),
            IMPRISON => ("Synthetic Black Hole", 1. - e.data.confine_res, 1),
            HOLIDAY => ("Thermae vulnerability", 1., 2),
            WEIGHTLESS => ("Weightless", f64::INFINITY, 2),
            _ => unreachable!(),
        };
        let odds = chance * (1. + self.config.units[W].ehr) * (1. - e.data.effect_res);
        let success = !e.dead() && (odds >= 1. || self.rng.random() < odds);
        if success {
            e.debuffs[key] = e.debuffs[key].max(turns);
        }
        if self.record && chance.is_finite() {
            self.log.draws.push(json!((name, i, success)));
        }
        success
    }
    pub(super) fn atk(&self, a: usize) -> f64 {
        let unit = self.config.units[a];
        let flat = if self.ting.bene == Some(a) && self.ting.bene_turns > 0 {
            self.ting.flat
        } else {
            0.
        };
        let pct = match a {
            H => 0.12,
            W => 0.2,
            _ => 0.,
        } + self.stage.ally_atk_ratio(self, a);
        unit.atk + unit.base_atk * pct + flat
    }
    pub(super) fn hit(&mut self, a: usize, i: usize, coef: f64, tag: &str, tough: f64) {
        self.packet(a, i, coef, tag, tough, Source::Ordinary);
    }
    pub(super) fn sprite_hit(&mut self, i: usize, coef: f64, tag: &str, tough: f64) {
        self.packet(R, i, coef, tag, tough, Source::Memosprite);
    }
    pub(super) fn welt_packet(&mut self, i: usize, coef: f64, tag: &str, tough: f64, boost: bool) {
        self.packet(
            W,
            i,
            coef,
            tag,
            tough,
            if boost {
                Source::WeltCrit
            } else {
                Source::Ordinary
            },
        );
    }
    fn packet(&mut self, a: usize, i: usize, coef: f64, tag: &str, tough: f64, source: Source) {
        let limbo = self.enemies[i].dead();
        if limbo && !(a == H && matches!(tag, "skill" | "ult")) {
            return;
        }
        if !limbo {
            self.stage.before_hit(self, i, a, tag);
        }
        let u = self.config.units[a];
        let elem = if source == Source::Benediction {
            Lightning
        } else {
            u.element
        };
        let rank = self.config.e;
        let s = self.config.s;
        let e = &self.enemies[i];
        let weightless = e.debuffs[WEIGHTLESS] > 0;
        let mut dmg = if self.nova.semaphore == 0 {
            0.
        } else if rank[H] >= 5 {
            0.22
        } else {
            0.2
        };
        let mut cd = 0.;
        let mut pen = 0.;
        if self.nova.co_drive {
            let amount = if rank[H] >= 5 { 0.22 } else { 0.2 };
            if a == H {
                cd += if rank[H] >= 5 { 0.88 } else { 0.8 };
                pen += amount + if rank[H] >= 4 { 0.1 } else { 0. };
            } else if rank[H] >= 4 {
                pen += amount;
            }
        }
        let decimation = self.nova.protocol == Protocol::Decimation;
        let protocol = self.config.nova_protocol();
        if self.nova.protocol == Protocol::Verdict && a == H {
            dmg += if tag == "ult" {
                2. * protocol
            } else {
                protocol
            };
        } else if decimation {
            cd += if tag == "skill" {
                2. * protocol
            } else {
                protocol
            };
        }
        if a == H && rank[H] >= 6 && tag == "skill" {
            dmg += 0.75;
        }
        dmg += f64::from(self.welt.retribution[a]) * 0.1;
        if weightless && rank[W] >= 4 {
            pen += 0.3;
        }
        let slot = if source == Source::Memosprite { MEM } else { a };
        let boosted = self.mem.support[slot] > 0
            || (rank[R] >= 1 && a == R && (self.mem.support[MEM] > 0 || self.mem.support[R] > 0));
        let base_true = if rank[R] >= 5 { 0.3 } else { 0.28 };
        let extra_true = if boosted {
            base_true + (((u.cap - 100.) / 10.).floor() * 0.02).min(0.2)
        } else {
            0.
        };
        if self.mem.present {
            let panel_cd =
                if decimation { protocol } else { 0. } + f64::from(self.ting.sacerdos[R]) * 0.18;
            let (factor, flat) = if rank[R] >= 3 {
                (0.132, 0.264)
            } else {
                (0.12, 0.24)
            };
            cd += factor * (self.config.units[R].cd + panel_cd) + flat;
        }
        let mut bene = if self.ting.ult[a] == 0 {
            0.
        } else if rank[T] >= 3 {
            0.56
        } else {
            0.5
        };
        if a == T && tag == "basic" {
            bene += 0.4;
        }
        dmg += bene;
        let mut bonus =
            [0.08, 0.10, 0.12, 0.14, 0.16][s[R] - 1] + if self.mem.deliverer { 0.15 } else { 0. };
        if a == R && self.mem.joint && tag == "basic" {
            bonus += [0.6, 0.7, 0.8, 0.9, 1.][s[R] - 1];
        }
        if a == H {
            cd += 0.32;
            bonus += [0.002, 0.0025, 0.003, 0.0035, 0.004][s[H] - 1] * u.cap.min(160.);
            if matches!(tag, "skill" | "ult") {
                bonus += f64::from(self.nova.sees) * 0.18;
            }
        }
        cd += f64::from(self.ting.sacerdos[a]) * 0.18;
        dmg += bonus;
        if tag == "basic" {
            dmg += self.stage.basic_bonus();
        }
        dmg += self.stage.ally_dmg_bonus(self, a);
        let defense = e.data.defense * if weightless { 1. - 0.4 } else { 1. };
        let vuln = e.vulnerability
            + if e.debuffs[HOLIDAY] > 0 {
                self.config.thermae()
            } else {
                0.
            };
        let res = e.data.res[elem as usize] - pen;
        let mitigation = 1000. / (1000. + defense) * (1. - res) * (1. + vuln) * e.damage_scale;

        // Weightless grants a stack on the first target of an attack. That
        // stack applies immediately even to the first packet.
        if weightless && tag != "additional" && !self.welt.attacked[a].contains(&i) {
            if self.welt.attacked[a].is_empty() {
                if self.welt.retribution[a] < 10 {
                    self.welt.retribution[a] += 1;
                    dmg += 0.1;
                }
                self.welt.life[a] = 2 + u8::from(self.ting.current == Some(a));
            }
            self.welt.attacked[a].push(i);
            let enemy = &mut self.enemies[i];
            if enemy.debuffs[DELAYS] < 8 {
                enemy.debuffs[DELAYS] += 1;
                enemy.gauge += 400.;
            }
        }
        let mut crit_buff = if boosted && rank[R] >= 1 { 0.1 } else { 0. };
        if source == Source::WeltCrit {
            cd += 0.6;
            crit_buff += 0.3;
        }
        let chance = u.cr + crit_buff;
        let crit = self.stage.can_crit(self, i, a)
            && ((a == R && rank[R] >= 6 && tag == "ult") || chance >= 1. || {
                if limbo {
                    self.display
                        .get_or_insert_with(|| Box::new(display_rng(self.seed)))
                        .random()
                        < chance
                } else {
                    self.rng.random() < chance
                }
            });
        let original = if a == H && rank[H] >= 2 && matches!(tag, "skill" | "ult") {
            1.3
        } else {
            1.
        };
        let raw = (self.atk(a) * coef) * original * (1. + u.dmg + dmg);
        let mut normal = raw * if crit { 1. + (u.cd + cd) } else { 1. } * mitigation;
        normal *= self.enemies[i].stance_factor();
        // Mem's UltraBuff reads Result_FinalDamageBase after a hit. A
        // SingleBlock that absorbs it does not emit a positive amount.
        let true_dmg = if self.stage.permits_hit_copy(self, i) {
            normal * extra_true
        } else {
            0.
        };
        self.subtract(i, normal + true_dmg, a as i32);
        let e = &mut self.enemies[i];
        if self.record {
            self.log
                .packets
                .push(json!((a, i, tag, crit, normal, e.toughness)));
            if true_dmg != 0. {
                self.log
                    .packets
                    .push(json!((a, i, "true", false, true_dmg, e.toughness)));
            }
        }
        let can_finish = i == 0 && e.phase < e.data.phases && self.config.limbo_stance;
        if tough > 0.
            && (!e.dead() || can_finish)
            && !e.locked
            && !e.broken()
            && (e.data.weak.contains(&elem) || (a == H && self.nova.co_drive))
        {
            e.toughness -= tough;
            if e.broken() {
                self.break_enemy(i, a, elem, mitigation);
            }
        }
        if !limbo {
            self.stage.after_hit(self, i, a, tag, normal);
        }
    }
    fn break_enemy(&mut self, i: usize, a: usize, elem: Element, mitigation: f64) {
        let be = self.config.units[a].be + self.stage.break_effect_bonus(self, a);
        let e = &mut self.enemies[i];
        e.gauge += 2500.;
        e.toughness = 0.;
        let strength = 3767.5535 * (1. + be) * mitigation;
        let scale = match elem {
            Fire => 2.,
            Imaginary => 0.5,
            _ => 1.,
        };
        let damage = strength * scale * (0.5 + e.data.toughness / 40.);
        self.subtract(i, damage, a as i32);
        if elem == Fire {
            self.enemies[i].burned = strength;
            self.enemies[i].burn_left = 2;
        }
        if self.record {
            self.log
                .packets
                .push(json!((a, i, "break", false, damage, 0.)));
        }
        self.stage.on_break(self, i, a, elem);
    }
    pub(super) fn finish(&mut self, a: usize, targets: &[usize], tag: &str) {
        // Attack callers provide unique targets, in first-hit order.
        if self.nova.protocol == Protocol::Decimation && !self.nova.auto_dec {
            self.nova.dec = (self.nova.dec + targets.len() as i32).min(9);
            self.trigger_nova();
        }
        self.welt.attacked[a].clear();
        if let Some(beneficiary) = self.ting.bene {
            if beneficiary == a {
                let live: Vec<_> = targets
                    .iter()
                    .copied()
                    .filter(|&i| !self.enemies[i].dead())
                    .collect();
                if !live.is_empty() {
                    let t = if live.len() == 1 {
                        live[0]
                    } else {
                        self.draw("Benediction", &live)
                    };
                    let e = self.config.e[T];
                    let coef = if e >= 5 { 0.44 } else { 0.4 } + if e >= 4 { 0.2 } else { 0. };
                    self.packet(a, t, coef, "additional", 0., Source::Benediction);
                }
            }
            if a == T && tag == "basic" && !targets.is_empty() {
                let coef = if self.config.e[T] >= 5 { 0.66 } else { 0.6 };
                self.packet(
                    beneficiary,
                    targets[0],
                    coef,
                    "additional",
                    0.,
                    Source::Benediction,
                );
            }
        }
        if a == W {
            for &i in targets {
                self.debuff(i, HOLIDAY);
            }
        }
        self.settle_kills();
        self.stage.after_attack(self, a, targets, tag);
    }
}
