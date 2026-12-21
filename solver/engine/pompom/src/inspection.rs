//! Read-only receipts for a requested trace. The beam never records details.
//! Events keep their original schema so replay and plan stay comparable.
use super::*;

pub(super) struct Before {
    hp: f64,
    tough: Option<f64>,
    target: &'static str,
}

impl Sim<'_> {
    pub(super) fn tracing(&self) -> bool {
        self.rec.as_ref().is_some_and(|r| r.trace)
    }

    pub(super) fn detail(&mut self, key: &str, row: Value) {
        let r = self.rec.as_mut().expect("traced execution");
        if !r.detail[key].is_array() {
            r.detail[key] = json!([]);
        }
        r.detail[key].as_array_mut().unwrap().push(row);
    }

    pub(super) fn record_clocks(&mut self) {
        if !self.tracing() {
            return;
        }
        let speed = ALL.map(|i| self.speed(i));
        let instant = [self.instant_gauge, self.instant_speed()];
        let formation = if let Some(board) = self.board() {
            board
                .live_targets()
                .iter()
                .map(|&t| {
                    let e = &board.enemies()[t];
                    json!({"id":t,"name":e.data.name,"hp":e.hp,"toughness":e.toughness,
                    "locked":e.locked,"gauge":e.gauge})
                })
                .collect::<Vec<_>>()
        } else {
            let mut enemies = vec![
                json!({"id":0,"name":BOSS,"hp":self.hp,"toughness":self.tough,
                "gauge":self.boss_gauge,"locked":self.duty || self.adds.iter().any(|a|a.field && !a.dead)}),
            ];
            for (i, a) in self.adds.iter().enumerate() {
                if !a.dead {
                    enemies.push(json!({"id":i+1,"name":self.add_name(i+1),"hp":a.hp,
                        "field":a.field,"gauge":a.gauge,"exposed":a.exposed}));
                }
            }
            enemies
        };
        let detail = &mut self.rec.as_mut().unwrap().detail;
        detail["gauge"] = json!(self.gauge);
        detail["speed"] = json!(speed);
        detail["instant"] = json!(instant);
        detail["formation"] = Value::Array(formation);
    }

    pub(super) fn blocked(&mut self, actor: usize, t: usize, h: combat::Hit) {
        if self.tracing() {
            self.detail(
                "immune",
                json!({"actor":actor,"target":t,"name":self.add_name(t),
                "bounce":h.bounce,"elation":h.elation}),
            );
        }
    }

    pub(super) fn before_hit_detail(&self, t: usize) -> Option<Before> {
        if !self.tracing() {
            return None;
        }
        let (hp, tough) = if let Some(board) = self.board() {
            let enemy = &board.enemies()[t];
            (enemy.hp, Some(enemy.toughness))
        } else if t == 0 {
            (self.hp, Some(self.tough))
        } else {
            // Daybreaks are protected by their Field rather than a Toughness bar.
            (self.adds[t - 1].hp, None)
        };
        Some(Before {
            hp,
            tough,
            target: self.add_name(t),
        })
    }

    pub(super) fn finish_hit_detail(&mut self, t: usize, before: Before, mut hit: Value) {
        hit["target"] = json!(t);
        hit["name"] = json!(before.target);
        hit["hp_before"] = json!(before.hp);
        if let Some(v) = before.tough {
            hit["tough_before"] = json!(v);
        }
        if let Some(board) = self.board() {
            // The board separates absorption, shatter, break and capped HP loss.
            // Subtracting raw HP across a phase transition would be misleading.
            if let Some(row) = self.rec.as_ref().unwrap().extra["hits"]
                .as_array()
                .and_then(|a| a.last())
            {
                for key in [
                    "loss",
                    "barrier_loss",
                    "break_damage",
                    "broke",
                    "killed",
                    "instant_credit",
                ] {
                    hit[key] = row[key].clone();
                }
            }
            hit["tough_after"] = json!(board.enemies()[t].toughness);
        } else {
            let hp = if t == 0 { self.hp } else { self.adds[t - 1].hp };
            hit["loss"] = json!((before.hp - hp).max(0.));
            hit["killed"] = json!(before.hp > 0. && hp <= 0. && (t == 0 || self.adds[t - 1].dead));
            if t == 0 {
                hit["tough_after"] = json!(self.tough);
                hit["broke"] = json!(before.tough.unwrap_or_default() > 0. && self.tough <= 1e-6);
            }
        }
        self.detail("hits", hit);
    }
}
