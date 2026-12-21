//! Tribbie. Pursued and E1 true damage are hit packets, not attacks.
//! The conversion snapshots packet totals after the preceding slot listeners.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Tribbie {
    numinosity: u8,
    zone: u8,
    stacks: u8,
    stack_time: u8,
    used: u8,
    // Character and summon attacks have independent E1 totals, even
    // when a self-Bondmate rider belongs to the same party slot.
    damage: [f64; 8],
    pursued: f64,
    converting: bool,
}
impl Tribbie {
    fn converted_hp(s: &State, i: usize, reading: u8) -> f64 {
        let mut total = 0.;
        for j in SLOTS {
            if s.hp[j] <= 0. {
                continue;
            }
            let m = s.mods(Query {
                actor: j,
                target: None,
                tag: "pre_conversion",
                reading,
            });
            total += s.u(j).hp + s.stage_hp_bonus() + s.u(j).base_hp * m.hp + m.flat_hp;
        }
        s.u(i).trace(102, 0) * total
    }
    fn zone_hits(s: &mut State, i: usize, target: usize, mut count: usize, total: f64) {
        let mut rate = s.p(i, 3, 2);
        if s.eid(i) >= 2 {
            rate *= s.u(i).rank(2, 0);
            count += s.u(i).rank(2, 1) as usize;
        }
        let k = Self::get_mut(s, i);
        k.converting = true;
        k.pursued = 0.;
        for _ in 0..count {
            s.hit(
                i,
                target,
                Hit {
                    hp: true,
                    ..Hit::new("additional", rate, 0.)
                },
            );
        }
        if s.eid(i) >= 1 {
            let amount = s.u(i).rank(1, 0) * (total + Self::get(s, i).pursued);
            if amount > 0. {
                s.hit(
                    i,
                    target,
                    Hit {
                        true_damage: Some(amount),
                        elementless: true,
                        ..Hit::new("true", 0., 0.)
                    },
                );
            }
        }
        let k = Self::get_mut(s, i);
        k.converting = false;
        k.pursued = 0.;
    }
    fn attack(s: &mut State, i: usize, actor: usize, targets: &[usize], is_summon: bool) {
        let total =
            std::mem::take(&mut Self::get_mut(s, i).damage[actor + 4 * usize::from(is_summon)]);
        // Summons keep their own stable IDs even after earlier waves of
        // adds die. Five targets can be alive with an index greater than 7.
        let mut seen = Vec::with_capacity(targets.len());
        let mut candidates = [0; 5];
        let mut n = 0;
        let mut highest = 0.;
        for &t in targets {
            if seen.contains(&t) {
                continue;
            }
            seen.push(t);
            let hp = s.enemy_hp(t);
            if !s.alive(t) || hp <= 0. {
                continue;
            }
            if hp > highest {
                highest = hp;
                n = 0;
            }
            if hp == highest {
                candidates[n] = t;
                n += 1;
            }
        }
        let count = seen.len();
        if count == 0 {
            return;
        }
        if actor != i {
            s.energy(i, count as f64 * s.u(i).trace(103, 1), 0.);
        }
        if n == 0 || Self::get(s, i).zone == 0 {
            return;
        }
        let t = if n > 1 {
            s.rng.choice(&candidates[..n])
        } else {
            candidates[0]
        };
        Self::zone_hits(s, i, t, count, total);
    }
}

