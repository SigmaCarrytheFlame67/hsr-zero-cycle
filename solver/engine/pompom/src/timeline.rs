use super::*;

impl Sim<'_> {
    fn can_ult(&self, i: usize) -> bool {
        if self.extra || !self.ready(i) || !self.can_act(i) {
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
                    if self.health[j] > 0. && self.can_act(j) {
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
            let limit = if self.moc.is_some() {
                opts.len()
            } else if i == E {
                2
            } else {
                5
            };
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
        if self.rec.is_some() && arg <= -10 && self.moc.is_some() {
            let id = (-10 - arg) as usize;
            let live = self.live();
            let duplicates = live.iter().filter(|&&j| self.add_name(j) == target).count();
            let position = live.iter().position(|&j| j == id).unwrap() + 1;
            let extra = &mut self.rec.as_mut().unwrap().extra;
            extra["target_id"] = json!(id);
            if duplicates > 1 {
                extra["target"] =
                    json!(format!("{target} ({position} of {} from left)", live.len()));
            }
        }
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
        if let Some(r) = self.rec.as_mut() {
            r.window = format!("After {}’s {}", NAMES[i], kind.label())
        }
        self.finish();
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
        if let Some(r) = self.rec.as_mut() {
            r.window = format!("After {name}")
        }
        self.finish();
    }

    // Resolve same-AV work in the simulator's committed order. A newly
    // started extra turn owns its input before an ability can preempt it.
    pub(super) fn settle(&mut self) {
        while !self.done && !self.cleared && !self.wiped {
            self.observe_planars();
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
                // Opening techniques and granted Elation Skills resolve as
                // one sequence before the first player Ultimate window.
                if self.moc.is_some() {
                    self.opening = 0;
                    if let Some(r) = self.rec.as_mut() {
                        r.window = "After entry techniques".into()
                    }
                    continue;
                }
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
            self.dream.expire();
            if self.echo != NONE {
                self.expire_echo();
                continue;
            }
            self.tick();
        }
    }

    fn tick(&mut self) {
        // Match each encounter's existing clock policy for simultaneous
        // arrivals. The game does not publish the native tiebreak rule.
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
            let order = if self.gauge[i] <= 1e-9 {
                self.zero_at[i]
            } else {
                0
            };
            let priority = if self.moc.is_some() && order > 0 {
                u32::MAX - order
            } else {
                order
            };
            consider(self.gauge[i] / speed[i], priority, i)
        }
        let event = self.board().and_then(|b| b.next_event());
        if self.moc.is_some() {
            if let Some(clock) = event {
                consider(clock.dt, 0, 5)
            }
            consider(self.instant_gauge / instant, 0, 4);
        } else {
            consider(self.instant_gauge / instant, 0, 4);
            consider(self.boss_gauge / BOSS_SPD, 0, 5);
            for (k, a) in self.adds.iter().enumerate() {
                if !a.dead {
                    consider(a.gauge / 158., 0, 6 + k)
                }
            }
        }
        if self.moc.is_some() {
            if self.av + dt >= 150. - 1e-8 {
                self.done = true;
                self.av = 150.;
                return;
            }
            self.board_advance(dt);
        } else if self.av + dt > self.c.max_av {
            self.done = true;
            return;
        }
        self.av += dt;
        for i in ALL {
            self.gauge[i] = (self.gauge[i] - dt * speed[i]).max(0.)
        }
        self.instant_gauge = (self.instant_gauge - dt * instant).max(0.);
        if self.moc.is_none() {
            self.boss_gauge = (self.boss_gauge - dt * BOSS_SPD).max(0.);
            for a in &mut self.adds {
                if !a.dead {
                    a.gauge = (a.gauge - dt * 158.).max(0.)
                }
            }
        }
        self.declined = 0;
        if actor < 4 {
            self.active = actor;
            self.extra = false;
            self.start_turn(actor, false);
            if !self.wiped && !self.can_act(actor) {
                self.active = NONE;
                self.gauge[actor] = 10000.;
                self.end_turn(actor, false);
                self.log(NAMES[actor], "Turn skipped", "", false);
                if let Some(r) = self.rec.as_mut() {
                    r.window = format!("After {}’s skipped turn", NAMES[actor]);
                }
                self.finish();
                return;
            }
            if let Some(r) = self.rec.as_mut() {
                r.window = format!("Start of {}’s turn", NAMES[actor])
            }
            self.log(NAMES[actor], "Turn starts", "", false);
        } else {
            if actor == 4 {
                self.instant(NONE, 0)
            } else if let Some(clock) = event {
                self.board_clock(clock)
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
        self.record_clocks();
        let cb = ALL.map(|k| self.cb(k));
        let encounter = self.board().map(|b| {
            (
                b.wave(),
                b.phase(),
                b.enemy_hp(),
                b.barrier(),
                b.remaining(),
            )
        });
        let r = self.rec.as_mut().unwrap();
        let mut event = json!({"wave":self.phase,"av":self.av,"actor":actor,"action":action,
            "target":target,"input":input,"sp":self.sp,"pl":self.pl,"hp":self.hp,"tough":self.tough,
            "energy":self.energy,"wish":self.wish,"cb":cb,"fox":self.fox,"party":self.party,
            "boost":self.boost,"overflow":self.overflow,"pommy":self.pommy,"stacks":self.stacks,
            "damage":self.damage-r.before});
        if let Some((wave, phase, hp, barrier, remaining)) = encounter {
            event["wave"] = json!(wave);
            event["phase"] = json!(phase);
            event["points"] = json!(self.pl);
            event["enemy_hp"] = json!(hp);
            event["hp"] = json!(hp);
            event["health"] = json!(self.health);
            event["barrier"] = json!(barrier);
            event["remaining"] = json!(remaining);
            let obj = event.as_object_mut().unwrap();
            obj.remove("pommy");
            obj.remove("stacks");
            let notes = std::mem::take(&mut self.moc.as_mut().unwrap().notes);
            if !notes.is_empty() {
                event["stage_notes"] = json!(notes);
            }
        }
        if input || action == "Pass" {
            event["decision"] = json!(r.next_input);
            event["cue"] = json!(r.window);
        }
        if let Some(x) = std::mem::take(&mut r.extra).as_object() {
            event.as_object_mut().unwrap().extend(x.clone())
        }
        r.before = self.damage;
        if r.trace {
            r.details.push(std::mem::take(&mut r.detail));
        }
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
        let mut s = json!({
            "phase":self.phase,"av":self.av,"hp":self.hp,"tough":self.tough,"debt":self.debt,"stacks":self.stacks,"sp":self.sp,
            "pl":self.pl,"energy":self.energy,"wish":self.wish,"cb":ALL.map(|k|self.cb(k)),"party":self.party,"boost":self.boost,
            "fox":self.fox,"bank":self.overflow,"ascend":self.ascend,"gauge":self.gauge,"instant":self.instant_gauge,
            "pommy":self.pommy,"health":self.health,"adds":adds,"damage":self.damage,
            "legal":self.legal().into_iter().map(Move::value).collect::<Vec<_>>()
        });
        if let Some(b) = self.board() {
            let m = self.moc.as_ref().unwrap();
            let obj = s.as_object_mut().unwrap();
            for k in ["pommy", "stacks", "adds", "debt"] {
                obj.remove(k);
            }
            s["wave"] = json!(b.wave());
            s["barrier"] = json!(b.barrier());
            s["remaining"] = json!(b.remaining());
            s["enemies"]=Value::Array(b.enemies().iter().enumerate().map(|(i,e)|
                json!({"id":i,"name":e.data.name,"hp":e.hp,"tough":e.toughness,"locked":e.locked,
                "debt":m.debt(i),"gauge":e.gauge,"foe_id":e.data.id})).collect());
        }
        self.rec.as_mut().unwrap().states.push(s)
    }
}
