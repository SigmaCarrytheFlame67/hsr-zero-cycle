//! Dan Heng • Permansor Terrae. Souldragon keeps a separate 165 SPD
//! clock and the current Bondmate owns its combat event. Reassigning the
//! bond preserves the clock and all unused Ultimate charges.
use super::*;

#[derive(Clone, Default)]
pub(crate) struct Permansor {
    bond: Option<usize>,
    enhanced: u16,
    source_atk: f64,
    shield: [u8; 4],
    pool: [f64; 4],
    underlying: [f64; 4],
    penetration: [u8; 4],
    redoubt: [u8; 4],
    redoubt_dmg: [f64; 4],
}

impl Permansor {
    fn dragon(i: usize) -> SummonId {
        SummonId {
            owner: i,
            name: "Souldragon",
        }
    }
    fn panel(s: &State, i: usize) -> f64 {
        s.u(i).atk + s.stage_atk_bonus() + if i == 0 { s.cfg.lushaka } else { 0. }
    }
    fn atk(s: &State, i: usize) -> f64 {
        let m = s.mods(Query::panel(i));
        Self::panel(s, i) + s.u(i).base_atk * m.atk + m.flat_atk
    }
    fn refresh(s: &mut State, i: usize) {
        let mut value = Self::atk(s, i);
        let k = Self::get(s, i);
        if k.bond == Some(i) {
            // Self-targeting can only share the unconverted attack once.
            value -= k.source_atk * s.u(i).trace(101, 0);
        }
        Self::get_mut(s, i).source_atk = value;
    }
    fn grant(s: &mut State, i: usize, j: usize, amount: f64, turns: f64) {
        // Knight of Purity Palace and Self-Enshrouded Recluse increase
        // outgoing shields, including the stack cap and weakest-ally rider.
        let ratio = match s.u(i).cavern {
            103 => 1.2,
            128 => 1.22,
            _ => 1.,
        };
        let cap = (s.p(i, 2, 0) * Self::atk(s, i) + s.p(i, 2, 1)) * s.p(i, 2, 3) * ratio;
        let shown = s.shield[j];
        let turns = s.duration(i, j, turns);
        let k = Self::get_mut(s, i);
        if shown > k.pool[j] {
            k.underlying[j] = shown;
        }
        k.pool[j] = cap.min(shown.min(k.pool[j]) + amount * ratio);
        k.shield[j] = turns;
        s.shield[j] = shown.max(k.pool[j]);
    }
    fn skill(s: &mut State, i: usize, target: usize, opening: bool) {
        if !opening {
            s.spend(i, -1, false);
        }
        Self::get_mut(s, i).bond = Some(target);
        s.summon(Self::dragon(i), s.p(i, 4, 4));
        if s.eid(i) >= 6 {
            s.aura(i, Debuff::Souldragon, true);
        }
        let amount = s.p(i, 2, 0) * Self::atk(s, i) + s.p(i, 2, 1);
        for j in SLOTS {
            if s.hp[j] > 0. {
                Self::grant(s, i, j, amount, s.p(i, 2, 2));
            }
        }
        s.energy(i, 30., 0.);
    }
    fn redoubt(s: &mut State, i: usize) {
        // Ability23051 samples summon ownership before the Ultimate.
        // A later Skill may move Souldragon without moving Redoubt.
        let cone = s.u(i).cone;
        if cone.redoubt_turns == 0. {
            return;
        }
        for j in SLOTS {
            if s.hp[j] <= 0. {
                continue;
            }
            let owns = Self::get(s, i).bond == Some(j)
                || s.summons
                    .iter()
                    .any(|x| x.id.owner == j && x.id != Self::dragon(i));
            let turns = s.duration(i, j, cone.redoubt_turns);
            let k = Self::get_mut(s, i);
            k.redoubt[j] = turns;
            k.redoubt_dmg[j] = cone.redoubt_dmg + if owns { cone.redoubt_summon } else { 0. };
        }
        let atk = Self::atk(s, i);
        for j in SLOTS {
            if s.hp[j] > 0. {
                s.heal(i, j, atk * cone.redoubt_heal);
            }
        }
        if let Some(j) = SLOTS
            .filter(|&j| s.hp[j] > 0.)
            .min_by(|&a, &b| s.hp[a].total_cmp(&s.hp[b]))
        {
            s.heal(i, j, atk * cone.redoubt_extra);
        }
    }
    fn dismiss(s: &mut State, i: usize) {
        s.dismiss(Self::dragon(i));
        Self::get_mut(s, i).bond = None;
        for row in &mut s.debuffs {
            row[Debuff::Souldragon as usize] = 0;
        }
    }
}