impl Kit for Tribbie {
    fn entry(s: &mut State, i: usize) {
        if s.cfg.tech[i] {
            Self::get_mut(s, i).numinosity = s.p(i, 7, 0) as u8;
        }
        s.energy(i, s.u(i).trace(103, 0), 0.);
        if s.cfg.tech[i] {
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            out.push(Act::new("skill", i, -1));
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "skill" {
            s.spend(i, -1, false);
            Self::get_mut(s, i).numinosity = s.p(i, 2, 1) as u8;
            s.energy(i, 30., 0.);
            return;
        }
        let targets = s.blast(a.2);
        s.basic_resources(i, 20., 1);
        for (n, &t) in targets.iter().enumerate() {
            let coef = s.p(i, 1, usize::from(n != 0));
            s.hit(
                i,
                t,
                Hit {
                    hp: true,
                    ..Hit::new("basic", coef, if n == 0 { 10. } else { 5. })
                },
            );
        }
        s.finish(i, &targets, "basic", false);
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        Self::get_mut(s, i).used = 0;
        Self::get_mut(s, i).zone = s.p(i, 3, 3) as u8;
        s.refresh();
        s.aoe(
            i,
            Hit {
                hp: true,
                ..Hit::new("ult", s.p(i, 3, 0), 20.)
            },
        );
        if s.eid(i) >= 6 {
            s.q.request(Act::new("busy", i, i as i32));
        }
    }
    fn resolve(s: &mut State, i: usize, key: &str, _arg: i32) {
        debug_assert_eq!(key, "busy");
        if s.cleared || s.hp[i] <= 0. || s.live().is_empty() {
            return;
        }
        s.aoe(
            i,
            Hit {
                hp: true,
                ..Hit::new("fua", s.p(i, 4, 0), 5.)
            },
        );
        s.energy(i, 5., 0.);
        let cap = s.u(i).trace(101, 1) as u8;
        let ttl = s.u(i).trace(101, 2) as u8;
        let k = Self::get_mut(s, i);
        k.stacks = cap.min(k.stacks + 1);
        k.stack_time = ttl;
        s.actor_event(i, "Busy as Tribbie", -1, false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        if k.numinosity > 0 {
            m.pen += s.p(i, 2, 0);
            if s.eid(i) >= 4 {
                m.ignore += s.u(i).rank(4, 0);
            }
        }
        if k.zone > 0 {
            m.vuln += s.p(i, 3, 1);
            if i == q.actor && q.tag == "panel" {
                m.flat_hp += Self::converted_hp(s, i, q.reading);
            }
        }
        if i == q.actor {
            let mut dmg = k.stacks as f64 * s.u(i).trace(101, 0);
            if q.tag == "fua" && s.eid(i) >= 6 {
                dmg += s.u(i).rank(6, 0);
            }
            m.dmg += dmg;
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Hit {
                actor,
                tag,
                damage,
                is_summon,
                ..
            } if Self::get(s, i).zone > 0 && s.eid(i) >= 1 => {
                let k = Self::get_mut(s, i);
                if k.converting {
                    if *actor == i && *tag == "additional" {
                        k.pursued += *damage;
                    }
                } else if *tag != "true" {
                    k.damage[*actor + 4 * usize::from(*is_summon)] += *damage;
                }
            }
            Event::Attack {
                actor,
                targets,
                is_summon,
                ..
            } if !Self::get(s, i).converting => {
                Self::attack(s, i, *actor, targets, *is_summon);
            }
            Event::AfterAction(a) => {
                let j = a.slot();
                let k = Self::get_mut(s, i);
                k.damage = [0.; 8];
                if a.0 == "ult" && j != i && k.used & (1 << j) == 0 {
                    k.used |= 1 << j;
                    s.q.request(Act::new("busy", i, j as i32));
                }
            }
            Event::TurnStart {
                actor,
                extra: false,
            } if *actor == i => {
                let k = Self::get_mut(s, i);
                k.numinosity = k.numinosity.saturating_sub(1);
                k.zone = k.zone.saturating_sub(1);
                k.damage = [0.; 8];
            }
            Event::TurnEnd {
                actor,
                extra: false,
            } if *actor == i => {
                let k = Self::get_mut(s, i);
                k.stack_time = k.stack_time.saturating_sub(1);
                if k.stack_time == 0 {
                    k.stacks = 0;
                }
            }
            Event::Phase
            | Event::BeforeAction(_)
            | Event::EnemyTurn { .. }
            | Event::SummonTurn(_) => Self::get_mut(s, i).damage = [0.; 8],
            _ => {}
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"numinosity":k.numinosity,"zone":k.zone,"stacks":k.stacks,"stack_time":k.stack_time,
            "used":k.used,"damage":&k.damage[..4]})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.zone as f64 * 0.6 + k.numinosity as f64 * 0.12
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.used | (k.zone << 4)
    }
}
