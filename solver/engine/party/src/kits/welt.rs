//! Novaflare Welt. Slow is queried before every hit. The first attack
//! against Weightless can add Retribution to its own first packet.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Welt {
    stacks: [u8; 4],
    turns: [u8; 4],
    punishment: f64,
    delays: [u8; 32],
    attacked: [u32; 4],
}
impl Welt {
    fn refresh(s: &mut State, i: usize) {
        Self::get_mut(s, i).punishment =
            s.u(i).stairs(103, s.u(i).ehr + s.mods(Query::panel(i)).ehr);
    }
    fn strike(s: &mut State, i: usize, t: usize, h: Hit, seen: &mut Vec<usize>) {
        let slowed = s.enemy_modifier(t) < 0.;
        let (crit, cd) = if slowed && s.eid(i) >= 6 && matches!(h.tag, "skill" | "ult") {
            (s.u(i).rank(6, 0), s.u(i).rank(6, 1))
        } else {
            (0., 0.)
        };
        s.hit(i, t, Hit { crit, cd, ..h });
        let extra = |ratio: f64| Hit {
            crit,
            cd,
            ..Hit::new("additional", ratio, 0.)
        };
        if !seen.contains(&t) {
            seen.push(t);
            if matches!(h.tag, "basic" | "skill") {
                s.hit(
                    i,
                    t,
                    extra(h.coef * s.u(i).trace(102, usize::from(h.tag == "skill"))),
                );
            }
            if s.eid(i) >= 1 && h.tag != "basic" && s.has(t, Debuff::Weightless) {
                s.hit(i, t, extra(s.u(i).rank(1, 0) * s.p(i, 3, 0)));
            }
        }
        if slowed {
            s.hit(i, t, extra(s.p(i, 4, 0)));
            if s.eid(i) >= 2 {
                s.energy(i, s.u(i).rank(2, 0), 0.);
            }
        }
        if h.tag == "skill" {
            s.debuff(i, t, Debuff::Slow, s.p(i, 2, 3) as u16, s.p(i, 2, 1));
        }
    }
}
impl State {
    // StageAbility_Maze_Welt_Modifier checks each wave independently.
    // His trace's battle-entry Energy is separate and does not repeat.
    pub(crate) fn welt_dimension(&mut self, i: usize, label: &str) {
        if !self.zone_tech(i) {
            return;
        }
        for t in self.live() {
            if self.debuff(i, t, Debuff::Gravity, 1, self.p(i, 7, 0)) {
                self.delay(t, self.p(i, 7, 1));
            }
        }
        self.actor_event(i, label, -1, false);
    }
}
impl Kit for Welt {
    fn entry(s: &mut State, i: usize) {
        s.energy(i, s.u(i).trace(101, 3), 0.);
        Self::refresh(s, i);
        s.welt_dimension(i, "Technique");
    }
    fn enemy_speed(s: &State, i: usize, t: usize) -> f64 {
        let mut slow = 0.;
        for (key, id, k) in [
            (Debuff::Gravity, 7, 2),
            (Debuff::Imprison, 3, 3),
            (Debuff::Slow, 2, 2),
            (Debuff::Weightless, 4, 2),
        ] {
            if s.has(t, key) {
                slow += s.p(i, id, k);
            }
        }
        -slow
    }
    fn act(s: &mut State, i: usize, a: Act) {
        Self::refresh(s, i);
        let Some(mut t) = s.target(a.2) else { return };
        let mut seen = Vec::with_capacity(5);
        if a.0 == "basic" {
            s.basic_resources(i, 20., 1);
            Self::strike(s, i, t, Hit::new("basic", s.p(i, 1, 0), 10.), &mut seen);
        } else {
            s.spend(i, -1, false);
            for n in 0..5 {
                if n > 0 {
                    let live = s.live();
                    if live.is_empty() {
                        break;
                    }
                    t = s.rng.choice(&live);
                }
                s.energy(i, 6., 0.);
                Self::strike(s, i, t, Hit::new("skill", s.p(i, 2, 0), 10.), &mut seen);
            }
        }
        s.finish(i, &seen, a.0, a.0 == "skill" && !s.repeating);
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.energy[i] = 0.;
        s.energy(i, 5. + s.u(i).trace(103, 4), 0.);
        Self::refresh(s, i);
        let targets = s.live();
        let mut seen = Vec::with_capacity(5);
        for share in [0.1, 0.9] {
            for &t in &targets {
                Self::strike(
                    s,
                    i,
                    t,
                    Hit::new("ult", share * s.p(i, 3, 0), share * 20.),
                    &mut seen,
                );
            }
        }
        for &t in &targets {
            if s.debuff(i, t, Debuff::Imprison, 1, s.p(i, 3, 2)) {
                s.delay(t, s.p(i, 3, 1));
            }
        }
        s.finish(i, &targets, "ult", false);
        for t in s.live() {
            s.debuff(i, t, Debuff::Weightless, s.p(i, 3, 6) as u16, f64::INFINITY);
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        m.dmg += f64::from(k.stacks[q.actor]) * s.u(i).trace(101, 0);
        if q.actor == i {
            m.atk += k.punishment;
        }
        if q.target.is_some_and(|t| s.has(t, Debuff::Weightless)) {
            m.ignore += s.p(i, 4, 1);
            if s.eid(i) >= 4 {
                m.pen += s.u(i).rank(4, 0);
            }
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::BeforeHit {
                actor,
                target,
                tag,
                mods,
            } if !matches!(*tag, "break" | "dot" | "additional") => {
                let j = *actor;
                let t = *target;
                if !s.has(t, Debuff::Weightless) || Self::get(s, i).attacked[j] & (1 << t) != 0 {
                    return;
                }
                if Self::get(s, i).attacked[j] == 0 {
                    if Self::get(s, i).stacks[j] < s.u(i).trace(101, 1) as u8 {
                        Self::get_mut(s, i).stacks[j] += 1;
                        mods.dmg += s.u(i).trace(101, 0);
                    }
                    Self::get_mut(s, i).turns[j] = s.duration(i, j, s.u(i).trace(101, 2));
                }
                Self::get_mut(s, i).attacked[j] |= 1 << t;
                if Self::get(s, i).delays[t] < s.p(i, 3, 5) as u8 {
                    Self::get_mut(s, i).delays[t] += 1;
                    s.delay(t, s.p(i, 3, 4));
                }
            }
            Event::Attack { actor, .. } => Self::get_mut(s, i).attacked[*actor] = 0,
            Event::EnemyTurn { target } => Self::get_mut(s, i).delays[*target] = 0,
            Event::Phase => {
                let k = Self::get_mut(s, i);
                k.delays = [0; 32];
                k.attacked = [0; 4];
            }
            Event::TurnStart { .. } | Event::BeforeAction(_) => Self::refresh(s, i),
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.turns[j] = k.turns[j].saturating_sub(1);
        if k.turns[j] == 0 {
            k.stacks[j] = 0;
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"stacks":k.stacks,"turns":k.turns,"punishment":k.punishment,"delays":&k.delays[..s.enemy_count().max(5)],"attacked":k.attacked})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.stacks.iter().sum::<u8>() as f64 * 0.08
    }
    fn focus(s: &State, _i: usize) -> u8 {
        SLOTS.fold(0, |mask, j| {
            mask | ((s.has(j, Debuff::Weightless) as u8) << j)
        })
    }
}
