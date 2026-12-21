//! Novaflare 11217 Divine Provision. Each packet grants Energy,
//! including overheals and a second pass on the same target.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Huohuo {
    provision: u8,
    cleanses: u8,
    revives: u8,
    low_hp: f64,
    woven: [u8; 4],
    tail: [u8; 4],
}
impl Huohuo {
    fn renew(s: &mut State, i: usize, opening: bool) {
        let turns = if opening {
            s.u(i).trace(101, 1)
        } else {
            s.p(i, 4, 0) + if s.eid(i) >= 1 { s.u(i).rank(1, 0) } else { 0. }
        };
        let charges = s.p(i, 4, 6);
        let k = Self::get_mut(s, i);
        k.provision = turns as u8;
        k.cleanses = charges as u8;
    }
    fn restore(s: &mut State, i: usize, j: usize, ratio: f64, flat: f64) {
        if s.eid(i) >= 6 {
            Self::get_mut(s, i).woven[j] = s.duration(i, j, s.u(i).rank(6, 1));
        }
        if s.eid(i) >= 4 {
            Self::get_mut(s, i).low_hp = s.u(i).rank(4, 0) * (1. - s.hp[j] / s.max_hp[j]);
        }
        s.heal(i, j, ratio * s.max_hp[i] + flat);
        Self::get_mut(s, i).low_hp = 0.;
    }
    fn talent_packet(s: &mut State, i: usize, j: usize) {
        if Self::get(s, i).cleanses > 0 && s.moc_cleanse(j) {
            Self::get_mut(s, i).cleanses -= 1;
        }
        s.energy(i, s.u(i).trace(103, 0), 0.);
        Self::restore(s, i, j, s.p(i, 4, 2), s.p(i, 4, 4));
    }
    fn talent(s: &mut State, i: usize, j: usize) {
        if Self::get(s, i).provision == 0 || s.hp[j] <= 0. {
            return;
        }
        Self::talent_packet(s, i, j);
        let least = SLOTS
            .filter(|&a| s.hp[a] > 0.)
            .min_by(|&a, &b| (s.hp[a] / s.max_hp[a]).total_cmp(&(s.hp[b] / s.max_hp[b])));
        if let Some(t) = least {
            Self::talent_packet(s, i, t);
        }
        for t in SLOTS {
            if s.hp[t] > 0. && s.hp[t] / s.max_hp[t] <= s.p(i, 4, 5) {
                Self::talent_packet(s, i, t);
            }
        }
    }
}
impl Kit for Huohuo {
    fn setup(s: &mut State, i: usize) {
        if s.eid(i) >= 2 {
            Self::get_mut(s, i).revives = s.u(i).rank(2, 1) as u8;
        }
    }
    fn entry(s: &mut State, i: usize) {
        s.energy(i, s.u(i).trace(101, 0), 0.);
        Self::renew(s, i, true);
        if s.cfg.tech[i] {
            for t in s.live() {
                s.debuff(i, t, Debuff::Horror, s.p(i, 7, 2) as u16, s.p(i, 7, 0));
            }
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            s.ally_skill(i, out);
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[0.2, 0.2, 0.2, 0.4], true, 20.);
            return;
        }
        s.spend(i, -1, false);
        let j = a.2 as usize;
        s.moc_cleanse(j);
        Self::restore(s, i, j, s.p(i, 2, 0), s.p(i, 2, 1));
        let prev = (0..j).rev().find(|&k| s.hp[k] > 0.);
        let next = (j + 1..4).find(|&k| s.hp[k] > 0.);
        for k in [prev, next].into_iter().flatten() {
            Self::restore(s, i, k, s.p(i, 2, 2), s.p(i, 2, 3));
        }
        s.energy(i, 30., 0.);
        Self::renew(s, i, false);
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        Self::talent(s, i, i);
        for j in SLOTS {
            if j == i || s.hp[j] <= 0. {
                continue;
            }
            s.energy(j, 0., s.u(j).energy_cap * s.p(i, 3, 0));
            Self::get_mut(s, i).tail[j] = s.duration(i, j, s.p(i, 3, 2));
        }
        Self::renew(s, i, false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        let j = q.actor;
        if i == j {
            m.healing += k.low_hp;
        }
        if k.provision > 0 && s.eid(i) >= 1 {
            m.spd += s.u(i).rank(1, 2);
            if i == j {
                m.healing += s.u(i).rank(1, 1);
            }
        }
        if k.woven[j] > 0 {
            m.dmg += s.u(i).rank(6, 0);
        }
        if k.tail[j] > 0 {
            let mut boost = s.p(i, 3, 1);
            if s.u(j).energy_cap >= s.u(i).trace(102, 1) {
                boost += s.u(i).trace(102, 2);
            }
            m.atk += boost;
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::TurnStart {
                actor,
                extra: false,
            } => {
                Self::talent(s, i, *actor);
                if *actor == i {
                    let k = Self::get_mut(s, i);
                    k.provision = k.provision.saturating_sub(1);
                }
            }
            Event::BeforeUltimate(a) if a.slot() != i => Self::talent(s, i, a.slot()),
            Event::Fatal { actor } if s.hp[*actor] <= 0. => {
                let k = Self::get_mut(s, i);
                if k.revives > 0 && k.provision > 0 {
                    k.revives -= 1;
                    k.provision -= 1;
                    s.heal(*actor, *actor, s.u(i).rank(2, 0) * s.max_hp[*actor]);
                }
            }
            Event::BeforeDamage { target, damage, .. } if s.has(*target, Debuff::Horror) => {
                **damage *= 1. - s.p(i, 7, 1);
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.woven[j] = k.woven[j].saturating_sub(1);
        k.tail[j] = k.tail[j].saturating_sub(1);
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"provision":k.provision,"cleanses":k.cleanses,"revives":k.revives,"woven":k.woven,"tail":k.tail})
    }
    fn score(s: &State, i: usize) -> f64 {
        Self::get(s, i).provision as f64 * 0.2
    }
    fn focus(s: &State, i: usize) -> u8 {
        Self::get(s, i).provision
    }
}
