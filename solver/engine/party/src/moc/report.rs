use super::*;

impl State {
    pub(crate) fn tracing(&self) -> bool {
        self.events.is_some() && self.cfg.moc.is_some_and(|m| m.trace)
    }
    pub(crate) fn log_energy(&mut self, i: usize, base: f64, fixed: f64, gain: f64) {
        if self.tracing() {
            self.moc
                .as_mut()
                .unwrap()
                .gains
                .push(json!([i, base, fixed, gain]));
        }
    }
    pub(crate) fn moc_progress(&self) -> f64 {
        let b = self.board().unwrap();
        if b.wave() == 1 {
            let mut progress = 0.;
            let mut total = 0.;
            for (i, e) in b.enemies().iter().enumerate() {
                let weight = if i < 2 { 1. } else { 0.2 };
                progress += weight * (1. - e.hp / e.data.hp);
                if e.data.toughness > 0. {
                    progress += weight * 0.08 * (1. - e.toughness / e.data.toughness);
                }
                total += weight;
            }
            return 100. * progress / total.max(1.);
        }
        let budget = self.cfg.moc.unwrap().boss_budget;
        let main = 100. * (1. - b.remaining() / budget);
        let adds: f64 = b
            .enemies()
            .iter()
            .skip(1)
            .map(|e| 1. - e.hp / e.data.hp)
            .sum();
        let toughness = self.enemy_max_toughness(0);
        let spent = if toughness > 0. {
            1. - self.enemy_toughness(0) / toughness
        } else {
            0.
        };
        120. + main + 4. * spent + 1.5 * adds
    }
    pub(crate) fn moc_select(&mut self, t: usize) {
        let b = self.board().unwrap();
        let Some(e) = b.enemies().get(t) else {
            return;
        };
        let name = e.data.name;
        let live = b.live_targets();
        let Some(pos) = live.iter().position(|&j| j == t) else {
            return;
        };
        let label = if live
            .iter()
            .filter(|&&j| b.enemies()[j].data.name == name)
            .count()
            > 1
        {
            format!("{name} ({})", pos + 1)
        } else {
            name.to_owned()
        };
        self.moc.as_mut().unwrap().selected = Some((t, label));
    }
    pub(crate) fn moc_label(&self, t: usize) -> String {
        let Some(b) = self.board() else {
            return String::new();
        };
        let Some(e) = b.enemies().get(t) else {
            return String::new();
        };
        let name = e.data.name;
        if b.enemies().iter().filter(|e| e.data.name == name).count() > 1 {
            format!("{name} #{}", t + 1)
        } else {
            name.to_owned()
        }
    }
    fn board_snapshot(&self, e: &mut Value) {
        let Some(b) = self.board() else {
            return;
        };
        e["wave"] = json!(b.wave());
        e["phase"] = json!(b.phase());
        e["hp"] = json!(b.enemy_hp());
        e["enemy_hp"] = json!(b.enemy_hp());
        e["remaining"] = json!(b.remaining());
        e["barrier"] = json!(b.barrier());
        e["toughness"] = json!(b.enemies()[0].toughness);
        if self.cfg.moc.unwrap().trace {
            e["formation"]=json!(b.live_targets().iter().map(|&id|{
                let f=&b.enemies()[id];
                json!({"id":id,"name":f.data.name,"hp":f.hp,"toughness":f.toughness,"gauge":f.gauge})
            }).collect::<Vec<_>>());
        }
    }
    // An enemy action can trigger e.g. Mana Burst while the enemy board
    // is loaned to the scheduler. Complete only that part of the snapshot
    // once the callback returns. Preserve the original player resources.
    pub(super) fn finish_event_snapshots(&mut self, start: usize) {
        if self.events.as_ref().is_none_or(|rows| rows.len() == start) {
            return;
        }
        let mut rows = self.events.take().unwrap();
        for e in &mut rows[start..] {
            self.board_snapshot(e);
        }
        self.events = Some(rows);
    }
    pub(crate) fn moc_event(&mut self, e: &mut Value) {
        self.board_snapshot(e);
        let cfg = self.cfg.moc.unwrap();
        let m = self.moc.as_mut().unwrap();
        e.as_object_mut().unwrap().remove("pommy");
        if e["input"] == true {
            if let Some((id, label)) = m.selected.take() {
                e["target_id"] = json!(id);
                e["target"] = json!(label);
            }
        }
        if m.absorbed > 0. {
            e["barrier_damage"] = json!(std::mem::take(&mut m.absorbed));
        }
        if !m.notes.is_empty() {
            e["stage_notes"] = json!(std::mem::take(&mut m.notes));
        }
        if cfg.trace {
            if !m.hits.is_empty() {
                e["hits"] = Value::Array(std::mem::take(&mut m.hits));
            }
            if !m.gains.is_empty() {
                e["stage_energy"] = Value::Array(std::mem::take(&mut m.gains));
            }
            e["gauge"] = json!(self.gauge);
            e["speed"] = json!(self.spd);
            e["instant"] = json!([m.instant_gauge, cfg.aha_speed]);
        }
    }
    pub(crate) fn moc_result(
        &self,
        op: &str,
        seed: u64,
        path: &[(String, i32, i32)],
        used: usize,
        expanded: usize,
        verification: Value,
    ) -> Value {
        let b = self.board().unwrap();
        let cfg = self.cfg.moc.unwrap();
        let m = self.moc.as_ref().unwrap();
        let status = if self.cleared {
            "clear"
        } else if self.halted && !m.stop.is_empty() {
            "unsupported"
        } else if op == "replay" {
            "stopped"
        } else {
            "incomplete"
        };
        let reason = if self.cleared {
            "Both waves cleared before 150 AV apiece.".into()
        } else if self.wiped {
            "An ally was defeated.".into()
        } else if self.timed_out {
            format!("Wave {} reached the 150 AV limit.", b.wave())
        } else if !m.stop.is_empty() {
            m.stop.clone()
        } else if self.halted {
            "The automatic action limit was reached.".into()
        } else if op == "replay" {
            if let Some((kind, i, _)) = path.get(used) {
                format!(
                    "Input {} ({kind}, slot {}) unavailable.",
                    used + 1,
                    i64::from(*i) + 1
                )
            } else {
                format!("Input {} is missing.", used + 1)
            }
        } else {
            "Showing the best progress found within the search budget.".into()
        };
        let waves = match self.phase_change {
            Some(first) => vec![first, self.av],
            None => vec![self.av],
        };
        let mut notes = vec![
            "Experimental party. Each wave has a separate 150 AV deadline.",
            if b.pl_per_ult() > 0 {
                "Memory Turbulence grants 5 Punchline per Ultimate."
            } else {
                "Memory Turbulence grants 50% Basic ATK DMG."
            },
        ];
        if self.cfg.actors.iter().any(|u| u.panel_only) {
            notes.push("At least one equipped Light Cone contributes only panel and base stats.");
        }
        if self.find(Role::Pela).is_some() {
            notes.push("Pela’s enemy buff removal is not simulated.");
        }
        let mut out = json!({"status":status,"reason":reason,"seed":seed,"av":self.av,
            "encounter":encounter_for_party(cfg.slug),"wave":b.wave(),"waves":waves,"phase":b.phase(),
            "hp":b.enemy_hp(),"enemy_hp":b.enemy_hp(),"barrier":b.barrier(),"remaining":b.remaining(),
            "max_hp":self.enemy_max_hp(0),"toughness":b.enemies()[0].toughness,
            "targets":self.targets,"path":path,"executed":used,"used":used,
            "expanded":expanded,"events":self.events,"verification":verification,"notes":notes});
        if let Some(i) = self.cfg.dimension {
            out["active_dim_slot"] = json!(i);
        }
        if cfg.slug == "swarm-nightmare" {
            out["nemesis"] = json!(cfg.nemesis.unwrap_or(0));
        }
        out
    }
}
