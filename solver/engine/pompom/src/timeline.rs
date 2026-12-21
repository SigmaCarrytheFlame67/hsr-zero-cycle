use super::*;

impl Sim<'_> {
    fn can_ult(&self, i: usize) -> bool {
        if self.extra || !self.ready(i) {
            return false;
        }
        if !self.q.after.is_empty() {
            return self.q.eligible & (1 << i) != 0
                && !self
                    .q
                    .actions
                    .iter()
                    .any(|a| matches!(a,Insert::Buffered(Move(_,j,_)) if *j==i));
        }
        self.q.actions.is_empty() && self.q.abilities.is_empty() && self.declined & (1 << i) == 0
    }
    fn any_ult(&self) -> bool {
        ALL.into_iter().any(|i| self.can_ult(i))
    }
    fn target(&self, i: usize, arg: i32) -> &'static str {
        if arg <= -10 {
            self.add_name((-10 - arg) as usize)
        } else if arg >= 0 && arg as usize != i {
            NAMES[arg as usize]
        } else {
            ""
        }
    }
    pub(super) fn legal(&self) -> Vec<Move> {
        if self.done || self.wiped || self.cleared {
            return vec![];
        }
        let mut v = Vec::with_capacity(10);
        for i in ALL {
            if !self.can_ult(i) {
                continue;
            }
            if i == P {
                for j in [E, Y, A] {
                    if self.health[j] > 0. {
                        v.push(Move(Ult, P, j as i32))
                    }
                }
            } else {
                v.push(Move(Ult, i, i as i32))
            }
        }
        if !v.is_empty() {
            v.push(PASS);
            return v;
        }
        let i = self.active;
        if i == NONE {
            return v;
        }
        let opts = self.live();
        if self.sp > 0 {
            match i {
                E => v.extend(opts.iter().map(|&t| Move(Skill, i, -10 - t as i32))),
                Y => v.push(Move(Skill, i, -1)),
                A => {
                    for j in [E, Y, P] {
                        if self.health[j] > 0. {
                            v.push(Move(Skill, i, j as i32))
                        }
                    }
                }
                _ => (),
            }
        }
        if i == P && self.learn > 0 {
            v.push(Move(Eba, i, -1))
        } else {
            // Keep the reference search order for the common targets.
            let limit = if i == E { 2 } else { 5 };
            v.extend(
                opts.iter()
                    .take(limit)
                    .map(|&t| Move(Basic, i, -10 - t as i32)),
            )
        }
        if i == P && self.sp > 0 {
            v.push(Move(Skill, i, -1))
        }
        v
    }

    pub(super) fn step(&mut self, m: Move) {
        let Move(kind, i, arg) = m;
        if let Some(r) = self.rec.as_mut() {
            r.next_input += 1
        }
        if kind == Wait {
            self.log("Player", "Pass", "", false);
            if !self.q.after.is_empty() {
                self.q.close()
            } else {
                for k in ALL {
                    if self.can_ult(k) {
                        self.declined |= 1 << k
                    }
                }
            }
            return;
        }
        let target = self.target(i, arg);
        if kind == Ult && !self.q.after.is_empty() {
            self.q.actions.push_back(Insert::Buffered(m));
            self.q.eligible &= !(1 << i);
            self.log(NAMES[i], "Queue Ultimate", target, true);
            return;
        }
        if kind == Ult {
            self.ult(i, arg as usize)
        } else {
            self.perform(m)
        }
        self.log(NAMES[i], kind.label(), target, true);
        self.finish();
        if let Some(r) = self.rec.as_mut() {
            r.window = format!("After {}’s {}", NAMES[i], kind.label())
        }
    }

    fn inserted(&mut self, insert: Insert) {
        self.declined = 0;
        match insert {
            Insert::Technique => {
                self.zone = self.unit(Y).skills.skill[0] as i32;
                self.punchline(3);
                self.gain(Y, 30.);
                self.log(NAMES[Y], "Technique · Skill", "", false);
            }
            Insert::Instant(i, n) => self.instant(i, n),
            Insert::E1 => {
                self.e1();
                self.log(NAMES[E], "E1 Elation Skill", "", false)
            }
            Insert::Pommy => self.pommy(),
            Insert::Buffered(Move(_, i, arg)) => {
                self.ult(i, arg as usize);
                self.log(NAMES[i], "Ultimate resolves", self.target(i, arg), false)
            }
            Insert::Extra(i) => {
                if self.active != NONE {
                    self.suspended.push((self.active, self.extra))
                }
                self.active = i;
                self.extra = true;
                self.start_turn(i, true);
                self.log(NAMES[P], "Extra turn", NAMES[i], false);
                if let Some(r) = self.rec.as_mut() {
                    r.window = "Pearl’s extra turn".into()
                }
                return;
            }
        }
        if let Some(r) = self.rec.as_mut() {
            r.window = format!("After {}", insert.label())
        }
        self.finish();
    }

    fn ability(&mut self, x: Ability) {
        self.declined = 0;
        let name = match x {
            Ability::Crit => {
                let t = &self.unit(A).skills.talent;
                self.threshold = true;
                self.wish(t[2] as i32);
                self.aha_cd = [t[9] as i32; 4];
                self.log(NAMES[A], "CRIT DMG boost", "Team", false);
                "Aha’s CRIT DMG boost"
            }
            Ability::Field(t) => {
                self.field(t);
                "field removal"
            }
            Ability::Fox => {
                self.fox();
                self.log(NAMES[E], "Master Fox", "", false);
                "Master Fox"
            }
            Ability::Emanator => {
                self.emanator();
                self.log(NAMES[A], "Emanator follow-up", NAMES[self.emanator], false);
                "Emanator follow-up"
            }
        };
        self.finish();
        if let Some(r) = self.rec.as_mut() {
            r.window = format!("After {name}")
        }
    }

    // Resolve same-AV work in the simulator's committed order. A newly
    // started extra turn owns its input before an ability can preempt it.
    pub(super) fn settle(&mut self) {
        while !self.done && !self.cleared && !self.wiped {
            if self.extra {
                return;
            }
            if let Some(&pending) = self.q.after.first() {
                if self.opening == 0 && self.any_ult() {
                    if let Some(r) = self.rec.as_mut() {
                        r.window = format!("Before {}", pending.label())
                    }
                    return;
                }
                self.q.close()
            }
            if !self.q.abilities.is_empty() {
                let a = self.q.abilities.remove(0);
                self.ability(a);
                continue;
            }
            if let Some(a) = self.q.actions.pop_front() {
                self.inserted(a);
                continue;
            }
            if self.opening != 0 {
                self.opening();
                self.finish();
                self.declined = 0;
                if let Some(r) = self.rec.as_mut() {
                    r.window = "After the boss opening".into()
                }
                continue;
            }
            if self.active == NONE {
                if let Some((i, extra)) = self.suspended.pop() {
                    self.active = i;
                    self.extra = extra;
                    if let Some(r) = self.rec.as_mut() {
                        r.window = format!("Resume {}’s turn", NAMES[i])
                    }
                }
            }
            if self.any_ult() || self.active != NONE {
                return;
            }
            self.expire_dream();
            if self.echo != NONE {
                self.expire_echo();
                continue;
            }
            self.tick();
        }
    }

    fn tick(&mut self) {
        // At a zero gauge the most recent advance wins the tie. Equal
        // natural arrivals keep lineup, Instant, boss, add ordering.
        let speed = ALL.map(|i| self.speed(i));
        let instant = self.instant_speed();
        let (mut dt, mut tie, mut actor) = (f64::INFINITY, 0u32, 0usize);
        let mut consider = |d: f64, t: u32, i: usize| {
            if d < dt || d == dt && t > tie {
                dt = d;
                tie = t;
                actor = i
            }
        };
        for i in ALL {
            consider(
                self.gauge[i] / speed[i],
                if self.gauge[i] <= 1e-9 {
                    self.zero_at[i]
                } else {
                    0
                },
                i,
            )
        }
        consider(self.instant_gauge / instant, 0, 4);
        consider(self.boss_gauge / BOSS_SPD, 0, 5);
        for (k, a) in self.adds.iter().enumerate() {
            if !a.dead {
                consider(a.gauge / 158., 0, 6 + k)
            }
        }
        if self.av + dt > self.c.max_av {
            self.done = true;
            return;
        }
        self.av += dt;
        for i in ALL {
            self.gauge[i] = (self.gauge[i] - dt * speed[i]).max(0.)
        }
        self.instant_gauge = (self.instant_gauge - dt * instant).max(0.);
        self.boss_gauge = (self.boss_gauge - dt * BOSS_SPD).max(0.);
        for a in &mut self.adds {
            if !a.dead {
                a.gauge = (a.gauge - dt * 158.).max(0.)
            }
        }
        self.declined = 0;
        if actor < 4 {
            self.active = actor;
            self.extra = false;
            self.start_turn(actor, false);
            if let Some(r) = self.rec.as_mut() {
                r.window = format!("Start of {}’s turn", NAMES[actor])
            }
            self.log(NAMES[actor], "Turn starts", "", false);
        } else {
            if actor == 4 {
                self.instant(NONE, 0)
            } else {
                self.enemy_action(actor - 5)
            }
            if let Some(r) = self.rec.as_mut() {
                r.window = if actor == 4 {
                    "After natural Aha Instant"
                } else {
                    "After an enemy action"
                }
                .into()
            }
            self.finish()
        }
    }

    pub(super) fn log(&mut self, actor: &str, action: &str, target: &str, input: bool) {
        if self.rec.is_none() {
            return;
        }
        let cb = ALL.map(|k| self.cb(k));
        let r = self.rec.as_mut().unwrap();
        let mut event = json!({"wave":self.phase,"av":self.av,"actor":actor,"action":action,
            "target":target,"input":input,"sp":self.sp,"pl":self.pl,"hp":self.hp,"tough":self.tough,
            "energy":self.energy,"wish":self.wish,"cb":cb,"fox":self.fox,"party":self.party,
            "boost":self.boost,"overflow":self.overflow,"pommy":self.pommy,"stacks":self.stacks,
            "damage":self.damage-r.before});
        if input || action == "Pass" {
            event["decision"] = json!(r.next_input);
            event["cue"] = json!(r.window);
        }
        if let Some(x) = std::mem::take(&mut r.extra).as_object() {
            event.as_object_mut().unwrap().extend(x.clone())
        }
        r.before = self.damage;
        r.events.push(event);
    }
    pub(super) fn snapshot(&mut self) {
        if !self.rec.as_ref().is_some_and(|r| r.trace) {
            return;
        }
        let adds: Vec<_> = self
            .adds
            .iter()
            .map(|a| json!([a.hp, a.tally, a.dead, a.field, a.debt, a.suppressed]))
            .collect();
        let s = json!({
            "phase":self.phase,"av":self.av,"hp":self.hp,"tough":self.tough,"debt":self.debt,"stacks":self.stacks,"sp":self.sp,
            "pl":self.pl,"energy":self.energy,"wish":self.wish,"cb":ALL.map(|k|self.cb(k)),"party":self.party,"boost":self.boost,
            "fox":self.fox,"bank":self.overflow,"ascend":self.ascend,"gauge":self.gauge,"instant":self.instant_gauge,
            "pommy":self.pommy,"health":self.health,"adds":adds,"damage":self.damage,
            "legal":self.legal().into_iter().map(Move::value).collect::<Vec<_>>()
        });
        self.rec.as_mut().unwrap().states.push(s)
    }
}
