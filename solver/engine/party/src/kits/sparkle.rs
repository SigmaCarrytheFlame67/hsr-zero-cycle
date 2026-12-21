//! Sparkle (Novaflare 11306). Figment listens to both real SP and
//! virtual spends. The reserve refund happens after the turn's free Skill check.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Sparkle {
    reserve: i32,
    figment: i32,
    spent: i32,
    free: bool,
    speed: u8,
    aura: u8,
    dream: [u8; 4],
    cipher: [u8; 4],
    bonus: [f64; 4],
}
impl Sparkle {
    fn speed(s: &mut State, i: usize) {
        if s.eid(i) >= 1 {
            Self::get_mut(s, i).speed = s.duration(i, i, s.u(i).rank(1, 2));
        }
    }
    fn spread(s: &mut State, i: usize, chosen: Option<usize>) {
        let mut cd = s.crit_stats(i).1 + s.mods(Query::panel(i)).cd;
        if Self::get(s, i).dream[i] > 0 {
            cd -= Self::get(s, i).bonus[i];
        }
        let ratio = s.p(i, 2, 0) + if s.eid(i) >= 6 { s.u(i).rank(6, 0) } else { 0. };
        let bonus = ratio * cd + s.p(i, 2, 1);
        for j in SLOTS {
            if s.hp[j] <= 0. {
                continue;
            }
            if chosen == Some(j) || j != i && s.eid(i) >= 6 && Self::get(s, i).cipher[j] > 0 {
                let ttl = s.duration(i, j, s.p(i, 2, 2));
                let k = Self::get_mut(s, i);
                k.bonus[j] = bonus;
                k.dream[j] = ttl;
            }
        }
    }
}
impl Kit for Sparkle {
    fn setup(s: &mut State, i: usize) {
        s.sp_cap += s.p(i, 4, 2) as i32 + i32::from(s.eid(i) >= 4);
    }
    fn entry(s: &mut State, i: usize) {
        Self::speed(s, i);
        if s.cfg.tech[i] {
            s.spend(i, s.p(i, 7, 0) as i32, false);
            s.energy(i, s.p(i, 7, 1), 0.);
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 || Self::get(s, i).free {
            s.ally_skill(i, out);
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[1.], false, 20. + s.u(i).trace(101, 0));
            return;
        }
        if Self::get(s, i).free {
            Self::get_mut(s, i).free = false;
        } else {
            s.spend(i, -1, false);
        }
        let j = a.2 as usize;
        Self::speed(s, i);
        Self::spread(s, i, Some(j));
        if j != i {
            s.adv(j, 10000. * s.p(i, 2, 3));
        }
        s.energy(i, 30., 0.);
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        let amount = s.p(i, 3, 1) as i32 + i32::from(s.eid(i) >= 4);
        let used = s.spend(i, amount, false);
        let n = Self::get(s, i).reserve + (amount - used).max(0);
        Self::get_mut(s, i).reserve = n.min(s.p(i, 3, 4) as i32);
        for j in SLOTS {
            if s.hp[j] > 0. {
                Self::get_mut(s, i).cipher[j] = s.duration(i, j, s.p(i, 3, 3));
            }
        }
        if s.eid(i) >= 6 && Self::get(s, i).dream.iter().any(|&x| x > 0) {
            Self::spread(s, i, None);
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let j = q.actor;
        let k = Self::get(s, i);
        let cipher = k.cipher[j] > 0;
        let mut atk = s.u(i).trace(103, 0);
        m.vuln += k.figment as f64 * (s.p(i, 4, 1) + if cipher { s.p(i, 3, 2) } else { 0. });
        if k.dream[j] > 0 {
            m.cd += k.bonus[j];
            m.pen += s.u(i).trace(103, 1);
        }
        if s.eid(i) >= 1 {
            if cipher {
                atk += s.u(i).rank(1, 0);
            }
            if j == i && k.speed > 0 {
                m.spd += s.u(i).rank(1, 1);
            }
        }
        m.atk += atk;
        if s.eid(i) >= 2 {
            m.ignore += k.figment as f64 * s.u(i).rank(2, 0);
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Phase if Self::get(s, i).figment > 0 => s.aura(i, Debuff::Figment, true),
            Event::TurnStart { .. } => Self::get_mut(s, i).spent = 0,
            Event::Sp { actor, delta, .. } if *delta < 0 => {
                let cap = s.p(i, 4, 3) as i32;
                let ttl = s.duration(i, i, s.p(i, 4, 0));
                let k = Self::get_mut(s, i);
                k.spent -= *delta;
                k.figment = cap.min(k.figment - *delta);
                k.aura = ttl;
                s.aura(i, Debuff::Figment, true);
                if Self::get(s, i).dream[*actor] > 0 {
                    s.energy(i, s.u(i).trace(101, 1), 0.);
                }
            }
            Event::TurnEnd { .. } => {
                if Self::get(s, i).spent >= s.u(i).trace(102, 0) as i32 {
                    Self::get_mut(s, i).free = true;
                }
                Self::get_mut(s, i).spent = 0;
                let gap = Self::get(s, i).reserve.min((s.sp_cap - s.sp).max(0));
                if gap > 0 {
                    let used = s.spend(i, gap, false);
                    Self::get_mut(s, i).reserve -= used;
                }
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let k = Self::get_mut(s, i);
        k.dream[j] = k.dream[j].saturating_sub(1);
        k.cipher[j] = k.cipher[j].saturating_sub(1);
        if i != j {
            return;
        }
        k.speed = k.speed.saturating_sub(1);
        k.aura = k.aura.saturating_sub(1);
        if k.aura == 0 && k.figment > 0 {
            k.figment = 0;
            s.aura(i, Debuff::Figment, false);
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"reserve":k.reserve,"figment":k.figment,"spent":k.spent,"free":k.free,
               "speed":k.speed,"aura":k.aura,"dream":k.dream,"cipher":k.cipher,"bonus":k.bonus})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        k.figment as f64 * 0.25 + k.reserve as f64 * 0.055
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        SLOTS.fold(0, |m, j| m | (u8::from(k.dream[j] > 0) << j)) | ((k.figment as u8) << 4)
    }
}
