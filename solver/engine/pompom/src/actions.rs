use super::*;
use combat::Hit;

#[test]
fn fox_triggers_city_but_emanator_rider_is_not_an_attack() {
    for stage in ["pompom", "yabuli"] {
        let mut c = Config::new(&json!({"stage":stage})).unwrap();
        c.u[E].planar = 326;
        c.u[A].planar = 326;
        let mut s = Sim::new(&c, 1, false, false);
        // Sim::new already resolved opening attacks. Isolate a fresh
        // off-turn Emanator call from any opening Fox grant.
        s.city = Default::default();
        s.normal = NONE;
        s.emanator = E;
        s.emanator();
        assert_eq!(s.city.attack(E), 0.);
        assert_eq!(s.city.attack(A), 0.24);
        s.fox = 240.;
        s.fox();
        assert_eq!(s.city.attack(E), 0.24);
        s.end_turn(E, true);
        s.end_turn(E, false);
        assert_eq!(s.city.attack(E), 0.24);
        s.end_turn(E, false);
        assert_eq!(s.city.attack(E), 0.);
    }
}

impl Sim<'_> {
    pub(super) fn fox(&mut self) {
        self.fox -= 240.;
        self.fox_vuln = 3;
        self.tag("fox");
        if self.unit(E).planar == 326 {
            self.city.trigger(E, self.normal);
        }
        self.board_debuff(E, self.fox_vuln);
        let e = self.unit(E);
        let v = self.live();
        if !v.is_empty() {
            for &t in &v {
                self.hit(E, t, Hit::ordinary(e.skills.talent[0], 10.))
            }
            for &t in &v {
                if self.cb(E) > 0. {
                    self.hit(E, t, Hit::el(e.skills.talent[1], 0.))
                }
            }
            self.post(E, &v, false, true)
        }
        if e.e >= 1 {
            self.follow_on(Insert::E1)
        }
        self.gain(E, e.skills.talent[3]);
    }
    pub(super) fn e1(&mut self) {
        self.tag("e1");
        self.cones(E);
        let v = self.live();
        if !v.is_empty() {
            let pts = self.pl as f64;
            for &t in &v {
                self.hit(
                    E,
                    t,
                    Hit::el(self.unit(E).skills.elation[1], 20.).points(pts),
                )
            }
            self.post(E, &v, false, true)
        }
        self.gain(E, 5.);
        self.gain_cb(E, 15.);
    }
    pub(super) fn emanator(&mut self) {
        self.tag("emanator");
        if self.unit(A).planar == 326 {
            self.city.trigger(A, self.normal);
        }
        let v = self.live();
        let aha = self.unit(A);
        let cb = self.cb(A);
        for &t in &v {
            self.hit(A, t, Hit::el(aha.skills.skill[1], 10.).points(cb))
        }
        let k = self.emanator;
        if k != NONE && self.health[k] > 0. {
            for &t in &v {
                self.hit(k, t, Hit::el(aha.trace[0][0], 0.))
            }
        }
        self.skill_point(aha.trace[0][2] as i32);
        self.post(A, &v, false, true)
    }
    pub(super) fn instant(&mut self, owner: usize, fixed: i32) {
        let n = if fixed > 0 { fixed } else { self.pl };
        if fixed == 0 {
            self.pl = 0;
            self.instant_gauge = 10000.
        }
        self.tag("aha");
        // Skill04_01 dispels crowd control before the Elation Skills.
        if self.moc.is_some() {
            self.on_board(|t| t.on_aha());
            self.resolve();
        }
        self.instant_damage = Some(0.);
        self.yao_instant = owner == Y && self.unit(Y).e >= 4;
        if self.rec.is_some() {
            let tag = if fixed == 0 { "Natural" } else { "Fixed" };
            self.log(
                NAMES[NONE],
                &format!("{tag} · {n} PL"),
                if owner == NONE { "" } else { NAMES[owner] },
                false,
            );
        }
        for i in [P, Y, E, A] {
            self.cones(i);
            let u = self.unit(i);
            let v = self.live();
            let el = &u.skills.elation;
            match i {
                P => {
                    if u.lc == 23055 {
                        let c = &u.cone.values;
                        self.pearl_heal(c[4], 0., false);
                        self.fixed(P, c[1]);
                        if self.moc.is_some() {
                            self.board_debuff(P, c[2] as i32);
                        } else {
                            self.ink = [0; 5];
                            for &t in &v {
                                self.ink[t] = c[2] as i32
                            }
                        }
                    }
                    self.pearl_proc = ALL.map(|k| self.health[k] > 0.);
                    self.gain(P, 5.);
                }
                Y => {
                    self.woe = el[3] as i32;
                    self.board_debuff(Y, self.woe);
                    if !v.is_empty() {
                        let scale = if u.e >= 6 { 1. + u.rank[6][1] } else { 1. };
                        for &t in &v {
                            self.hit(Y, t, Hit::el(el[1] * scale, 20.).points(n as f64))
                        }
                        for bounce in 1..=el[4] as usize {
                            let t = self.roll(&v);
                            if self.tracing() {
                                self.detail(
                                    "bounces",
                                    json!({"index":bounce,"target":t,"name":self.add_name(t)}),
                                );
                            }
                            self.hit(
                                Y,
                                t,
                                Hit {
                                    bounce,
                                    limbo: true,
                                    ..Hit::el(el[5] * scale, 5.).points(n as f64)
                                },
                            )
                        }
                        self.post(Y, &v, false, true)
                    }
                    self.skill_point(1);
                    self.gain(Y, 5.);
                }
                E => {
                    let merry = if self.c.buff == Buff::Empire {
                        self.punchline(10);
                        0.20
                    } else {
                        0.
                    };
                    for &t in &v {
                        self.hit(
                            E,
                            t,
                            Hit {
                                merry,
                                ..Hit::el(el[1], 20.).points(n as f64)
                            },
                        )
                    }
                    self.gain(E, 5.);
                    if !v.is_empty() {
                        self.post(E, &v, false, true)
                    }
                    self.gain_cb(E, if u.e >= 1 { 15. } else { 5. });
                }
                A => {
                    for &t in &v {
                        self.hit(A, t, Hit::el(el[0], 10.).points(n as f64))
                    }
                    let total = self.instant_damage.unwrap_or(0.);
                    if total > 0. && !v.is_empty() {
                        let ratio = el[1] * if u.e >= 4 { 1. + u.rank[4][1] } else { 1. };
                        let mut left = self.live();
                        if left.is_empty() {
                            left = v.clone()
                        }
                        let amount = ratio * total / left.len() as f64;
                        self.instant_damage = Some(0.);
                        for t in left {
                            let before = self.before_hit_detail(t);
                            if self.moc.is_some() {
                                if !self.alive(t) {
                                    continue;
                                }
                                self.on_board(|turn| turn.before_hit(t, A, "true"));
                                self.tag("true");
                                self.board_damage(A, t, amount, 0., false, 0.);
                                self.tag("aha");
                            } else {
                                self.apply(t, amount, 0., A, false, false)
                            }
                            if let Some(before) = before {
                                self.finish_hit_detail(
                                    t,
                                    before,
                                    json!({"actor":A,"kind":"true","damage":amount,"coef":ratio}),
                                );
                                let target = self.packet_target(t);
                                self.rec.as_mut().unwrap().packets.push(json!([
                                    A, target, "true", ratio, false, amount, self.tough
                                ]));
                            }
                        }
                    }
                    if !v.is_empty() {
                        self.post(A, &v, false, true)
                    }
                    self.wish(1);
                }
                _ => unreachable!(),
            }
            self.resolve();
            self.log(NAMES[i], "Elation Skill", "", false);
        }
        self.yao_instant = false;
        self.instant_damage = None;
        if self.moc.is_some() {
            self.on_board(|t| t.after_aha());
        }
        for i in ALL {
            self.gain_cb(i, n as f64)
        }
        self.punchline(4);
        if fixed == 0 {
            if self.ascend > 0 && n > 0 {
                self.punchline((self.unit(A).faces[0] * n as f64) as i32)
            }
            self.threshold = false;
            if let Some(m) = &mut self.moc {
                m.crit_retry = false
            }
        }
        self.resolve();
        self.log(NAMES[NONE], "CB payout", "Team", false);
    }

    fn evanescia_ult(&mut self) {
        let u = self.unit(E);
        self.energy[E] = (self.energy[E] - 240.).max(0.);
        let mult = if self.ascend > 0 && self.boost {
            self.boost = false;
            1. + u.faces[0]
        } else {
            1.
        };
        let v = self.live();
        if !v.is_empty() {
            let n = 5 + match v.len() {
                1 => 4,
                2 => 2,
                _ => 1,
            };
            for &t in &v {
                self.hit(
                    E,
                    t,
                    Hit {
                        mult,
                        ult: true,
                        ..Hit::ordinary(u.skills.ult[0], 20.)
                    },
                )
            }
            self.gain(E, 5.);
            let held = self.cb(E);
            let pts = held.max(u.max_en);
            if let Some(r) = self.rec.as_mut() {
                r.extra["ultimate"] = json!({"held":held,"effective":pts.floor(),"party":self.party,"boost":mult,"bounces":n,"bank":self.overflow})
            }
            if held > 0. {
                for &t in &v {
                    self.hit(
                        E,
                        t,
                        Hit {
                            mult,
                            ..Hit::el(u.skills.talent[5], 0.).points(pts)
                        },
                    )
                }
            }
            for bounce in 1..=n {
                let t = self.roll(&v);
                if self.tracing() {
                    self.detail(
                        "bounces",
                        json!({"index":bounce,"target":t,"name":self.add_name(t)}),
                    );
                }
                self.hit(
                    E,
                    t,
                    Hit {
                        mult,
                        ult: true,
                        bounce,
                        limbo: true,
                        ..Hit::ordinary(u.skills.ult[2], 5.)
                    },
                );
                if held > 0. {
                    self.hit(
                        E,
                        t,
                        Hit {
                            mult,
                            bounce,
                            limbo: true,
                            ..Hit::el(u.skills.talent[7], 0.).points(pts)
                        },
                    )
                }
            }
            self.post(E, &v, false, true)
        }
        if self.overflow > 0. {
            let bank = std::mem::take(&mut self.overflow);
            if let Some(r) = self.rec.as_mut() {
                r.extra["refund"] = json!(bank)
            }
            self.energy_gain(E, 0., bank, false);
        }
        self.ult_count += 1;
        if u.e >= 6 && (self.ult_count - 1) % (u.rank[6][4] as usize) == 0 {
            self.fixed(E, u.rank[6][3])
        }
    }
    fn aha_ult(&mut self) {
        let u = self.unit(A);
        let x = &u.skills.ult;
        let cost = x[0] as i32;
        let overflow = (self.wish - cost).max(0);
        self.wish = 0;
        self.ascend = x[5] as i32;
        self.instant_gauge = (self.instant_gauge - 10000. * x[4]).max(0.);
        let v = self.live();
        let cb = self.cb(A);
        for &t in &v {
            self.hit(
                A,
                t,
                Hit {
                    ult: true,
                    ..Hit::el(x[1], 20.).points(cb)
                },
            )
        }
        if !v.is_empty() {
            for bounce in 1..=x[2] as usize {
                let t = self.roll(&v);
                if self.tracing() {
                    self.detail(
                        "bounces",
                        json!({"index":bounce,"target":t,"name":self.add_name(t)}),
                    );
                }
                self.hit(
                    A,
                    t,
                    Hit {
                        ult: true,
                        bounce,
                        limbo: true,
                        ..Hit::el(x[3], 5.).points(cb)
                    },
                );
            }
            self.post(A, &v, false, true)
        }
        self.heal_used = false;
        self.wish = self.wish.max((self.wish + overflow).min(cost));
        if u.e >= 6 && self.first_ult {
            self.first_ult = false;
            self.punchline(u.rank[6][1] as i32);
            self.instant_gauge = (self.instant_gauge - 10000. * u.rank[6][2]).max(0.);
        }
    }
    fn pearl_ult(&mut self, t: usize) {
        let u = self.unit(P);
        let x = &u.skills.ult;
        self.dreamlit_on_ally(P, t);
        self.energy[P] = 0.;
        if u.e >= 2 {
            for j in [E, Y, A] {
                if j != t {
                    self.advance(j, 10000. * x[5])
                }
            }
        }
        self.advance(t, 10000. * x[5]);
        self.gain_cb(P, x[2]);
        self.learn = x[0] as i32;
        self.archetype = t;
        self.firewall = t;
        self.gain(P, 5.);
        self.follow_on(Insert::Extra(t));
    }
    pub(super) fn ult(&mut self, i: usize, t: usize) {
        self.declined = 0;
        self.tag("ult");
        if let Some(b) = self.board() {
            let pl = b.pl_per_ult();
            self.on_board(|turn| turn.on_ultimate(i));
            self.punchline(pl);
        }
        let u = self.unit(i);
        if self.c.buff == Buff::Banana {
            self.punchline(10)
        }
        if i == self.c.fortune && (i == Y || t != i) {
            self.fortune = u.cone.values[3] as i32
        }
        if u.cavern == 110 {
            self.advance(i, 2500.)
        }
        if self.firewall == i {
            self.firewall = NONE;
            self.fixed(P, self.unit(P).trace[2][0])
        }
        match i {
            E => self.evanescia_ult(),
            Y => {
                self.energy[Y] = 0.;
                self.gain(Y, 5.);
                self.respen = [u.skills.ult[2] as i32; 4];
                self.punchline(5);
                self.follow_on(Insert::Instant(Y, if u.e >= 1 { 40 } else { 20 }));
                if self.ascend > 0 {
                    self.fixed(Y, u.faces[1]);
                    self.punchline(10)
                }
            }
            P => self.pearl_ult(t),
            A => self.aha_ult(),
            _ => unreachable!(),
        }
        self.resolve();
    }
}
