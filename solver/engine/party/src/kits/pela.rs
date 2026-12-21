//! Pela applies Exposed before the first Ultimate packet. Her additional
//! damage does not emit another attack or create another field tally.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Pela {
    wipe: bool,
    charge: u8,
}
impl Kit for Pela {
    fn entry(s: &mut State, i: usize) {
        if !s.entry_attack(i) {
            return;
        }
        let live = s.live();
        if !live.is_empty() {
            let t = s.rng.choice(&live);
            s.hit(i, t, Hit::new("tech", s.p(i, 7, 3), 20.));
            s.finish(i, &[t], "tech", false);
        }
        for t in live {
            s.debuff(i, t, Debuff::Preemptive, s.p(i, 7, 2) as u16, s.p(i, 7, 0));
        }
        s.actor_event(i, "Technique", -1, false);
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[0.5, 0.5], false, 20.);
            return;
        }
        s.spend(i, -1, false);
        let Some(t) = s.target(a.2) else { return };
        // No dispellable buff is registered on Pom-Pom or any Ranger.
        if s.eid(i) >= 4 {
            s.debuff(
                i,
                t,
                Debuff::Analysis,
                s.u(i).rank(4, 2) as u16,
                s.u(i).rank(4, 0),
            );
        }
        s.energy(i, 30., 0.);
        s.hit(i, t, Hit::new("skill", s.p(i, 2, 0), 20.));
        s.finish(i, &[t], "skill", !s.repeating);
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        let live = s.live();
        for &t in &live {
            s.debuff(i, t, Debuff::Exposed, s.p(i, 3, 2) as u16, s.p(i, 3, 0));
        }
        for &t in &live {
            s.hit(i, t, Hit::new("ult", s.p(i, 3, 3), 20.));
        }
        s.finish(i, &live, "ult", false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        m.ehr += s.u(i).trace(102, 0);
        if q.actor == i && Self::get(s, i).charge > 0 {
            m.spd += s.u(i).rank(2, 0);
        }
        let Some(t) = q.target else { return };
        let mut ignore = 0.;
        if s.has(t, Debuff::Exposed) {
            ignore += s.p(i, 3, 1);
        }
        if s.has(t, Debuff::Preemptive) {
            ignore += s.p(i, 7, 1);
        }
        m.ignore += ignore;
        if s.u(q.actor).elem == Elem::Ice && s.has(t, Debuff::Analysis) {
            m.pen += s.u(i).rank(4, 1);
        }
        if q.actor == i {
            if s.debuffs[t].iter().any(|&x| x > 0) {
                m.dmg += s.u(i).trace(101, 0);
            }
            if Self::get(s, i).wipe {
                m.dmg += s.u(i).trace(103, 0);
            }
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Kill { .. } if s.eid(i) >= 1 => s.energy(i, s.u(i).rank(1, 0), 0.),
            Event::Attack { actor, targets, .. } if *actor == i => {
                let mut paid = false;
                for &t in targets.iter() {
                    if !s.debuffs[t].iter().any(|&n| n > 0) {
                        continue;
                    }
                    if !paid {
                        s.energy(i, s.p(i, 4, 0), 0.);
                        paid = true;
                    }
                    if s.eid(i) >= 6 {
                        s.hit(i, t, Hit::new("additional", s.u(i).rank(6, 0), 0.));
                    }
                }
                Self::get_mut(s, i).wipe = false;
            }
            _ => {}
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        json!({"wipe":Self::get(s,i).wipe,"charge":Self::get(s,i).charge})
    }
    fn score(s: &State, _i: usize) -> f64 {
        (0..s.enemy_count())
            .filter(|&t| s.has(t, Debuff::Exposed))
            .count() as f64
            * 0.12
    }
}
