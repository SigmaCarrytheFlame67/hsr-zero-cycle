//! Interest opens Gilgamesh's Skill permanently. Permission queues
//! one joint follow-up. Each participant owns their attack packets.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Gilgamesh {
    interest: u32,
    gained: u32,
    tally: u8,
    golden: u8,
    spent: u8,
    burden: u8,
    ack: u8,
    piqued: bool,
    pending: bool,
    joint: bool,
}
impl Gilgamesh {
    fn interest(s: &mut State, i: usize, count: f64) {
        let threshold = s.p(i, 4, 1);
        let k = Self::get_mut(s, i);
        k.interest += count as u32;
        k.gained += count as u32;
        if f64::from(k.interest) >= threshold {
            k.piqued = true;
        }
    }
}
impl Kit for Gilgamesh {
    fn entry(s: &mut State, i: usize) {
        if s.eid(i) >= 2 {
            Self::interest(s, i, s.u(i).rank(2, 0));
        }
        if s.zone_tech(i) {
            Self::interest(s, i, s.p(i, 7, 2));
            s.aoe(i, Hit::new("tech", s.p(i, 7, 1), 0.));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        if Self::get(s, i).piqued {
            s.options(i, "skill", out);
        } else {
            out.push(Act::new("basic", i, s.t_codes()[0]));
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[0.3, 0.3, 0.4], false, 20.);
            return;
        }
        if s.eid(i) >= 1 {
            s.energy(i, 0., s.u(i).rank(1, 1));
        }
        Self::get_mut(s, i).ack = s.duration(i, i, s.p(i, 2, 5));
        let center = s.p(i, 2, 0) + if s.eid(i) >= 2 { s.u(i).rank(2, 2) } else { 0. };
        let side = s.p(i, 2, 1) + if s.eid(i) >= 2 { s.u(i).rank(2, 3) } else { 0. };
        let targets = s.split_blast(i, a.2, center, side, &[0.1, 0.1, 0.2, 0.2, 0.4]);
        s.energy(i, 30., 0.);
        s.finish(i, &targets, "skill", false);
        Self::get_mut(s, i).interest = 0;
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        Self::interest(
            s,
            i,
            s.u(i).trace(101, 2) + if s.eid(i) >= 2 { s.u(i).rank(2, 1) } else { 0. },
        );
        let k = Self::get_mut(s, i);
        k.spent = std::mem::take(&mut k.golden);
        let bounce = s.p(i, 3, 1) + if s.eid(i) >= 6 { s.u(i).rank(6, 0) } else { 0. };
        s.ult_bounces(i, bounce, 2.);
        Self::get_mut(s, i).spent = 0;
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            // MoC discards unplayed inserts on wave change. Keep the
            // accumulated tally, but let the next attack request Permission.
            Event::Phase if s.moc_wave_start() => Self::get_mut(s, i).pending = false,
            Event::BeforeUltimate(a) if a.slot() != i => {
                Self::get_mut(s, i).burden = s.duration(i, i, s.p(i, 4, 0));
                if s.eid(i) >= 6 {
                    Self::get_mut(s, i).golden =
                        (Self::get(s, i).golden + 1).min(s.u(i).rank(6, 2) as u8);
                }
                Self::interest(s, i, s.u(i).trace(101, 0));
                // Special gauges grant Interest but spend no normal Energy.
                if s.role(a.slot()).accepts_energy() {
                    s.energy(i, 0., s.u(i).trace(101, 1) * s.u(a.slot()).energy_cap);
                }
            }
            Event::BeforeAction(a) if a.slot() != i && a.0 != "end" => Self::interest(s, i, 1.),
            Event::Attack { actor, tag, .. } if !Self::get(s, i).joint => {
                if *actor != i && matches!(*tag, "fua" | "summon") {
                    Self::interest(s, i, 1.);
                }
                if let Some(j) = s.find(Role::Saber) {
                    let cap = s.p(i, 5, 4) as u8;
                    let k = Self::get_mut(s, i);
                    if (*actor == i || *actor == j) && *tag != "tech" {
                        k.tally = (k.tally + 1).min(cap);
                    }
                    if k.tally >= cap && !k.pending {
                        k.pending = true;
                        s.q.request(Act::new("permission", i, -1));
                    }
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i == j {
            let k = Self::get_mut(s, i);
            k.burden = k.burden.saturating_sub(1);
            k.ack = k.ack.saturating_sub(1);
        }
    }
    fn resolve(s: &mut State, i: usize, key: &str, _arg: i32) {
        debug_assert_eq!(key, "permission");
        Self::get_mut(s, i).pending = false;
        let Some(j) = s.find(Role::Saber) else { return };
        if !s.live().iter().any(|&t| s.living(t)) {
            return;
        }
        Self::get_mut(s, i).joint = true;
        s.aoe(j, Hit::new("fua", s.p(i, 5, 1), 0.));
        s.actor_event(j, "Permission", -1, false);
        let targets = s.split_aoe(i, Hit::new("fua", s.p(i, 5, 0), 20.), &[0.2, 0.2, 0.2, 0.4]);
        s.energy(i, 10., 0.);
        s.finish(i, &targets, "fua", false);
        Self::interest(s, i, s.p(i, 5, 2));
        Self::get_mut(s, i).tally = 0;
        s.energy(j, 0., s.p(i, 5, 3));
        Saber::get_mut(s, j).next = s.p(i, 5, 5);
        Self::get_mut(s, i).joint = false;
        s.actor_event(i, "Permission", -1, false);
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        let u = s.u(i);
        let excess = (s.u(q.actor).energy_cap - u.trace(103, 2)).max(0.);
        let extra = u.trace(103, 4).min(excess * u.trace(103, 3));
        m.atk += u.trace(103, 0) + extra;
        m.cd += u.trace(103, 1) + extra;
        if u.eid >= 6 {
            m.pen += u.rank(6, 1);
        }
        if k.ack > 0 && (q.actor == i || u.eid >= 1) {
            m.ignore += s.p(i, 2, 4);
        }
        if q.actor == i {
            m.spd += f64::from(k.interest) * s.p(i, 4, 3);
            m.cd += f64::from(k.gained).min(u.trace(102, 1)) * u.trace(102, 0);
            if u.eid > 0 && k.ack > 0 {
                m.atk += u.rank(1, 0);
            }
            if u.eid >= 4 {
                m.energy_regen += u.rank(4, 0);
            }
            if q.tag == "ult" {
                if k.burden > 0 {
                    m.dmg += s.p(i, 4, 2);
                }
                if u.eid >= 6 {
                    m.cd += f64::from(k.spent) * u.rank(6, 3);
                }
            }
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"interest":k.interest,"gained":k.gained,"tally":k.tally,"golden":k.golden,"spent":k.spent,
            "burden":k.burden,"ack":k.ack,"piqued":k.piqued,"pending":k.pending,"joint":k.joint})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.tally) * 0.17 + if k.piqued { 0.4 } else { 0. }
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        (k.interest.min(15) as u8) | (k.tally << 4)
    }
}
