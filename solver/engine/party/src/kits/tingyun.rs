//! Tingyun. Benediction is a snapshot, the Ultimate has a separate
//! recipient clock, and both Lightning riders credit the beneficiary.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Tingyun {
    bene: Option<usize>,
    turns: u8,
    haste: u8,
    atk: f64,
    ult: [u8; 4],
    e1: [u8; 4],
    e2: [bool; 4],
}
impl Kit for Tingyun {
    fn entry(s: &mut State, i: usize) {
        if s.cfg.tech[i] {
            for _ in 0..2 {
                s.energy(i, s.p(i, 7, 0), 0.);
            }
            s.actor_event(i, "Technique ×2", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            s.ally_skill(i, out);
        }
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        SLOTS.filter(|&i| s.hp[i] > 0.).map(|i| i as i32).collect()
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[0.3, 0.7], false, 20.);
            return;
        }
        let j = a.2 as usize;
        s.spend(i, -1, false);
        s.energy(i, 30., 0.);
        Self::get_mut(s, i).haste = s.duration(i, i, 1.);
        let m = s.mods(Query::panel(i));
        let atk = s.u(i).atk
            + s.stage_atk_bonus()
            + if i == 0 { s.cfg.lushaka } else { 0. }
            + s.u(i).base_atk * m.atk
            + m.flat_atk;
        let bonus = (s.u(j).base_atk * s.p(i, 2, 1)).min(atk * s.p(i, 2, 3));
        let turns = s.duration(i, j, s.p(i, 2, 2));
        let k = Self::get_mut(s, i);
        k.bene = Some(j);
        k.atk = bonus;
        k.turns = turns;
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        let j = arg as usize;
        Self::get_mut(s, i).ult[j] = s.p(i, 3, 1) as u8;
        s.energy(
            j,
            0.,
            s.p(i, 3, 0) + if s.eid(i) >= 6 { s.u(i).rank(6, 0) } else { 0. },
        );
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        let j = q.actor;
        if k.bene == Some(j) && k.turns > 0 {
            m.flat_atk += k.atk;
        }
        let mut dmg = if k.ult[j] > 0 { s.p(i, 3, 2) } else { 0. };
        let mut spd = if j == i && k.haste > 0 {
            s.u(i).trace(101, 0)
        } else {
            0.
        };
        if i == j && q.tag == "basic" {
            dmg += s.u(i).trace(102, 0);
        }
        if k.e1[j] > 0 {
            spd += s.u(i).rank(1, 0);
        }
        m.dmg += dmg;
        m.spd += spd;
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        if let Event::TurnStart {
            actor,
            extra: false,
        } = event
        {
            Self::get_mut(s, i).e2[*actor] = false;
            if *actor == i {
                s.energy(i, s.u(i).trace(103, 0), 0.);
            }
            return;
        }
        let Some(j) = Self::get(s, i).bene else {
            return;
        };
        match event {
            Event::Kill { actor, .. } if *actor == j && s.eid(i) >= 2 && !Self::get(s, i).e2[j] => {
                Self::get_mut(s, i).e2[j] = true;
                s.energy(j, s.u(i).rank(2, 0), 0.);
            }
            Event::AfterAction(a) if a.slot() == j && a.0 == "ult" && s.eid(i) >= 1 => {
                Self::get_mut(s, i).e1[j] = s.duration(i, j, 1.);
            }
            Event::Attack {
                actor,
                targets,
                tag,
                ..
            } if !targets.is_empty() => {
                if *actor == j {
                    let eligible: Vec<_> =
                        targets.iter().copied().filter(|&t| s.alive(t)).collect();
                    if !eligible.is_empty() {
                        let t = if eligible.len() == 1 {
                            eligible[0]
                        } else {
                            s.rng.choice(&eligible)
                        };
                        let coef =
                            s.p(i, 2, 0) + if s.eid(i) >= 4 { s.u(i).rank(4, 0) } else { 0. };
                        s.hit(
                            j,
                            t,
                            Hit {
                                elem: Some(Elem::Lightning),
                                ..Hit::new("additional", coef, 0.)
                            },
                        );
                    }
                }
                if *actor == i && *tag == "basic" {
                    s.hit(
                        j,
                        targets[0],
                        Hit {
                            elem: Some(Elem::Lightning),
                            ..Hit::new("additional", s.p(i, 4, 0), 0.)
                        },
                    );
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.ult[j] = k.ult[j].saturating_sub(1);
        k.e1[j] = k.e1[j].saturating_sub(1);
        if i == j {
            k.haste = k.haste.saturating_sub(1);
        }
        if k.bene == Some(j) {
            k.turns = k.turns.saturating_sub(1);
            if k.turns == 0 {
                k.bene = None;
                k.atk = 0.;
            }
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"bene":k.bene,"turns":k.turns,"haste":k.haste,"atk":k.atk,"ult":k.ult,"e1":k.e1,"e2":k.e2})
    }
    fn score(s: &State, i: usize) -> f64 {
        Self::get(s, i).turns as f64 * 0.08
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.bene.unwrap_or(4) as u8 | (k.haste << 3)
    }
}
