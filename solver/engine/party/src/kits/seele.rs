//! Novaflare Seele. The automatic Skill uses a committed action and
//! Resurgence opens a player-controlled extra turn. These share neither
//! an ability priority nor a normal-turn timer tick.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Seele {
    amp: u8,
    haste: u8,
    haste_turns: u8,
    nightshade: u8,
    night_turns: u8,
    ready: bool,
    pending: bool,
    bonus: bool,
    active: bool,
    ult_hit: f64,
    marks: Vec<(usize, f64)>,
}
impl Seele {
    fn ratio(s: &State, t: usize) -> f64 {
        s.enemy_hp(t) / s.enemy_max_hp(t).max(1.)
    }
    fn resurgence(s: &mut State, i: usize) {
        Self::get_mut(s, i).amp = s.duration(i, i, s.p(i, 4, 1));
        s.q.enqueue(Act::new("resurgence", i, i as i32));
    }
    fn skill(s: &mut State, i: usize, arg: i32, auto: bool) {
        let Some(t) = s.target(arg) else { return };
        Self::get_mut(s, i).active = true;
        if !auto {
            s.spend(i, -1, false);
            s.energy(i, 30., 0.);
        }
        let cap = if s.eid(i) >= 2 {
            s.u(i).rank(2, 0) as u8
        } else {
            1
        };
        Self::get_mut(s, i).haste = (Self::get(s, i).haste + 1).min(cap);
        Self::get_mut(s, i).haste_turns = s.duration(i, i, s.p(i, 2, 2));
        for part in [0.2, 0.1, 0.1, 0.6] {
            s.hit(i, t, Hit::new("skill", part * s.p(i, 2, 0), part * 20.));
        }
        s.finish(i, &[t], "skill", !auto);
        Self::get_mut(s, i).active = false;
    }
    fn detonate(s: &mut State, i: usize, targets: &[usize]) {
        for &t in targets {
            let mark = Self::get(s, i).marks.iter().find(|(x, _)| *x == t).copied();
            if let Some((_, dmg)) = mark {
                if s.alive(t) && s.has(t, Debuff::Butterfly) {
                    s.hit(
                        i,
                        t,
                        Hit {
                            true_damage: Some(dmg),
                            ..Hit::new("true", 0., 0.)
                        },
                    );
                }
            }
        }
    }
    fn auto(s: &mut State, i: usize, targets: &[usize]) {
        let k = Self::get(s, i);
        if !k.ready || k.pending {
            return;
        }
        let low = targets
            .iter()
            .copied()
            .filter(|&t| Self::ratio(s, t) <= s.p(i, 2, 3));
        if let Some(t) = low.min_by(|&a, &b| s.enemy_hp(a).total_cmp(&s.enemy_hp(b))) {
            Self::get_mut(s, i).pending = true;
            s.q.enqueue(Act::new("sheathed_blade", i, code(t)));
        }
    }
}
impl Kit for Seele {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).ready = true;
    }
    fn entry(s: &mut State, i: usize) {
        if s.cfg.tech[i] {
            Self::get_mut(s, i).amp = s.duration(i, i, s.p(i, 4, 1));
            let live = s
                .live()
                .into_iter()
                .filter(|&t| s.living(t))
                .collect::<Vec<_>>();
            let t = match live.len() {
                0 => return,
                1 => live[0],
                _ => s.rng.choice(&live),
            };
            s.hit(
                i,
                t,
                Hit {
                    force_crit: true,
                    ..Hit::new("tech", s.p(i, 2, 0), 0.)
                },
            );
            s.finish(i, &[t], "tech", false);
            s.actor_event(i, "Phantom Illusion", code(t), false);
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            Self::get_mut(s, i).active = true;
            s.basic(i, a.2, &[0.3, 0.7], false, 20.);
            s.adv(i, 10000. * s.u(i).trace(103, 0));
            Self::get_mut(s, i).active = false;
        } else {
            Self::skill(s, i, a.2, false);
        }
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        s.t_codes()
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        Self::get_mut(s, i).amp = s.duration(i, i, s.p(i, 4, 1));
        let Some(t) = s.target(arg) else { return };
        let k = Self::get_mut(s, i);
        k.active = true;
        k.ult_hit = 0.;
        s.hit(i, t, Hit::new("ult", s.p(i, 3, 0), 30.));
        s.finish(i, &[t], "ult", false);
        Self::get_mut(s, i).active = false;
        if s.eid(i) >= 6
            && s.alive(t)
            && s.debuff(
                i,
                t,
                Debuff::Butterfly,
                s.u(i).rank(6, 1) as u16,
                f64::INFINITY,
            )
        {
            let dmg = Self::get(s, i).ult_hit * s.u(i).rank(6, 0);
            let k = Self::get_mut(s, i);
            k.marks.retain(|&(x, _)| x != t);
            k.marks.push((t, dmg));
        }
    }
    fn resolve(s: &mut State, i: usize, key: &str, arg: i32) {
        debug_assert_eq!(key, "sheathed_blade");
        Self::get_mut(s, i).pending = false;
        if !Self::get(s, i).ready {
            return;
        }
        let t = (-10 - arg) as usize;
        let target = if s.alive(t) {
            Some(t)
        } else {
            s.live()
                .into_iter()
                .filter(|&t| s.living(t))
                .min_by(|&a, &b| Self::ratio(s, a).total_cmp(&Self::ratio(s, b)))
        };
        if let Some(t) = target {
            Self::get_mut(s, i).ready = false;
            Self::skill(s, i, code(t), true);
            s.actor_event(i, "Sheathed Blade", code(t), false);
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::TurnStart { actor, extra } if *actor == i => {
                Self::get_mut(s, i).bonus = s.active.is_some_and(|turn| turn.kind == "resurgence");
                if !*extra {
                    Self::get_mut(s, i).ready = true;
                }
            }
            Event::TurnEnd { actor, .. } if *actor == i => Self::get_mut(s, i).bonus = false,
            Event::Hit {
                actor,
                tag: "ult",
                damage,
                ..
            } if *actor == i && Self::get(s, i).active => {
                Self::get_mut(s, i).ult_hit += *damage;
            }
            Event::Attack { targets, .. } => {
                if !Self::get(s, i).marks.is_empty() {
                    Self::detonate(s, i, targets);
                }
                Self::auto(s, i, targets);
            }
            Event::Kill { actor, target } => {
                let t = *target;
                if *actor == i {
                    Self::get_mut(s, i).nightshade =
                        (Self::get(s, i).nightshade + 1).min(s.u(i).trace(101, 1) as u8);
                    Self::get_mut(s, i).night_turns = s.duration(i, i, s.u(i).trace(101, 2));
                    if s.eid(i) >= 4 {
                        s.energy(i, s.u(i).rank(4, 0), 0.);
                    }
                    if Self::get(s, i).active && !Self::get(s, i).bonus {
                        Self::resurgence(s, i);
                    }
                }
                if Self::get(s, i).marks.iter().any(|(x, _)| *x == t) {
                    if s.has(t, Debuff::Butterfly) {
                        Self::resurgence(s, i);
                    }
                    Self::get_mut(s, i).marks.retain(|&(x, _)| x != t);
                }
            }
            Event::Phase => {
                Self::get_mut(s, i).marks.clear();
                if s.moc_wave_start() {
                    // A queued blade aimed at a retired slot is gone.
                    let k = Self::get_mut(s, i);
                    k.pending = false;
                    k.bonus = false;
                }
            }
            Event::Fatal { actor } if *actor == i => Self::get_mut(s, i).marks.clear(),
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i != j {
            return;
        }
        let k = Self::get_mut(s, i);
        k.amp = k.amp.saturating_sub(1);
        k.haste_turns = k.haste_turns.saturating_sub(1);
        k.night_turns = k.night_turns.saturating_sub(1);
        if k.haste_turns == 0 {
            k.haste = 0;
        }
        if k.night_turns == 0 {
            k.nightshade = 0;
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        if q.actor != i {
            return;
        }
        let k = Self::get(s, i);
        m.spd += f64::from(k.haste) * s.p(i, 2, 1);
        m.dmg += f64::from(k.nightshade) * s.u(i).trace(101, 0);
        if k.amp > 0 {
            m.dmg += s.p(i, 4, 0);
            m.pen += s.u(i).trace(102, 0);
        }
        if s.eid(i) > 0
            && q.target
                .is_some_and(|t| Self::ratio(s, t) <= s.u(i).rank(1, 0))
        {
            m.crit += s.u(i).rank(1, 1);
            m.ignore += s.u(i).rank(1, 2);
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        let mut marks = vec![None; s.enemy_count().max(5)];
        for &(t, dmg) in &k.marks {
            marks[t] = Some(dmg);
        }
        json!({"amp":k.amp,"haste":k.haste,"haste_turns":k.haste_turns,"nightshade":k.nightshade,
            "night_turns":k.night_turns,"ready":k.ready,"pending":k.pending,"bonus":k.bonus,"active":k.active,
            "ult_hit":k.ult_hit,"marks":marks})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.amp) * 0.15 + f64::from(k.haste) * 0.11 + f64::from(k.nightshade) * 0.18
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.haste | (k.amp << 2) | (k.nightshade << 5) | (u8::from(k.ready) << 7)
    }
}
