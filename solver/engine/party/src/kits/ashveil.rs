//! Bait is separate from its enemy-wide debuffs. Rancor requires Charges.
//! Banquet spends Gluttony between groups, so a kill can fund another burst.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Ashveil {
    bait: Option<usize>,
    charges: u8,
    gluttony: u8,
    gained: u32,
    turns: u8,
    pending: bool,
    attacker: Option<usize>,
}
impl Ashveil {
    fn aura(s: &mut State, i: usize, active: bool) {
        if Self::get(s, i).bait.is_none() {
            return;
        }
        for t in s.live() {
            if active {
                s.debuff(i, t, Debuff::Bait, 999, f64::INFINITY);
            } else {
                s.debuffs[t][Debuff::Bait as usize] = 999;
            }
            if s.eid(i) >= 1 {
                s.debuffs[t][Debuff::Beware as usize] = 999;
            }
            if s.eid(i) >= 6 {
                s.debuffs[t][Debuff::AshRes as usize] = 999;
            }
        }
    }
    fn find_bait(s: &mut State, i: usize) -> Option<usize> {
        if let Some(t) = Self::get(s, i).bait.filter(|&t| s.alive(t)) {
            return Some(t);
        }
        let target = s
            .live()
            .into_iter()
            .filter(|&t| s.living(t))
            .min_by(|&a, &b| s.enemy_hp(a).total_cmp(&s.enemy_hp(b)));
        Self::get_mut(s, i).bait = target;
        Self::aura(s, i, false);
        target
    }
    fn eat(s: &mut State, i: usize, amount: f64) {
        let cap = if s.eid(i) >= 2 {
            s.u(i).rank(2, 0)
        } else {
            s.p(i, 4, 5)
        } as u8;
        let k = Self::get_mut(s, i);
        k.gluttony = (k.gluttony + amount as u8).min(cap);
        k.gained += amount as u32;
    }
    fn charges(s: &mut State, i: usize, amount: f64) {
        Self::get_mut(s, i).charges =
            (Self::get(s, i).charges + amount as u8).min(s.p(i, 4, 1) as u8);
    }
}
impl Kit for Ashveil {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).charges = s.p(i, 4, 0) as u8;
    }
    fn entry(s: &mut State, i: usize) {
        Self::find_bait(s, i);
        // Shadow's reference resolves this enabled technique at entry.
        // The MoC host only runs attacks from the designated starter.
        if s.cfg.tech[i] && (s.moc.is_none() || s.entry_attack(i)) {
            Self::charges(s, i, s.p(i, 7, 2));
            s.aoe(i, Hit::new("tech", s.p(i, 7, 1), 0.));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn after_entry(s: &mut State, i: usize) {
        Self::find_bait(s, i);
        Self::aura(s, i, false);
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[1.], false, 20.);
            return;
        }
        s.spend(i, -1, false);
        let Some(t) = s.target(a.2) else { return };
        let same = Self::find_bait(s, i) == Some(t);
        Self::get_mut(s, i).bait = Some(t);
        Self::aura(s, i, true);
        Self::eat(s, i, s.u(i).trace(101, 0));
        s.energy(i, 30., 0.);
        for part in [0.6, 0.4] {
            s.hit(i, t, Hit::new("skill", s.p(i, 2, 0) * part, 20. * part));
        }
        if same {
            s.hit(i, t, Hit::new("skill", s.p(i, 2, 2), 0.));
            s.spend(i, s.p(i, 2, 4) as i32, false);
        }
        s.finish(i, &[t], "skill", true);
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        s.t_codes()
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.pay_ult(i);
        let Some(t) = s.target(arg) else { return };
        Self::get_mut(s, i).bait = Some(t);
        Self::aura(s, i, true);
        Self::eat(s, i, s.u(i).trace(101, 1));
        if s.eid(i) >= 4 {
            Self::get_mut(s, i).turns = s.duration(i, i, s.u(i).rank(4, 1));
        }
        for _ in 0..20 {
            s.hit(i, t, Hit::new("ult", s.p(i, 3, 0) * 0.05, 30. * 0.05));
        }
        s.finish(i, &[t], "ult", false);
        Self::charges(s, i, s.p(i, 3, 1));
        s.q.request(Act::new("banquet", i, -1));
    }
    fn resolve(s: &mut State, i: usize, key: &str, _arg: i32) {
        let enhanced = key == "banquet";
        if !enhanced {
            Self::get_mut(s, i).pending = false;
        }
        let mut target = Self::find_bait(s, i);
        let Some(first_target) = target else { return };
        if s.board().is_some_and(|b| !b.can_act(i)) {
            return;
        }
        if !enhanced {
            let cost = s.p(i, 4, 2) as u8;
            let k = Self::get_mut(s, i);
            if k.charges < cost {
                return;
            }
            k.charges -= cost;
        }
        let mut targets = Vec::new();
        let mut paid = 0_u32;
        let cost = s.p(i, 3, 2) as u8;
        let mut first = true;
        while let Some(t) = target {
            if !first {
                paid += u32::from(cost);
                Self::get_mut(s, i).gluttony -= cost;
            }
            if !targets.contains(&t) {
                targets.push(t);
            }
            let coef = if first { s.p(i, 4, 3) } else { s.p(i, 3, 3) };
            for _ in 0..10 {
                s.hit(
                    i,
                    t,
                    Hit::new("fua", coef * 0.1, if first { 0.5 } else { 0. }),
                );
            }
            if first {
                s.energy(i, 5., 0.);
            }
            first = false;
            if !s.alive(t) {
                Self::eat(s, i, s.u(i).trace(101, 3));
                target = Self::find_bait(s, i);
            }
            if !enhanced
                || Self::get(s, i).gluttony < cost
                || !s.live().into_iter().any(|j| s.living(j))
            {
                break;
            }
        }
        s.finish(i, &targets, "fua", false);
        Self::eat(s, i, s.p(i, 4, 4));
        if enhanced && s.eid(i) >= 2 {
            Self::eat(s, i, (f64::from(paid) * s.u(i).rank(2, 1)).floor());
        }
        s.actor_event(
            i,
            if enhanced { "Banquet" } else { "Rancor" },
            code(first_target),
            false,
        );
    }
    fn observe(s: &mut State, i: usize, e: &mut Event<'_>) {
        match e {
            Event::BeforeHit { actor, target, .. }
                if *actor != i && Self::get(s, i).bait == Some(*target) =>
            {
                Self::get_mut(s, i).attacker = Some(*actor);
            }
            Event::Attack { actor, targets, .. } if *actor != i => {
                let k = Self::get_mut(s, i);
                let hit = k.attacker.take() == Some(*actor)
                    || k.bait.is_some_and(|t| targets.contains(&t));
                if hit {
                    s.energy(i, 0., s.p(i, 4, 6));
                    let k = Self::get(s, i);
                    if k.charges > 0 && !k.pending && s.board().is_none_or(|b| b.can_act(i)) {
                        Self::get_mut(s, i).pending = true;
                        s.q.request(Act::new("rancor", i, -1));
                    }
                }
            }
            Event::Phase => {
                if s.moc_wave_start() {
                    Self::get_mut(s, i).pending = false;
                }
                Self::get_mut(s, i).bait = None;
                Self::find_bait(s, i);
            }
            Event::Kill { .. } => {
                Self::find_bait(s, i);
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i == j {
            let k = Self::get_mut(s, i);
            k.turns = k.turns.saturating_sub(1);
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let u = s.u(i);
        let k = Self::get(s, i);
        let follow = q.tag == "fua";
        m.cd += u.trace(103, 0) + if follow { u.trace(103, 1) } else { 0. };
        if k.bait.is_some() {
            m.ignore += s.p(i, 2, 3);
            if u.eid >= 6 {
                m.pen += u.rank(6, 0);
            }
        }
        if let Some(t) = q.target {
            if u.eid >= 1 {
                let ratio = s.enemy_hp(t) / s.enemy_max_hp(t).max(1.);
                m.vuln += if ratio <= u.rank(1, 1) {
                    u.rank(1, 2)
                } else {
                    u.rank(1, 0)
                };
            }
        }
        if q.actor == i {
            if k.turns > 0 {
                m.atk += u.rank(4, 0);
            }
            if follow {
                m.dmg += u.trace(102, 0) + f64::from(k.gluttony) * u.trace(102, 2);
            }
            if u.eid >= 6 {
                m.dmg += f64::from(k.gained).min(u.rank(6, 2)) * u.rank(6, 1);
            }
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"bait":k.bait.map(code),"charges":k.charges,"gluttony":k.gluttony,"gained":k.gained,
           "turns":k.turns,"pending":k.pending,"attacker":k.attacker})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.charges) * 0.22 + f64::from(k.gluttony) * 0.045
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.charges | (k.gluttony << 2)
    }
}
