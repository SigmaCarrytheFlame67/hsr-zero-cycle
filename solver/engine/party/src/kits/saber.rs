//! Dragon Reactor Core grants fixed Energy only when the next Skill
//! can fill the bar. Mana Burst checks before spending the cores.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Saber {
    cores: u8,
    gained: u32,
    ults: u16,
    surge: bool,
    overflow: f64,
    enhanced: bool,
    tech: u8,
    talent: u8,
    crown: u8,
    pub(super) next: f64,
}
impl Saber {
    fn cores(s: &mut State, i: usize, n: f64) {
        let max = s.p(i, 4, 6) as u8;
        let k = Self::get_mut(s, i);
        k.cores = (k.cores + n as u8).min(max);
        k.gained += n as u32;
        Self::surge(s, i);
    }
    fn ready(s: &State, i: usize) -> bool {
        let k = Self::get(s, i);
        let energy = s.energy[i] + f64::from(k.cores) * s.p(i, 4, 4);
        let err = s.u(i).err + s.mods(Query::panel(i)).energy_regen;
        k.cores > 0 && energy + 30. * err + 1e-6 >= s.u(i).energy_cap
    }
    fn surge(s: &mut State, i: usize) {
        if Self::get(s, i).surge && Self::ready(s, i) {
            Self::get_mut(s, i).surge = false;
            s.spend(i, 1, false);
            s.adv(i, 10000.);
            s.actor_event(i, "Mana Burst", -1, false);
        }
    }
}
impl Kit for Saber {
    fn setup(s: &mut State, i: usize) {
        let k = Self::get_mut(s, i);
        k.surge = true;
        k.next = 1.;
    }
    fn entry(s: &mut State, i: usize) {
        let cap = s.u(i).energy_cap;
        if s.energy[i] < cap * s.u(i).trace(102, 2) {
            s.energy(i, 0., cap * s.u(i).trace(102, 1) - s.energy[i]);
        }
        Self::cores(s, i, s.p(i, 4, 7));
        if s.cfg.tech[i] {
            Self::get_mut(s, i).tech = s.duration(i, i, s.p(i, 7, 1));
            Self::cores(s, i, s.p(i, 7, 2));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        if Self::get(s, i).enhanced {
            out.push(Act::new("basic", i, -1));
        } else {
            s.options(i, "basic", out);
            if s.sp > 0 {
                s.options(i, "skill", out);
            }
        }
    }
    fn label(a: Act) -> &'static str {
        match (a.0, a.2) {
            ("basic", -1) => "Enhanced Basic",
            ("basic", _) => "Basic",
            ("skill", _) => "Skill",
            _ => "Excalibur",
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" && Self::get(s, i).enhanced {
            let k = Self::get_mut(s, i);
            k.enhanced = false;
            k.surge = true;
            Self::cores(s, i, s.p(i, 8, 1));
            s.basic_resources(i, 30., 1);
            let hit = Hit::new("basic", s.p(i, 8, 0) / 2., 10.);
            let targets = s.split_aoe(i, hit, &[1.]);
            let n = targets.len();
            if (1..=2).contains(&n) {
                for &t in &targets {
                    s.hit(i, t, Hit::new("basic", s.p(i, 8, 4 - n), 0.));
                }
            }
            for &t in &targets {
                s.hit(i, t, hit);
            }
            s.finish(i, &targets, "basic", false);
        } else if a.0 == "basic" {
            s.basic(i, a.2, &[1.], false, 20.);
        } else {
            s.spend(i, -1, false);
            Self::get_mut(s, i).crown = s.duration(i, i, s.u(i).trace(103, 1));
            let used = if Self::ready(s, i) {
                Self::get(s, i).cores
            } else {
                0
            };
            if used == 0 {
                Self::cores(s, i, s.p(i, 2, 2));
            }
            let bonus = f64::from(used)
                * (s.p(i, 2, 3) + if s.eid(i) >= 2 { s.u(i).rank(2, 0) } else { 0. });
            let targets = s.split_blast(
                i,
                a.2,
                s.p(i, 2, 0) + bonus,
                s.p(i, 2, 1) + bonus,
                &[0.1, 0.1, 0.1, 0.7],
            );
            s.energy(i, 30., 0.);
            if used > 0 {
                Self::get_mut(s, i).cores -= used;
                s.energy(i, 0., f64::from(used) * s.p(i, 4, 4));
            }
            s.finish(i, &targets, "skill", true);
        }
        if s.eid(i) >= 1 {
            Self::cores(s, i, s.u(i).rank(1, 1));
        }
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        Self::get_mut(s, i).talent = s.duration(i, i, s.p(i, 4, 3));
        Self::cores(s, i, s.p(i, 4, 0));
        s.ult_bounces(i, s.p(i, 3, 1), 20. / s.p(i, 3, 2));
        let k = Self::get_mut(s, i);
        k.next = 1.;
        k.enhanced = true;
        k.ults += 1;
        let stock = std::mem::take(&mut k.overflow);
        if stock > 0. {
            s.energy(i, 0., stock);
        }
        if s.eid(i) >= 6 && (Self::get(s, i).ults - 1) % (s.u(i).rank(6, 1) as u16) == 0 {
            s.energy(i, 0., s.u(i).rank(6, 2));
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::BeforeUltimate(a) if a.slot() != i => {
                Self::get_mut(s, i).talent = s.duration(i, i, s.p(i, 4, 3));
                Self::cores(s, i, s.p(i, 4, 0));
            }
            Event::Energy {
                actor,
                amount,
                attempted,
            } if *actor == i => {
                let cap = if s.eid(i) >= 6 {
                    s.u(i).rank(6, 3)
                } else {
                    s.u(i).trace(102, 0)
                };
                let k = Self::get_mut(s, i);
                k.overflow = (k.overflow + (*attempted - *amount).max(0.)).min(cap);
                Self::surge(s, i);
            }
            Event::AfterAction(_) | Event::Break { .. } => Self::surge(s, i),
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i == j {
            let k = Self::get_mut(s, i);
            k.tech = k.tech.saturating_sub(1);
            k.talent = k.talent.saturating_sub(1);
            k.crown = k.crown.saturating_sub(1);
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        if q.actor != i {
            return;
        }
        let u = s.u(i);
        let k = Self::get(s, i);
        m.crit += u.trace(101, 0);
        m.cd += f64::from(k.gained).min(u.trace(103, 3)) * u.trace(103, 2);
        if k.crown > 0 {
            m.cd += u.trace(103, 0);
        }
        if k.tech > 0 {
            m.atk += s.p(i, 7, 0);
        }
        if k.talent > 0 {
            m.dmg += s.p(i, 4, 2);
        }
        if u.eid >= 2 {
            m.ignore += f64::from(k.gained).min(u.rank(2, 2)) * u.rank(2, 1);
        }
        if u.eid >= 4 {
            m.pen += u.rank(4, 0) + f64::from(k.ults).min(u.rank(4, 2)) * u.rank(4, 1);
        }
        if q.tag == "ult" {
            if u.eid >= 1 {
                m.dmg += u.rank(1, 0);
            }
            if u.eid >= 6 {
                m.pen += u.rank(6, 0);
            }
            m.final_mult += k.next - 1.;
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"cores":k.cores,"gained":k.gained,"ults":k.ults,"surge":k.surge,"overflow":k.overflow,
            "enhanced":k.enhanced,"tech":k.tech,"talent":k.talent,"crown":k.crown,"next":k.next})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.cores) * 0.12 + if k.enhanced { 0.8 } else { 0. }
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.cores | (u8::from(k.enhanced) << 7)
    }
}