impl Kit for Permansor {
    fn setup(s: &mut State, i: usize) {
        Self::get_mut(s, i).source_atk = Self::panel(s, i);
    }
    fn entry(s: &mut State, i: usize) {
        s.adv(i, 10000. * s.u(i).trace(102, 0));
        Self::refresh(s, i);
        if s.cfg.tech[i] {
            let starter = s.cfg.starter;
            // Technique inserts a free ControlSkill02 on the party leader.
            if s.u(i).cavern == 121 {
                s.gear_event(&Event::BeforeAction(Act::new("skill", i, starter as i32)));
            }
            Self::skill(s, i, starter, true);
            s.actor_event(i, "Technique", starter as i32, false);
        }
    }
    fn after_entry(s: &mut State, i: usize) {
        if s.eid(i) >= 6 && Self::get(s, i).bond.is_some() {
            s.aura(i, Debuff::Souldragon, true);
        }
    }
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            s.ally_skill(i, out);
        }
    }
    fn act(s: &mut State, i: usize, a: Act) {
        if a.0 == "skill" {
            Self::skill(s, i, a.2 as usize, false);
        } else {
            s.basic(i, a.2, &[0.3, 0.7], false, 20.);
        }
    }
    fn ult(s: &mut State, i: usize, _arg: i32) {
        s.pay_ult(i);
        let bond = Self::get(s, i).bond;
        if s.eid(i) >= 1 {
            s.spend(i, s.u(i).rank(1, 0) as i32, false);
            if let Some(j) = bond {
                Self::get_mut(s, i).penetration[j] = s.duration(i, j, s.u(i).rank(1, 2));
            }
        }
        let charges = s.p(i, 3, 2) + if s.eid(i) >= 2 { s.u(i).rank(2, 0) } else { 0. };
        Self::get_mut(s, i).enhanced += charges as u16;
        if s.eid(i) >= 2 {
            s.advance_summon(Self::dragon(i), 1.);
        }
        let targets = s.live();
        for &t in &targets {
            s.hit(i, t, Hit::new("ult", s.p(i, 3, 0), 20.));
        }
        if let Some(j) = bond.filter(|_| s.eid(i) >= 6) {
            for &t in &targets {
                s.hit(j, t, Hit::new("additional", s.u(i).rank(6, 1), 0.));
            }
        }
        let amount = s.p(i, 3, 3) * Self::atk(s, i) + s.p(i, 3, 4);
        for j in SLOTS {
            if s.hp[j] > 0. {
                Self::grant(s, i, j, amount, s.p(i, 3, 5));
            }
        }
        s.finish(i, &targets, "ult", false);
    }
    fn summon_turn(s: &mut State, i: usize, _key: &str) {
        let Some(bond) = Self::get(s, i)
            .bond
            .filter(|&j| s.hp[i] > 0. && s.hp[j] > 0.)
        else {
            Self::dismiss(s, i);
            return;
        };
        let enhanced = Self::get(s, i).enhanced > 0;
        if enhanced {
            Self::get_mut(s, i).enhanced -= 1;
        }
        let mult = if enhanced && s.eid(i) >= 2 {
            s.u(i).rank(2, 2)
        } else {
            1.
        };
        for j in SLOTS {
            if s.hp[j] > 0. {
                s.moc_cleanse(j);
            }
        }
        let atk = Self::atk(s, i);
        let power = mult * (s.p(i, 4, 0) * atk + s.p(i, 4, 1));
        for j in SLOTS {
            if s.hp[j] > 0. {
                Self::grant(s, i, j, power, s.p(i, 4, 2));
            }
        }
        let weak = SLOTS
            .filter(|&j| s.hp[j] > 0.)
            .min_by(|&a, &b| s.shield[a].total_cmp(&s.shield[b]))
            .unwrap();
        let extra = s.u(i).trace(103, 1) * atk + s.u(i).trace(103, 2);
        Self::grant(s, i, weak, mult * extra, s.u(i).trace(103, 3));
        if enhanced {
            let targets = s.live();
            // The four Physical packets form a single follow-up attack.
            for _ in 0..4 {
                for &t in &targets {
                    s.hit(
                        i,
                        t,
                        Hit {
                            is_summon: true,
                            ..Hit::new("fua", s.p(i, 3, 1) / 4., 5.)
                        },
                    );
                }
            }
            let factor = if s.eid(i) >= 2 { s.u(i).rank(2, 1) } else { 1. };
            for &t in &targets {
                s.hit(bond, t, Hit::new("additional", s.p(i, 3, 7) * factor, 0.));
            }
            // Python's max picks the first living enemy on equal HP.
            if let Some(t) = s
                .live()
                .into_iter()
                .min_by(|&a, &b| s.enemy_hp(b).total_cmp(&s.enemy_hp(a)))
            {
                s.hit(
                    bond,
                    t,
                    Hit::new("additional", s.u(i).trace(103, 0) * factor, 0.),
                );
            }
            s.finish_attack(i, &targets, "fua", false, true);
        }
        if s.events.is_some() {
            let label = s.u(bond).name.clone();
            s.event(
                "Souldragon",
                if enhanced {
                    "Shield and follow-up"
                } else {
                    "Shield"
                },
                &label,
                false,
            );
        }
    }
    fn observe(s: &mut State, i: usize, e: &mut Event<'_>) {
        match e {
            Event::BeforeUltimate(a) if a.slot() == i => Self::redoubt(s, i),
            Event::Phase => Self::after_entry(s, i),
            Event::BeforeAction(_)
            | Event::AfterAction(_)
            | Event::Attacked { .. }
            | Event::TurnStart { .. } => {
                if Self::get(s, i)
                    .bond
                    .is_some_and(|j| s.hp[i] <= 0. || s.hp[j] <= 0.)
                {
                    Self::dismiss(s, i);
                }
                Self::refresh(s, i);
            }
            Event::BeforeDamage { actor, damage, .. } => {
                let j = *actor;
                let k = Self::get_mut(s, i);
                if k.pool[j] > 0. {
                    k.pool[j] = (k.pool[j] - **damage).max(0.);
                    k.underlying[j] = (k.underlying[j] - **damage).max(0.);
                }
            }
            Event::Attack {
                actor,
                is_summon: false,
                ..
            } if Self::get(s, i).bond == Some(*actor) => {
                s.energy(i, s.u(i).trace(102, 1), 0.);
                s.advance_summon(Self::dragon(i), s.u(i).trace(102, 2));
            }
            _ => {}
        }
    }
    fn tick(s: &mut State, i: usize, j: usize) {
        let visible = s.shield[j];
        let k = Self::get_mut(s, i);
        k.penetration[j] = k.penetration[j].saturating_sub(1);
        k.redoubt[j] = k.redoubt[j].saturating_sub(1);
        if k.redoubt[j] == 0 {
            k.redoubt_dmg[j] = 0.;
        }
        if k.shield[j] > 0 {
            k.shield[j] -= 1;
            if k.shield[j] == 0 {
                let amount = if visible <= k.pool[j] + 1e-8 {
                    visible.min(k.underlying[j])
                } else {
                    visible
                };
                k.pool[j] = 0.;
                k.underlying[j] = 0.;
                s.shield[j] = amount;
            }
        }
    }
    fn stats(s: &State, i: usize, q: Query, m: &mut Mods) {
        let j = q.actor;
        let k = Self::get(s, i);
        let u = s.u(i);
        if k.penetration[j] > 0 {
            m.pen += u.rank(1, 1);
        }
        if k.bond.is_some() && u.eid >= 6 {
            m.vuln += u.rank(6, 0);
        }
        if k.bond == Some(j) {
            m.flat_atk += k.source_atk * u.trace(101, 0);
            if u.eid >= 4 {
                m.dr += u.rank(4, 0);
            }
            if u.eid >= 6 {
                m.ignore += u.rank(6, 2);
            }
        }
        if u.cavern == 128 && k.pool[j] > 0. && s.shield[j] > 0. {
            m.cd += 0.15;
        }
        m.dmg += k.redoubt_dmg[j];
        if i == j && u.cone.concert > 0. {
            m.dmg += u.cone.concert
                * SLOTS
                    .filter(|&slot| s.hp[slot] > 0. && s.shield[slot] > 0.)
                    .count() as f64;
        }
    }
    fn counters(s: &State, i: usize) -> Value {
        let k = Self::get(s, i);
        let dragon = s
            .summons
            .iter()
            .find(|x| x.id == Self::dragon(i))
            .map(|x| [x.spd, x.gauge]);
        json!({"bond":k.bond,"enhanced":k.enhanced,"dragon":dragon,"source_atk":k.source_atk,
            "shield":s.shield,"pool":k.pool,"underlying":k.underlying,"turns":k.shield,
            "penetration":k.penetration,"redoubt":k.redoubt,"redoubt_dmg":k.redoubt_dmg})
    }
    fn score(s: &State, i: usize) -> f64 {
        let k = Self::get(s, i);
        f64::from(k.enhanced.min(4)) * 0.14 + if k.bond.is_some() { 0.15 } else { 0. }
    }
    fn focus(s: &State, i: usize) -> u8 {
        let k = Self::get(s, i);
        k.bond.map_or(0, |j| 1 + j as u8) | ((k.enhanced.min(15) as u8) << 3)
    }
}
