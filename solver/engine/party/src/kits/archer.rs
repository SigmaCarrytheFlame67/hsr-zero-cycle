//! Archer's successive Circuit skills share one normal turn. Inserts
//! can resolve between segments while the original gauge keeps its distance.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Archer {
    charges: u8,
    pub(super) casts: u8,
    turn_casts: u8,
    guardian: u8,
    pending: bool,
}
impl Kit for Archer {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).charges = s.u(i).trace(102, 0) as u8;
        s.sp_cap += s.u(i).trace(101, 0) as i32;
    }
    fn entry(s: &mut State, i: usize) {
        if s.entry_attack(i) {
            Self::get_mut(s, i).charges += s.p(i, 7, 1) as u8;
            s.aoe(i, Hit::new("tech", s.p(i, 7, 0), 20.));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        let k = Self::get(s, i);
        if k.casts > 0 {
            out.push(Act::new("end", i, -1));
        } else {
            s.options(i, "basic", out);
        }
        if s.sp >= 2 && k.casts < s.p(i, 2, 4) as u8 {
            s.options(i, "skill", out);
        }
    }
    fn label(a: Act) -> &'static str {
        match a.0 {
            "end" => "End Circuit",
            "basic" => "Basic",
            "skill" => "Skill",
            "ult" => "Ultimate",
            _ => "Mind’s Eye",
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        match a.0 {
            "end" => {
                Self::get_mut(s, i).casts = 0;
                return;
            }
            "basic" => {
                s.basic(i, a.2, &[0.3, 0.35, 0.35], false, 20.);
                return;
            }
            _ => {}
        }
        if !s.repeating {
            s.spend(i, -2, false);
            Self::get_mut(s, i).casts += 1;
        }
        Self::get_mut(s, i).turn_casts += 1;
        s.energy(i, 30., 0.);
        if let Some(t) = s.target(a.2) {
            s.hit(i, t, Hit::new("skill", s.p(i, 2, 0), 20.));
            s.finish(i, &[t], "skill", true);
        }
        if s.eid(i) >= 1 && Self::get(s, i).turn_casts == s.u(i).rank(1, 0) as u8 {
            s.spend(i, s.u(i).rank(1, 1) as i32, false);
        }
        if s.repeating {
            return;
        }
        let joint = s
            .find(Role::Rin)
            .is_some_and(|j| Rin::get(s, j).joint_pending);
        if Self::get(s, i).casts < s.p(i, 2, 4) as u8
            && (s.sp >= 2 || joint)
            && (0..s.enemy_count()).any(|t| s.living(t))
        {
            s.next_segment = Some("circuit");
        } else {
            Self::get_mut(s, i).casts = 0;
        }
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        s.t_codes()
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        if let Some(t) = s.target(arg) {
            if s.eid(i) >= 2 {
                s.debuff(
                    i,
                    t,
                    Debuff::Quantum,
                    s.u(i).rank(2, 1) as u16,
                    f64::INFINITY,
                );
            }
            for j in 0..15 {
                let part = if j < 14 { 0.04 } else { 0.44 };
                s.hit(i, t, Hit::new("ult", s.p(i, 3, 0) * part, 30. * part));
            }
            s.finish(i, &[t], "ult", false);
        }
        let charges = Self::get(s, i).charges + s.p(i, 3, 1) as u8;
        Self::get_mut(s, i).charges = charges.min(s.p(i, 3, 2) as u8);
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Phase if s.moc_wave_start() => {
                let k = Self::get_mut(s, i);
                k.pending = false;
                k.turn_casts = 0;
                k.casts = 0;
            }
            Event::TurnStart {
                actor,
                extra: false,
            } if *actor == i => {
                let k = Self::get_mut(s, i);
                k.turn_casts = 0;
                k.casts = 0;
                if s.eid(i) >= 6 {
                    s.spend(i, 1, false);
                }
            }
            Event::TurnEnd {
                actor,
                extra: false,
            } if *actor == i => {
                let k = Self::get_mut(s, i);
                k.guardian = k.guardian.saturating_sub(1);
                k.casts = 0;
                k.turn_casts = 0;
            }
            Event::Sp { attempted, .. }
                if *attempted > 0 && s.sp >= s.u(i).trace(103, 2) as i32 =>
            {
                Self::get_mut(s, i).guardian = s.duration(i, i, s.u(i).trace(103, 1));
            }
            Event::Attack { actor, targets, .. } if *actor != i && !targets.is_empty() => {
                let k = Self::get_mut(s, i);
                if k.charges > 0 && !k.pending {
                    k.pending = true;
                    s.q.request(Act::new("mind_eye", i, code(targets[0])));
                }
            }
            _ => {}
        }
    }
    fn resolve(s: &mut State, i: usize, key: &str, arg: i32) {
        debug_assert_eq!(key, "mind_eye");
        let k = Self::get_mut(s, i);
        k.pending = false;
        if k.charges == 0 {
            return;
        }
        let t = (-10 - arg) as usize;
        let t = if s.alive(t) {
            t
        } else {
            let targets: Vec<usize> = s.live().into_iter().filter(|&j| s.living(j)).collect();
            match targets.len() {
                0 => return,
                1 => targets[0],
                _ => s.rng.choice(&targets),
            }
        };
        Self::get_mut(s, i).charges -= 1;
        s.hit(i, t, Hit::new("fua", s.p(i, 4, 0), 10.));
        s.energy(i, 5., 0.);
        s.spend(i, 1, false);
        s.finish(i, &[t], "fua", false);
        s.actor_event(i, "Mind’s Eye", code(t), false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        if s.eid(i) >= 2
            && s.u(q.actor).elem == Elem::Quantum
            && q.target.is_some_and(|t| s.has(t, Debuff::Quantum))
        {
            m.pen += s.u(i).rank(2, 0);
        }
        if q.actor != i {
            return;
        }
        let k = Self::get(s, i);
        if k.guardian > 0 {
            m.cd += s.u(i).trace(103, 0);
        }
        if q.tag == "ult" && s.eid(i) >= 4 {
            m.dmg += s.u(i).rank(4, 0);
        }
        if q.tag == "skill" {
            let cap = s.p(i, 2, 2) + if s.eid(i) >= 6 { s.u(i).rank(6, 0) } else { 0. };
            m.dmg += cap.min(k.casts.saturating_sub(1) as f64) * s.p(i, 2, 1);
            if s.eid(i) >= 6 {
                m.ignore += s.u(i).rank(6, 1);
            }
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"charges":k.charges,"casts":k.casts,"turn_casts":k.turn_casts,"guardian":k.guardian,"pending":k.pending})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.charges as f64 * 0.3 + k.casts as f64 * 0.34
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.charges | (k.casts << 4)
    }
}
