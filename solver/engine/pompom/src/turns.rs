use super::*;
use combat::Hit;

impl Sim<'_> {
    fn blast(&self, center: usize) -> Vec<usize> {
        if self.moc.is_some() {
            let formation = self.live();
            let k = formation
                .iter()
                .position(|&i| i == center)
                .expect("legal target");
            let mut targets = vec![center];
            if k > 0 {
                targets.push(formation[k - 1])
            }
            if k + 1 < formation.len() {
                targets.push(formation[k + 1])
            }
            return targets;
        }
        let middle = self.adds.len() / 2;
        let index = if center == 0 {
            middle
        } else if center <= middle {
            center - 1
        } else {
            center
        };
        let mut v = vec![center];
        for j in [index.wrapping_sub(1), index + 1] {
            if j > self.adds.len() {
                continue;
            }
            let id = if j == middle {
                0
            } else if j < middle {
                j + 1
            } else {
                j
            };
            if self.alive(id) {
                v.push(id)
            }
        }
        v
    }
    fn pearl_action(&mut self, kind: Kind, t: usize) {
        let u = self.unit(P);
        let s = u.skills;
        match kind {
            Skill => {
                self.gain_cb(P, s.skill[0]);
                self.pearl_heal(s.skill[1], s.skill[2], true);
                self.gain(P, 30.);
            }
            Basic => {
                self.gain(P, 20.);
                self.hit(P, t, Hit::ordinary(s.basic[0], 10.));
                self.post(P, &[t], false, false)
            }
            Eba => {
                let p = &s.eba;
                self.gain(P, 30.);
                let v = self.live();
                for &t in &v {
                    self.hit(P, t, Hit::ordinary(p[0], 30.))
                }
                if self.cb(P) > 0. {
                    for &t in &v {
                        self.hit(P, t, Hit::el(p[4], 0.))
                    }
                }
                if u.e >= 6 {
                    for &t in &v {
                        self.hit(
                            P,
                            t,
                            Hit {
                                borrow: self.archetype,
                                ..Hit::el(u.rank[6][1], 0.)
                            },
                        )
                    }
                }
                self.pearl_heal(p[1], p[3], true);
                for &t in &v {
                    self.hit(
                        P,
                        t,
                        Hit {
                            borrow: self.archetype,
                            ..Hit::el(s.ult[1], 0.)
                        },
                    )
                }
                self.post(P, &v, false, true);
                self.learn -= 1;
                if self.learn == 0 {
                    self.archetype = NONE
                }
            }
            _ => unreachable!(),
        }
    }
    fn turn(&mut self, m: Move) {
        let Move(kind, i, arg) = m;
        self.tag(kind.id());
        if kind == Skill && i == A {
            self.dreamlit_on_ally(A, arg as usize);
        }
        if kind == Skill && self.moc.is_some() {
            self.on_board(|t| t.on_skill(i));
        }
        let u = self.unit(i);
        let s = u.skills;
        let t = if arg <= -10 { (-10 - arg) as usize } else { 0 };
        self.skill_point(if kind == Skill { -1 } else { 1 });
        match i {
            A => {
                if kind == Basic {
                    self.hit(A, t, Hit::el(s.basic[0], 10.));
                    self.post(A, &[t], false, true);
                } else {
                    if u.lc == 23065 && self.echo_cd == 0 {
                        let x = &u.cone.values;
                        self.echo_cd = x[2] as i32 + 1;
                        self.punchline(x[1] as i32);
                        self.cone_ignore = x[3];
                    }
                    self.emanator = arg as usize;
                    if !self.q.abilities.contains(&Ability::Emanator) {
                        self.q.request(Ability::Emanator)
                    }
                }
                self.wish(1);
            }
            Y => {
                if kind == Skill {
                    self.zone = s.skill[0] as i32
                }
                self.gain(Y, 30.);
                self.punchline(3);
                if kind == Basic {
                    let v = self.blast(t);
                    for _ in 0..4 {
                        self.hit(Y, t, Hit::ordinary(s.basic[0] / 4., 2.5));
                        for &a in &v[1..] {
                            self.hit(Y, a, Hit::ordinary(s.basic[1] / 4., 1.25))
                        }
                    }
                    self.post(Y, &v, false, false)
                }
            }
            P => self.pearl_action(kind, t),
            E if kind == Skill => {
                self.gain(E, 30.);
                let v = self.blast(t);
                for ratio in [0.2, 0.2, 0.2, 0.4] {
                    self.hit(
                        E,
                        t,
                        Hit {
                            skill: true,
                            ..Hit::ordinary(s.skill[1] * ratio, 20. * ratio)
                        },
                    )
                }
                for &a in &v[1..] {
                    self.hit(
                        E,
                        a,
                        Hit {
                            skill: true,
                            ..Hit::ordinary(s.skill[2], 10.)
                        },
                    )
                }
                let cb = self.cb(E);
                if cb > 0. {
                    for &a in &v {
                        self.hit(E, a, Hit::el(s.talent[6], 0.).points(cb))
                    }
                }
                self.post(E, &v, true, cb > 0.);
                self.punchline(10);
            }
            E => {
                self.gain(E, 20.);
                self.hit(E, t, Hit::ordinary(s.basic[0], 10.));
                self.post(E, &[t], false, false)
            }
            _ => unreachable!(),
        }
        self.resolve();
    }

    pub(super) fn perform(&mut self, m: Move) {
        let Move(kind, i, _) = m;
        let extra = self.extra;
        if !extra {
            self.gauge[i] = 10000.;
            self.zero_at[i] = 0
        }
        self.active = NONE;
        self.extra = false;
        self.declined = 0;
        self.turn(m);
        if self.bliss[i] {
            self.bliss[i] = false;
            if kind == Skill {
                self.skill_point(1)
            } else {
                self.punchline(5);
                if self.hp > 0. {
                    self.apply(0, 0.02 * self.max_hp(), 0., i, false, false);
                    self.resolve()
                }
            }
        }
        self.end_turn(i, extra);
    }
}

#[cfg(test)]
mod dreamlit_tests {
    use super::*;

    #[test]
    fn emanator_skill_and_pearl_ultimate_are_independent() {
        for stage in ["pompom", "yabuli"] {
            let mut c = Config::new(&json!({"stage":stage})).unwrap();
            c.u[A].cavern = 133;
            c.u[P].cavern = 133;
            let mut s = Sim::new(&c, 1, false, false);
            s.layers[A] = vec![(10., 2)];
            s.layers[E].clear();
            s.turn(Move(Skill, A, E as i32));
            assert_eq!(s.dream.elation(E), 0.16);
            assert_eq!(s.dream.crit_damage(Y), 0.12);
            s.pearl_cb = 9.5;
            s.ult(P, E);
            assert!(s.cb(P) >= 10.);
            assert_eq!(s.dream.elation(E), 0.32);
            assert_eq!(s.dream.crit_damage(Y), 0.12);
            s.ult(P, E);
            assert_eq!(s.dream.elation(E), 0.32);
            assert_eq!(s.dream.crit_damage(Y), 0.24);
        }
    }
}
