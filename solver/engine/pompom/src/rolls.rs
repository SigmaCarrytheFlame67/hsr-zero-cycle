//! Single-roll analysis for Evanescia. Observe the unmodified winning path
//! once. For each possible replacement, replay from entry with exactly one
//! intervention. The ordinary draw always advances the Python-compatible RNG.
//! A different kill, break or prompt may change every draw downstream.
use super::*;
use serde::Deserialize;

#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Change {
    id: usize,
    // Reject a stale request if this decision is no longer the one expected.
    bounce: bool,
    original: usize,
    choice: usize,
}

#[derive(Clone, Default)]
pub(super) struct Tracker {
    count: usize,
    change: Option<Change>,
    applied: bool,
    rows: Vec<Row>,
}

#[derive(Clone)]
struct Row {
    event: usize,
    packet: usize,
    victim: usize,
    name: &'static str,
    rate: Option<f64>,
    original: usize,
    options: Vec<(usize, &'static str)>,
}

impl Tracker {
    pub(super) fn replace(change: Change) -> Self {
        Self {
            change: Some(change),
            ..Self::default()
        }
    }
    fn select(&mut self, original: usize, bounce: bool, options: &[usize]) -> usize {
        let id = self.count;
        self.count += 1;
        if let Some(c) = self.change {
            if c.id == id
                && c.bounce == bounce
                && c.original == original
                && original != c.choice
                && options.contains(&c.choice)
            {
                self.applied = true;
                return c.choice;
            }
        }
        original
    }
}

impl Sim<'_> {
    fn roll_location(&self, group: &str) -> (usize, usize) {
        let rec = self.rec.as_ref().expect("Tracked replay");
        let n = rec.detail[group].as_array().map_or(0, Vec::len);
        (rec.events.len(), n)
    }
    pub(super) fn record_crit(&mut self, victim: usize, rate: f64, crit: bool) -> bool {
        let original = usize::from(crit);
        if self.rolls.as_ref().unwrap().change.is_none() {
            let (event, packet) = self.roll_location("hits");
            let name = self.add_name(victim);
            let options = vec![(1 - original, if crit { "No CRIT" } else { "CRIT" })];
            self.rolls.as_mut().unwrap().rows.push(Row {
                event,
                packet,
                victim,
                name,
                rate: Some(rate),
                original,
                options,
            });
        }
        self.rolls
            .as_mut()
            .unwrap()
            .select(original, false, &[0, 1])
            == 1
    }
    pub(super) fn record_bounce(&mut self, original: usize, pool: &[usize]) -> usize {
        if self.rolls.as_ref().unwrap().change.is_none() {
            let (event, packet) = self.roll_location("bounces");
            let name = self.add_name(original);
            let options = pool
                .iter()
                .copied()
                .filter(|&i| i != original)
                .map(|i| (i, self.add_name(i)))
                .collect();
            self.rolls.as_mut().unwrap().rows.push(Row {
                event,
                packet,
                victim: original,
                name,
                rate: None,
                original,
                options,
            });
        }
        self.rolls.as_mut().unwrap().select(original, true, pool)
    }
    pub(super) fn check_change(&self) -> Result<(), String> {
        if self
            .rolls
            .as_ref()
            .is_some_and(|x| x.change.is_some() && !x.applied)
        {
            return Err("That roll or alternative does not exist in this replay".into());
        }
        Ok(())
    }
    pub(super) fn first_miss(&self, path: &[Move], used: usize) -> Value {
        let (reason, example) = self.blockage(path.get(used).copied());
        let pressed = path[..used].iter().filter(|&&m| m != PASS).count();
        let next = path[used..]
            .iter()
            .any(|&m| m != PASS)
            .then_some(pressed + 1);
        json!({"decision":used+1,"next":next,"pass":path.get(used)==Some(&PASS),"reason":reason,"example":example})
    }
}

pub(super) fn analyze(c: &Config, seed: u64, path: &[Move]) -> Result<Value, String> {
    let (mut reference, _) =
        search::tracked_replay(c, seed, path, true, true, Some(Tracker::default()))?;
    if !reference.won() {
        return Err("Roll analysis requires a winning path on this seed".into());
    }
    let rows = reference.rolls.take().unwrap().rows;
    drop(reference);
    let mut out = Vec::with_capacity(rows.len());
    // Place a limit on work accepted in a single request, especially for
    // user-provided paths with unusually many bounces.
    let tests: usize = rows.iter().map(|r| r.options.len()).sum();
    if tests > 4096 {
        return Err("This rotation exceeds 4096 roll alternatives".into());
    }
    for (id, row) in rows.into_iter().enumerate() {
        let mut results = Vec::with_capacity(row.options.len());
        let bounce = row.rate.is_none();
        let chance = row
            .rate
            .map_or(1. / ((row.options.len() + 1) as f64), |rate| {
                if row.original == 1 {
                    rate
                } else {
                    1. - rate
                }
            });
        for (choice, label) in row.options {
            let change = Change {
                id,
                bounce,
                original: row.original,
                choice,
            };
            let (s, used) = search::tracked_replay(
                c,
                seed,
                path,
                false,
                false,
                Some(Tracker::replace(change)),
            )?;
            let mut result = json!({"choice":choice,"label":label,"clear":s.won(),"av":s.av,
                "wave":s.board().map_or(s.phase,|b|b.wave() as usize),"used":used});
            if !s.won() {
                result["mismatch"] = s.first_miss(path, used);
                result["hp"] = json!(s.board().map_or(s.hp, |b| b.enemy_hp()).max(0.));
            }
            results.push(result);
        }
        out.push(json!({"id":id,"event":row.event,"packet":row.packet,"victim":row.victim,"name":row.name,
            "bounce":bounce,"original":row.original,"chance":chance,"options":results}));
    }
    Ok(json!({"seed":seed,"tests":tests,"rows":out}))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn replaces_only_the_requested_legal_roll() {
        let change = Change {
            id: 1,
            bounce: true,
            original: 0,
            choice: 2,
        };
        let mut tracker = Tracker::replace(change);
        assert_eq!(tracker.select(0, false, &[0, 1]), 0);
        assert_eq!(tracker.select(0, true, &[0, 2, 4]), 2);
        assert_eq!(tracker.select(0, true, &[0, 2, 4]), 0);
        assert!(tracker.applied);
        for change in [
            Change {
                bounce: false,
                ..change
            },
            Change {
                choice: 7,
                ..change
            },
            Change {
                original: 2,
                ..change
            },
            Change {
                choice: 0,
                ..change
            },
        ] {
            let mut tracker = Tracker::replace(change);
            tracker.select(0, false, &[0, 1]);
            assert_eq!(tracker.select(0, true, &[0, 2, 4]), 0);
            assert!(!tracker.applied);
        }
    }

    #[test]
    fn a_bounce_override_consumes_the_original_rng_draw() {
        let c = Config::new(&json!({"stage":"pompom"})).unwrap();
        let mut s = Sim::new(&c, 21, false, false);
        let pool = s.live();
        assert!(pool.len() >= 2);
        let mut control = s.clone();
        let original = control.roll(&pool);
        let choice = pool.iter().find(|&&n| n != original).copied().unwrap();
        s.rolls = Some(Box::new(Tracker::replace(Change {
            id: 0,
            bounce: true,
            original,
            choice,
        })));
        assert_eq!(s.roll(&pool), choice);
        assert_eq!(s.rng.random(), control.rng.random());
    }
}
