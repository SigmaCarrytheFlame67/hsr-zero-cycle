//! Acheron uses the resource panel for Slashed Dream. Ordinary Energy,
//! including kill rewards, is ignored. Dream, Crimson Knot and the reserve
//! each have their own spending and transfer rules.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Acheron {
    knots: [u8; 32],
    reserve: u8,
    thunder: u8,
    turns: u8,
    abyss: f64,
    in_ult: bool,
    refill_after: bool,
    proc_target: Option<usize>,
    proc_new: bool,
    rain: [Option<usize>; 3],
}
impl Acheron {
    fn elect(s: &mut State, choices: &[usize]) -> Option<usize> {
        match choices.len() {
            0 => None,
            1 => Some(choices[0]),
            _ => Some(s.rng.choice(choices)),
        }
    }
    fn living(s: &State) -> Vec<usize> {
        s.live().into_iter().filter(|&t| s.living(t)).collect()
    }
    fn best(s: &mut State, i: usize) -> Option<usize> {
        let mut pool = Self::living(s);
        let score = |t: usize| (Self::get(s, i).knots[t], s.is_boss(t), s.debuff_count(t));
        let best = pool.iter().map(|&t| score(t)).max()?;
        pool.retain(|&t| score(t) == best);
        Self::elect(s, &pool)
    }
    fn dream(s: &mut State, i: usize, target: Option<usize>, n: u8) -> u8 {
        if n == 0 || Self::get(s, i).in_ult {
            return 0;
        }
        let cap = s.p(i, 4, 0) as u8;
        let used = n.min(cap.saturating_sub(s.energy[i] as u8));
        s.energy[i] += f64::from(used);
        let bank = s.u(i).trace(101, 1) as u8;
        let k = Self::get_mut(s, i);
        k.reserve = (k.reserve + n - used).min(bank);
        if let Some(t) = target {
            k.knots[t] += used;
        }
        used
    }
    fn transfer(s: &mut State, i: usize) {
        let mut lost = 0;
        for (t, n) in Self::get(s, i).knots.into_iter().enumerate() {
            if n > 0 && !s.alive(t) {
                lost += n;
                Self::get_mut(s, i).knots[t] = 0;
            }
        }
        if lost > 0 {
            if let Some(t) = Self::best(s, i) {
                Self::get_mut(s, i).knots[t] += lost;
            }
        }
    }
    fn vulnerability(s: &mut State, i: usize) {
        if s.eid(i) < 4 {
            return;
        }
        for t in s.live() {
            if !s.has(t, Debuff::ShrinedFire) {
                s.debuff(i, t, Debuff::ShrinedFire, 999, f64::INFINITY);
            }
        }
    }
    fn debuff(s: &mut State, i: usize, t: usize) {
        let k = Self::get(s, i);
        if k.in_ult {
            return;
        }
        if let Some(old) = k.proc_target {
            // One stack per attack. A later debuff can move that stack
            // to a target with a larger pre-existing Knot count.
            if k.proc_new && t != old && k.knots[old] > 0 && k.knots[t] >= k.knots[old] {
                let k = Self::get_mut(s, i);
                k.knots[old] -= 1;
                k.knots[t] += 1;
                k.proc_target = Some(t);
            }
        } else {
            Self::get_mut(s, i).proc_target = Some(t);
            Self::get_mut(s, i).proc_new = Self::dream(s, i, Some(t), 1) > 0;
        }
    }
    fn reset_proc(s: &mut State, i: usize) {
        let k = Self::get_mut(s, i);
        k.proc_target = None;
        k.proc_new = false;
    }
    // Python's decimal encoding is canonical for IDs 0–9. Late MoC
    // summons use stable IDs up to 31 and need an unambiguous wider code.
    fn pack(a: usize, b: usize, c: usize) -> i32 {
        if a < 10 && b < 10 && c < 10 {
            -1000 - (a * 100 + b * 10 + c) as i32
        } else {
            -1_000_000 - (a * 1024 + b * 32 + c) as i32
        }
    }
    pub(super) fn aims(arg: i32) -> [Option<usize>; 3] {
        if arg > -1000 {
            return [Some((-10 - arg) as usize), None, None];
        }
        let (offset, base) = if arg <= -1_000_000 {
            (-1_000_000, 32)
        } else {
            (-1000, 10)
        };
        let d = (offset - arg) as usize;
        [
            Some(d / (base * base)),
            Some(d / base % base),
            Some(d % base),
        ]
    }
    pub(super) fn rain(s: &State, i: usize) -> [Option<usize>; 3] {
        Self::get(s, i).rain
    }
}
impl Kit for Acheron {
    fn setup(s: &mut State, i: usize) {
        s.energy[i] = 0.;
        let others = SLOTS
            .filter(|&j| j != i && s.u(j).path == "Nihility")
            .count();
        Self::get_mut(s, i).abyss = if others == 0 {
            1.
        } else {
            s.u(i).trace(102, usize::from(others >= 2 || s.eid(i) >= 2))
        };
    }
    fn accepts_energy() -> bool {
        false
    }
    fn refill(s: &mut State, i: usize) {
        if Self::get(s, i).in_ult {
            Self::get_mut(s, i).refill_after = true;
        } else {
            let target = Self::best(s, i);
            Self::dream(s, i, target, (s.p(i, 4, 0) - s.energy[i]) as u8);
        }
    }
    fn entry(s: &mut State, i: usize) {
        Self::vulnerability(s, i);
        let target = Self::elect(s, &Self::living(s));
        Self::dream(s, i, target, s.u(i).trace(101, 0) as u8);
        if s.entry_attack(i) {
            Self::get_mut(s, i).reserve =
                (Self::get(s, i).reserve + s.p(i, 7, 1) as u8).min(s.u(i).trace(101, 1) as u8);
            s.aoe(i, Hit::new("tech", s.p(i, 7, 0), 20.));
            s.actor_event(i, "Technique", -1, false);
        }
    }
    fn after_entry(s: &mut State, i: usize) {
        Self::vulnerability(s, i);
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "basic" {
            s.basic(i, a.2, &[1.], false, 0.);
        } else {
            s.spend(i, -1, false);
            Self::dream(s, i, s.target(a.2), s.p(i, 2, 2) as u8);
            let targets = s.split_blast(i, a.2, s.p(i, 2, 0), s.p(i, 2, 1), &[0.1, 0.1, 0.1, 0.7]);
            s.finish(i, &targets, "skill", true);
        }
    }
    fn ult_targets(s: &State, _i: usize) -> Vec<i32> {
        let live = s.live();
        if !s.cfg.all_targets || live.len() <= 1 {
            return s.t_codes();
        }
        let mut triples = Vec::with_capacity(live.len().pow(3));
        for &a in &live {
            for &b in &live {
                for &c in &live {
                    triples.push(Self::pack(a, b, c));
                }
            }
        }
        triples
    }
    fn ult(s: &mut State, i: usize, arg: i32) {
        s.energy[i] = 0.;
        let k = Self::get_mut(s, i);
        k.in_ult = true;
        k.refill_after = false;
        k.rain = [None; 3];
        let targets = s.live();
        let parts: [&[f64]; 3] = [&[0.5, 0.5], &[0.3, 0.3, 0.4], &[1.]];
        for (j, aim) in Self::aims(arg).into_iter().enumerate() {
            let Some(t) = aim.filter(|&t| s.alive(t)).or_else(|| Self::best(s, i)) else {
                break;
            };
            Self::get_mut(s, i).rain[j] = Some(t);
            let n = Self::get(s, i).knots[t].min(3);
            if n > 0 {
                Self::get_mut(s, i).thunder =
                    (Self::get(s, i).thunder + 1).min(s.u(i).trace(103, 1) as u8);
                Self::get_mut(s, i).turns = s.duration(i, i, s.u(i).trace(103, 2));
            }
            for &part in parts[j] {
                s.hit(i, t, Hit::new("ult", s.p(i, 3, 0) * part, 5. * part));
            }
            if n > 0 {
                Self::get_mut(s, i).knots[t] -= n;
                s.split_aoe(
                    i,
                    Hit::new("ult", s.p(i, 3, 1) * (1. + f64::from(n)), 5.),
                    &[1.],
                );
            }
            Self::transfer(s, i);
        }
        s.split_aoe(i, Hit::new("ult", s.p(i, 3, 2), 5.), &[0.1, 0.9]);
        for _ in 0..s.u(i).trace(103, 3) as usize {
            let live = Self::living(s);
            if live.is_empty() {
                break;
            }
            let t = s.rng.choice(&live);
            s.hit(i, t, Hit::new("ult", s.u(i).trace(103, 4), 0.));
        }
        Self::get_mut(s, i).knots.fill(0);
        s.finish(i, &targets, "ult", false);
        Self::get_mut(s, i).in_ult = false;
        if std::mem::take(&mut Self::get_mut(s, i).refill_after) {
            Self::refill(s, i);
        }
        let reserve = std::mem::take(&mut Self::get_mut(s, i).reserve);
        if reserve > 0 {
            let target = Self::elect(s, &Self::living(s));
            Self::dream(s, i, target, reserve);
        }
    }
    fn observe(s: &mut State, i: usize, event: &mut Event<'_>) {
        match event {
            Event::Debuff { target, key, .. } if *key != Debuff::ShrinedFire => {
                Self::debuff(s, i, *target)
            }
            Event::BeforeAction(_)
            | Event::Attack { .. }
            | Event::EnemyTurn { .. }
            | Event::TurnStart { .. }
            | Event::TurnEnd { .. } => {
                Self::reset_proc(s, i);
                if matches!(event,Event::TurnStart{actor,extra:false} if *actor==i) && s.eid(i) >= 2
                {
                    let target = Self::best(s, i);
                    Self::dream(s, i, target, 1);
                }
            }
            Event::Kill { .. } if !Self::get(s, i).in_ult => Self::transfer(s, i),
            Event::Phase => {
                if s.moc.is_none() {
                    let k = Self::get_mut(s, i);
                    let sum = k.knots.iter().sum();
                    k.knots.fill(0);
                    k.knots[KING] = sum;
                } else if s.moc_wave_start() {
                    // Wave IDs restart. Transfer the carried Dream count to
                    // one living enemy rather than reusing stale slot IDs.
                    Self::get_mut(s, i).knots.fill(0);
                    if s.energy[i] > 0. {
                        if let Some(t) = Self::best(s, i) {
                            Self::get_mut(s, i).knots[t] = s.energy[i] as u8;
                        }
                    }
                } else {
                    Self::transfer(s, i);
                }
                Self::vulnerability(s, i);
                Self::reset_proc(s, i);
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        if i == j {
            let k = Self::get_mut(s, i);
            k.turns = k.turns.saturating_sub(1);
            if k.turns == 0 {
                k.thunder = 0;
            }
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let k = Self::get(s, i);
        let ult =
            q.tag == "ult" || (q.actor == i && s.eid(i) >= 6 && matches!(q.tag, "basic" | "skill"));
        if s.eid(i) >= 4 && ult {
            m.vuln += s.u(i).rank(4, 0);
        }
        if q.actor != i {
            return;
        }
        if s.eid(i) > 0 && q.target.is_some_and(|t| k.in_ult || s.debuff_count(t) > 0) {
            m.crit += s.u(i).rank(1, 0);
        }
        if matches!(q.tag, "basic" | "skill" | "ult") {
            m.final_mult += k.abyss - 1.;
        }
        if ult {
            m.is_ult = true;
            if k.in_ult {
                m.pen += s.p(i, 4, 1);
            }
            if s.eid(i) >= 6 {
                m.pen += s.u(i).rank(6, 0);
            }
        }
        if ult || q.tag == "tech" {
            m.ignore_weakness = true;
        }
        m.dmg += f64::from(k.thunder) * s.u(i).trace(103, 0);
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        json!({"knots":&k.knots[..s.enemy_count().clamp(5,32)],"reserve":k.reserve,"thunder":k.thunder,
          "turns":k.turns,"abyss":k.abyss,"in_ult":k.in_ult,"new":k.proc_new,
          "target":k.proc_target.map(code),"done":k.proc_target.is_some()})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.reserve) * 0.19 + f64::from(k.thunder) * 0.10
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.reserve | (k.thunder << 2) | ((s.energy[i] as u8) << 4)
    }
}
