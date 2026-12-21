//! Rin Tohsaka. Freeform checks Archer's committed cast count after
//! the attack event. Its two halves have distinct owners and finish hooks.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Rin {
    gems: u16,
    shadow: u16,
    haste: u8,
    bounces: u8,
    stacks: [u8; 4],
    turns: [u8; 4],
    pub(super) joint_pending: bool,
    joint_used: bool,
    archer: Option<usize>,
}
impl Rin {
    fn add(s: &mut State, i: usize, amount: u16) {
        let cap = s.p(i, 4, 5) as u16;
        let k = Self::get_mut(s, i);
        k.gems = cap.min(k.gems + amount);
    }
    fn enhanced(s: &State, i: usize) -> bool {
        let k = Self::get(s, i);
        k.shadow > 0 || k.gems >= s.p(i, 4, 4) as u16 || s.sp >= s.p(i, 4, 3) as i32
    }
    fn living(s: &State) -> Vec<usize> {
        s.live().into_iter().filter(|&t| s.living(t)).collect()
    }
    fn experiment(s: &mut State, i: usize) {
        let mut points = 0;
        if Self::get(s, i).shadow == 0 && !s.repeating {
            points = (s.sp - s.p(i, 9, 3) as i32).max(0);
            for _ in 0..points {
                s.spend(i, -1, false);
                Self::add(s, i, s.p(i, 9, 4) as u16);
            }
        }
        let k = Self::get(s, i);
        let pool = if k.shadow > 0 { k.shadow } else { k.gems };
        let cost = s.p(i, 9, 1) as u16;
        let budget = (s.p(i, 9, 5) as u16).min(pool / cost);
        let live = s.live();
        for _ in 0..4 {
            for &t in &live {
                s.hit(i, t, Hit::new("skill", s.p(i, 9, 0) * 0.25, 5.));
            }
        }
        Self::get_mut(s, i).bounces = 0;
        for _ in 0..budget {
            let fresh = Self::living(s);
            if fresh.is_empty() {
                break;
            }
            let t = s.rng.choice(&fresh);
            s.hit(i, t, Hit::new("skill", s.p(i, 9, 2), 2.));
            Self::get_mut(s, i).bounces += 1;
        }
        if !s.repeating {
            if Self::get(s, i).shadow > 0 {
                Self::get_mut(s, i).shadow = 0;
            } else {
                let used = u16::from(Self::get(s, i).bounces) * cost;
                Self::get_mut(s, i).gems -= used;
                if s.eid(i) >= 1 && used >= s.u(i).rank(1, 0) as u16 {
                    Self::get_mut(s, i).shadow = used;
                }
            }
        }
        s.energy(i, 30., 0.);
        s.finish(i, &live, "skill", points > 0);
        Self::get_mut(s, i).haste = s.duration(i, i, s.u(i).trace(102, 1));
    }
}
impl Kit for Rin {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).archer = s.find(Role::Archer);
        Self::get_mut(s, i).gems = s.p(i, 4, 0) as u16;
        s.sp_cap += s.u(i).trace(101, 0) as i32;
    }
    fn entry(s: &mut State, i: usize) {
        Self::get_mut(s, i).haste = s.duration(i, i, s.u(i).trace(102, 1));
        if s.cfg.tech[i] {
            Self::add(s, i, s.p(i, 7, 0) as u16);
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if Self::enhanced(s, i) {
            out.push(Act::new("skill", i, -1));
        } else if s.sp > 0 {
            s.options(i, "skill", out);
        }
    }
    fn label(a: Act) -> &'static str {
        match (a.0, a.2) {
            ("skill", -1) => "Enhanced Skill",
            ("skill", _) => "Skill",
            ("basic", _) => "Basic",
            _ => "Ultimate",
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[1.], false, 20.);
        } else if Self::enhanced(s, i) || a.2 == -1 {
            Self::experiment(s, i);
        } else {
            s.spend(i, -1, false);
            let Some(t) = s.target(a.2) else { return };
            s.energy(i, 30., 0.);
            s.hit(i, t, Hit::new("skill", s.p(i, 2, 0), 20.));
            s.finish(i, &[t], "skill", true);
        }
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        s.t_codes()
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        s.spend(i, s.p(i, 3, 3) as i32, false);
        Self::add(s, i, s.u(i).trace(103, 0) as u16);
        if s.eid(i) >= 6 {
            Self::add(s, i, s.u(i).rank(6, 1) as u16);
            s.q.enqueue(Act::new("extra", i, i as i32));
        }
        let Some(prime) = s.target(arg) else { return };
        let mut targets = vec![prime];
        targets.extend(s.live().into_iter().filter(|&t| t != prime));
        for &t in &targets {
            s.debuff(i, t, Debuff::Rin, s.p(i, 3, 5) as u16, f64::INFINITY);
        }
        for &t in &targets {
            s.hit(
                i,
                t,
                Hit::new(
                    "ult",
                    s.p(i, 3, usize::from(t != prime)),
                    if t == prime { 30. } else { 20. },
                ),
            );
        }
        s.finish(i, &targets, "ult", false);
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Phase if s.moc_wave_start() => Self::get_mut(s, i).joint_pending = false,
            Event::Sp {
                actor, attempted, ..
            } if *actor < 4 && *attempted != 0 => {
                let j = *actor;
                Self::add(s, i, attempted.unsigned_abs() as u16);
                let cap = if j == i && s.eid(i) >= 4 {
                    s.u(i).rank(4, 0) as u8
                } else {
                    1
                };
                let turns = s.duration(i, j, s.p(i, 4, 1));
                let k = Self::get_mut(s, i);
                k.stacks[j] = (k.stacks[j] + 1).min(cap);
                k.turns[j] = turns;
            }
            Event::Attack {
                actor,
                tag: "skill",
                ..
            } => {
                let k = Self::get(s, i);
                if k.archer != Some(*actor) || k.joint_used || k.joint_pending {
                    return;
                }
                let casts = Archer::get(s, *actor).casts;
                if casts > 0 && (s.sp <= s.p(i, 5, 2) as i32 || casts == 5) {
                    Self::get_mut(s, i).joint_pending = true;
                    s.q.request(Act::new("freeform", i, -1));
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.turns[j] = k.turns[j].saturating_sub(1);
        if k.turns[j] == 0 {
            k.stacks[j] = 0;
        }
        if j == i {
            k.joint_used = false;
            k.haste = k.haste.saturating_sub(1);
        }
    }
    fn resolve(s: &mut State, i: usize, key: &str, _arg: i32) {
        debug_assert_eq!(key, "freeform");
        Self::get_mut(s, i).joint_pending = false;
        let Some(j) = Self::get(s, i).archer else {
            return;
        };
        if Self::get(s, i).joint_used || Self::living(s).is_empty() {
            return;
        }
        Self::get_mut(s, i).joint_used = true;
        for (actor, param, parts, ratio, tough) in [(j, 3, 4, 0.25, 0.), (i, 0, 5, 0.2, 4.)] {
            let targets = s.live();
            for _ in 0..parts {
                for &t in &targets {
                    s.hit(actor, t, Hit::new("fua", s.p(i, 5, param) * ratio, tough));
                }
            }
            if actor == i {
                s.energy(i, 10., 0.);
            }
            s.finish(actor, &targets, "fua", false);
            if actor == i {
                s.spend(i, s.p(i, 5, 1) as i32, false);
            }
            s.actor_event(actor, "Freeform joint attack", -1, false);
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        if i == q.actor || k.archer == Some(q.actor) {
            m.atk += s.u(i).trace(101, 1);
            let mut pen = s.u(i).trace(101, 2);
            if q.actor == i && s.eid(i) >= 6 {
                pen += s.u(i).rank(6, 0);
            }
            m.pen += pen;
        }
        if q.actor == i {
            if k.haste > 0 {
                m.spd += s.u(i).trace(102, 0);
            }
            if s.eid(i) >= 2 && q.tag == "skill" {
                m.dmg += s.u(i).rank(2, 0);
            }
        }
        if s.eid(i) >= 2 && q.tag == "skill" {
            m.final_mult += s.u(i).rank(2, 1) - 1.;
        }
        if q.target.is_some_and(|t| s.has(t, Debuff::Rin)) {
            m.vuln += s.p(i, 3, 4);
        }
        m.cd += k.stacks[q.actor] as f64 * s.p(i, 4, 2);
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"gems":k.gems,"shadow":k.shadow,"haste":k.haste,"bounces":k.bounces,
            "stacks":k.stacks,"turns":k.turns,"pending":k.joint_pending,"used":k.joint_used})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.gems.min(99) as f64 * 0.013 + k.shadow as f64 * 0.014
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        ((k.shadow > 0) as u8) << 7 | ((k.joint_used as u8) << 6) | (k.gems.min(63) as u8)
    }
}
