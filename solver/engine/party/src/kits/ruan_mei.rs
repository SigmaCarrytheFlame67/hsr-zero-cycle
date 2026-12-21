//! Overtone and the zone tick at Ruan Mei's own normal turn start.
//! Rebloom follows its marked enemy through Break, then extends recovery once.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct RuanMei {
    overtone: u8,
    zone: u8,
    candle: f64,
    chatoyant: u8,
    extended: u32,
}
impl RuanMei {
    fn refresh(s: &mut State, i: usize) {
        Self::get_mut(s, i).candle = s.u(i).stairs(103, s.current_be(i));
    }
    fn skill(s: &mut State, i: usize, entry: bool) {
        if !entry {
            s.spend(i, -1, false);
        }
        Self::get_mut(s, i).overtone = s.p(i, 2, 2) as u8;
        s.energy(i, 30., 0.);
        Self::refresh(s, i);
    }
    fn ice(s: &mut State, i: usize, t: usize, ratio: f64) {
        let flat =
            3767.5535 * (0.5 + s.enemy_max_toughness(t) / 40.) * (1. + s.current_be(i)) * ratio;
        s.hit(
            i,
            t,
            Hit {
                flat: Some(flat),
                ..Hit::new("break", 1., 0.)
            },
        );
    }
}
impl Kit for RuanMei {
    fn entry(s: &mut State, i: usize) {
        if s.cfg.tech[i] {
            Self::skill(s, i, true);
            s.actor_event(i, "Technique", -1, false);
        }
        Self::refresh(s, i);
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            out.push(Act::new("skill", i, -1));
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "skill" {
            Self::skill(s, i, false);
        } else {
            s.basic(i, a.2, &[1.], false, 20.);
        }
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        let n = s.p(i, 3, 1) + if s.eid(i) >= 6 { s.u(i).rank(6, 0) } else { 0. };
        Self::get_mut(s, i).zone = n as u8;
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        let mut be = s.u(i).trace(101, 0);
        if q.actor != i {
            m.spd += s.p(i, 4, 0);
        } else if k.chatoyant > 0 {
            be += s.u(i).rank(4, 0);
        }
        m.be += be;
        if k.overtone > 0 {
            m.dmg += s.p(i, 2, 0) + k.candle;
            m.wbe += s.p(i, 2, 1);
        }
        if k.zone > 0 {
            m.pen += s.p(i, 3, 0);
            if s.eid(i) >= 1 {
                m.ignore += s.u(i).rank(1, 0);
            }
        }
        if s.eid(i) >= 2
            && q.target
                .is_some_and(|t| s.enemy_max_toughness(t) > 0. && s.enemy_toughness(t) <= 0.)
        {
            m.atk += s.u(i).rank(2, 0);
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        if matches!(
            event,
            Event::TurnStart { .. } | Event::BeforeAction(_) | Event::Phase
        ) {
            Self::refresh(s, i);
        }
        match event {
            Event::TurnStart {
                actor,
                extra: false,
            } if *actor == i => {
                s.energy(i, s.u(i).trace(102, 0), 0.);
                let k = Self::get_mut(s, i);
                k.zone = k.zone.saturating_sub(1);
                k.overtone = k.overtone.saturating_sub(1);
            }
            Event::Phase => Self::get_mut(s, i).extended = 0,
            Event::Attack { targets, .. } if Self::get(s, i).zone > 0 => {
                for &t in *targets {
                    if Self::get(s, i).extended & (1 << t) == 0 && !s.has(t, Debuff::Rebloom) {
                        s.debuff(i, t, Debuff::Rebloom, u16::MAX, f64::INFINITY);
                    }
                }
            }
            Event::Break { target, .. } => {
                let t = *target;
                Self::get_mut(s, i).extended &= !(1 << t);
                if s.eid(i) >= 4 {
                    Self::get_mut(s, i).chatoyant = s.duration(i, i, s.u(i).rank(4, 1));
                    Self::refresh(s, i);
                }
                let ratio = s.p(i, 4, 1) + if s.eid(i) >= 6 { s.u(i).rank(6, 1) } else { 0. };
                Self::ice(s, i, t, ratio);
            }
            Event::BeforeRecovery { target, delay } => {
                let t = *target;
                Self::get_mut(s, i).extended &= !(1 << t);
                if s.has(t, Debuff::Rebloom) {
                    Self::get_mut(s, i).extended |= 1 << t;
                    s.debuffs[t][Debuff::Rebloom as usize] = 0;
                    **delay += s.p(i, 3, 2) * s.current_be(i) + s.p(i, 3, 3);
                    Self::ice(s, i, t, s.p(i, 3, 4));
                    s.actor_event(i, "Thanatoplum Rebloom", code(t), false);
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i == j {
            let k = Self::get_mut(s, i);
            k.chatoyant = k.chatoyant.saturating_sub(1);
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"overtone":k.overtone,"zone":k.zone,"candle":k.candle,"chatoyant":k.chatoyant,"extended":k.extended})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.zone as f64 * 0.3 + k.overtone as f64 * 0.16
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.zone | (k.overtone << 3)
    }
}
