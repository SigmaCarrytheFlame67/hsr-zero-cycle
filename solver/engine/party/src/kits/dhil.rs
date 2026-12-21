//! Dan Heng • Imbibitor Lunae. Enhancing does not spend until the
//! player confirms a target. Heart stacks advance once per packet group.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Dhil {
    squama: u8,
    heart: u8,
    outroar: u8,
    turns: u8,
    pen: u8,
}

impl Dhil {
    const OPTIONS: [&'static str; 4] = ["basic", "basic1", "basic2", "basic3"];
    const IDS: [usize; 4] = [1, 8, 10, 12];
    const PARTS: [&'static [f64]; 4] = [
        &[0.3, 0.7],
        &[0.33, 0.33, 0.34],
        &[0.2; 5],
        &[0.142, 0.142, 0.142, 0.142, 0.142, 0.142, 0.148],
    ];
    fn stack(s: &mut State, i: usize) {
        let extra = s.eid(i) >= 1;
        let limit = (s.p(i, 4, 1) + if extra { s.u(i).rank(1, 0) } else { 0. }) as u8;
        let k = Self::get_mut(s, i);
        k.heart = limit.min(k.heart + 1 + u8::from(extra));
    }
}

impl Kit for Dhil {
    fn entry(s: &mut State, i: usize) {
        s.energy(i, s.u(i).trace(101, 0), 0.);
        if s.entry_attack(i) {
            Self::get_mut(s, i).squama = s.p(i, 7, 0) as u8;
            s.aoe(i, Hit::new("tech", s.p(i, 7, 2), 0.));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        let budget = s.sp + i32::from(Self::get(s, i).squama);
        for (k, name) in Self::OPTIONS.into_iter().enumerate() {
            if k as i32 <= budget {
                s.options(i, name, out);
            }
        }
    }
    fn label(a: Act) -> &'static str {
        match a.0 {
            "basic1" => "Enhanced Basic ×1",
            "basic2" => "Enhanced Basic ×2",
            "basic3" => "Enhanced Basic ×3",
            "ult" => "Ultimate",
            _ => "Basic",
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        let level = Self::OPTIONS.iter().position(|&name| name == a.0).unwrap();
        let sid = Self::IDS[level];
        if level > 0 {
            let free = level.min(Self::get(s, i).squama as usize);
            Self::get_mut(s, i).squama -= free as u8;
            if free > 0 {
                s.spend(i, -(free as i32), true);
            }
            if level > free {
                s.spend(i, free as i32 - level as i32, false);
            }
        }
        s.basic_resources(i, [20., 30., 35., 40.][level], i32::from(level == 0));
        let live = s.blast(a.2);
        let Some((&center, sides)) = live.split_first() else {
            return;
        };
        let pen = if level == 3 && s.eid(i) >= 6 {
            Self::get(s, i).pen as f64 * s.u(i).rank(6, 0)
        } else {
            0.
        };
        for (k, &share) in Self::PARTS[level].iter().enumerate() {
            let splash = level >= 2 && k >= 3;
            if splash {
                let cap = s.p(i, 2, 1) as u8;
                let turns = if s.eid(i) >= 4 { 2 } else { 1 };
                let kit = Self::get_mut(s, i);
                kit.outroar = cap.min(kit.outroar + 1);
                kit.turns = turns;
            }
            s.hit(
                i,
                center,
                Hit {
                    pen,
                    ..Hit::new(
                        "basic",
                        s.p(i, sid, 0) * share,
                        10. * (level + 1) as f64 * share,
                    )
                },
            );
            if splash {
                for &t in sides {
                    let coef = s.p(i, sid, 1) / if level == 2 { 2. } else { 4. };
                    s.hit(
                        i,
                        t,
                        Hit {
                            pen,
                            ..Hit::new("basic", coef, 5.)
                        },
                    );
                }
            }
            Self::stack(s, i);
        }
        if level == 3 {
            Self::get_mut(s, i).pen = 0;
        }
        s.finish(
            i,
            if level >= 2 { &live } else { &live[..1] },
            "basic",
            level > 0,
        );
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        s.t_codes()
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        let live = s.blast(arg);
        for share in [0.3, 0.3, 0.4] {
            for (idx, &t) in live.iter().enumerate() {
                s.hit(
                    i,
                    t,
                    Hit::new("ult", s.p(i, 3, usize::from(idx != 0)) * share, 20. * share),
                );
            }
            Self::stack(s, i);
        }
        let n = Self::get(s, i).squama + s.p(i, 3, 2) as u8 + u8::from(s.eid(i) >= 2);
        Self::get_mut(s, i).squama = n.min(s.p(i, 3, 3) as u8);
        if s.eid(i) >= 2 {
            s.adv(i, 10000.);
        }
        s.finish(i, &live, "ult", false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        if q.actor != i {
            return;
        }
        let k = Self::get(s, i);
        let mut cd = k.outroar as f64 * s.p(i, 2, 0);
        if q.target.is_some_and(|t| s.weak(t, Elem::Imaginary)) {
            cd += s.u(i).trace(103, 0);
        }
        m.cd += cd;
        m.dmg += k.heart as f64 * s.p(i, 4, 0);
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::TurnEnd {
                actor,
                extra: false,
            } if *actor == i => {
                let k = Self::get_mut(s, i);
                k.heart = 0;
                k.turns = k.turns.saturating_sub(1);
                if k.turns == 0 {
                    k.outroar = 0;
                }
            }
            Event::AfterAction(a) if s.eid(i) >= 6 && a.0 == "ult" && a.slot() != i => {
                let cap = s.u(i).rank(6, 1) as u8;
                let k = Self::get_mut(s, i);
                k.pen = (k.pen + 1).min(cap);
            }
            _ => {}
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"squama":k.squama,"heart":k.heart,"outroar":k.outroar,"turns":k.turns,"pen":k.pen})
    }
    fn score(s: &State, i: usize) -> f64 {
        Self::get(s, i).squama as f64 * 0.12
    }
    fn focus(s: &State, i: usize) -> u8 {
        Self::get(s, i).squama
    }
}
