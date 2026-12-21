//! Military Merit is bound to one ally. At Peerage, Coup de Main
//! resolves a duplicate attacking Skill before the ordinary Skill's cost.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Cerydra {
    merit: Option<usize>,
    charge: u8,
    used: bool,
    procs: u8,
    copying: bool,
    source_atk: f64,
    vici: [u8; 4],
}
impl Cerydra {
    fn peerage(s: &State, i: usize) -> bool {
        let k = Self::get(s, i);
        k.merit.is_some() && k.charge >= s.p(i, 2, 3) as u8
    }
    fn mark(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        if k.merit != Some(j) {
            k.charge = 0;
            k.merit = Some(j);
        }
    }
    fn charge(s: &mut State, i: usize, n: f64) {
        let cap = s.p(i, 2, 2) as u8;
        let k = Self::get_mut(s, i);
        if k.copying || k.merit.is_none() {
            return;
        }
        k.charge = (k.charge + n as u8).min(cap);
        // This encounter has no cleanseable ally statuses.
    }
    fn panel(s: &State, i: usize) -> f64 {
        s.u(i).atk + s.stage_atk_bonus() + if i == 0 { s.cfg.lushaka } else { 0. }
    }
    fn refresh(s: &mut State, i: usize) {
        let m = s.mods(Query::panel(i));
        let mut value = Self::panel(s, i) + s.u(i).base_atk * m.atk + m.flat_atk;
        let k = Self::get(s, i);
        if k.merit == Some(i) {
            value -= s.p(i, 4, 1) * k.source_atk;
        }
        Self::get_mut(s, i).source_atk = value;
    }
    fn skill(s: &mut State, i: usize, j: usize, opening: bool) {
        if !opening {
            s.spend(i, -1, false);
        }
        Self::mark(s, i, j);
        for x in [i, j] {
            Self::get_mut(s, i).vici[x] = s.duration(i, x, s.u(i).trace(103, 2));
        }
        if s.eid(i) >= 1 {
            s.energy(j, 0., s.u(i).rank(1, 2));
        }
        s.energy(i, 30., 0.);
        Self::charge(s, i, s.p(i, 2, 1));
    }
    fn repeat(s: &mut State, i: usize, a: Act) {
        let j = a.slot();
        Self::get_mut(s, i).copying = true;
        s.energy(i, s.u(i).trace(103, 0), 0.);
        // Suppress Energy, SP and continuation. Other hooks (hit, attack,
        // kill, etc.) still see the duplicate. This does not start a turn.
        s.repeating = true;
        let previous = std::mem::replace(&mut s.acting, j);
        s.role(j).act(s, j, a);
        s.acting = previous;
        s.repeating = false;
        s.actor_event(j, "Coup de Main", a.2, false);
    }
}
impl Kit for Cerydra {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).source_atk = Self::panel(s, i);
        Self::get_mut(s, i).procs = s.p(i, 4, 3) as u8;
    }
    fn entry(s: &mut State, i: usize) {
        Self::refresh(s, i);
        if s.cfg.tech[i] {
            Self::skill(s, i, s.cfg.starter, true);
            s.actor_event(i, "Technique", s.cfg.starter as i32, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            s.ally_skill(i, out);
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "skill" {
            Self::skill(s, i, a.2 as usize, false);
        } else {
            s.basic(i, a.2, &[1.], false, 20.);
        }
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        Self::get_mut(s, i).procs = s.p(i, 4, 3) as u8;
        if !Self::get(s, i).merit.is_some_and(|j| s.hp[j] > 0.) {
            if let Some(j) = (0..4).find(|&j| s.hp[j] > 0.) {
                Self::mark(s, i, j);
            }
        }
        Self::charge(s, i, s.p(i, 3, 1));
        let coef = s.p(i, 3, 0) + if s.eid(i) >= 4 { s.u(i).rank(4, 0) } else { 0. };
        s.aoe(i, Hit::new("ult", coef, 20.));
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let j = q.actor;
        let k = Self::get(s, i);
        let u = s.u(i);
        if j == i {
            m.crit += u.trace(102, 0);
            m.cd += u.stairs(101, k.source_atk);
            if k.merit.is_some_and(|x| x != j) {
                if u.eid >= 2 {
                    m.dmg += u.rank(2, 1);
                }
                if u.eid >= 6 {
                    m.pen += u.rank(6, 0);
                }
            }
        }
        if k.vici[j] > 0 {
            m.flat_spd += u.trace(103, 1);
        }
        if k.merit == Some(j) {
            m.flat_atk += k.source_atk * s.p(i, 4, 1);
            if Self::peerage(s, i) {
                m.pen += s.p(i, 2, 4);
                if q.tag == "skill" {
                    m.cd += s.p(i, 2, 0);
                    if u.eid >= 1 {
                        m.ignore += u.rank(1, 1);
                    }
                }
            }
            if u.eid >= 1 {
                m.ignore += u.rank(1, 0);
            }
            if u.eid >= 2 {
                m.dmg += u.rank(2, 0);
            }
            if u.eid >= 6 {
                m.pen += u.rank(6, 0);
            }
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        if matches!(
            event,
            Event::BeforeAction(_) | Event::AfterAction(_) | Event::TurnStart { .. } | Event::Phase
        ) {
            Self::refresh(s, i);
        }
        let Some(j) = Self::get(s, i).merit else {
            return;
        };
        match event {
            Event::BeforeAction(a) if a.slot() == j => {
                let k = Self::get(s, i);
                if a.0 == "ult" && !k.used && k.charge < s.p(i, 2, 2) as u8 {
                    Self::get_mut(s, i).used = true;
                    Self::charge(s, i, s.u(i).trace(102, 1));
                } else if matches!(
                    a.0,
                    "basic" | "basic1" | "basic2" | "basic3" | "eba" | "skill"
                ) {
                    let attack = a.2 <= -10 || (a.2 == -1 && s.u(j).autocast_attack);
                    s.energy(i, s.u(i).trace(103, 0), 0.);
                    if a.0 == "skill"
                        && Self::peerage(s, i)
                        && attack
                        && !s.repeating
                        && !Self::get(s, i).copying
                    {
                        Self::repeat(s, i, *a);
                    } else {
                        Self::charge(s, i, s.p(i, 4, 0));
                    }
                }
            }
            Event::AfterAction(a) if a.slot() == j && a.0 == "skill" && Self::get(s, i).copying => {
                let cost = s.p(i, 2, 3) as u8;
                let k = Self::get_mut(s, i);
                k.copying = false;
                k.charge -= cost;
            }
            Event::Attack {
                actor,
                targets,
                is_summon: false,
                ..
            } if *actor == j && Self::get(s, i).procs > 0 => {
                let live = targets
                    .iter()
                    .copied()
                    .filter(|&t| s.alive(t))
                    .collect::<Vec<_>>();
                if !live.is_empty() {
                    Self::get_mut(s, i).procs -= 1;
                    let target = s.rng.choice(&live);
                    let coef = s.p(i, 4, 2) + if s.eid(i) >= 6 { s.u(i).rank(6, 1) } else { 0. };
                    s.hit(i, target, Hit::new("additional", coef, 0.));
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.vici[j] = k.vici[j].saturating_sub(1);
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"merit":k.merit,"charge":k.charge,"used":k.used,"procs":k.procs,
              "copying":k.copying,"source_atk":k.source_atk,"vici":k.vici})
    }
    fn score(s: &State, i: usize) -> f64 {
        f64::from(Self::get(s, i).charge) * 0.12
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        (k.merit.unwrap_or(4) as u8) << 4 | k.charge
    }
}
