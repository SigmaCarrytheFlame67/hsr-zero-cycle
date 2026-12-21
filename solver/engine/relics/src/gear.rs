//! Construct and verify full +15 gear. The panel is computed only after
//! slot, main stat, tier, starting-line and roll budget checks.
use super::data::*;
use super::plan::{Options, Plan, Speed};
use serde_core::{Serialize, Serializer};
use serde_json::{json, Value};

#[derive(Clone)]
struct Line {
    stat: Stat,
    tiers: Vec<usize>,
}
impl Line {
    fn value(&self) -> f64 {
        roll(self.stat).sum(&self.tiers)
    }
    fn report(&self, plan: &Plan) -> Value {
        let k = self.stat;
        let numbers: Vec<_> = self
            .tiers
            .iter()
            .map(|&t| stat_text(k, roll(k).at(t)))
            .collect();
        json!({"key":KEYS[k],"name":label(k),"value":self.value(),"text":stat_text(k,self.value()),
               "count":self.tiers.len(),"counted":plan.counted(k),"tiers":self.tiers,"values":numbers})
    }
}
#[derive(Clone)]
struct Piece {
    slot: usize,
    main: Stat,
    initial: usize,
    lines: Vec<Line>,
}
impl Piece {
    fn total(&self) -> usize {
        self.lines.iter().map(|x| x.tiers.len()).sum()
    }
    fn validate(&self, plan: &Plan, slot: usize) -> Result<(), String> {
        if self.slot != slot
            || data().mains[slot][self.main].is_none()
            || (slot != 3 && self.main != plan.mains[slot])
            || (slot == 3 && !plan.boots.contains(&self.main))
        {
            return Err(format!("Invalid {} main stat", SLOTS[slot]));
        }
        if self.initial != plan.initial || !matches!(self.initial, 3 | 4) || self.lines.len() != 4 {
            return Err("A +15 piece needs four lines and a three or four line start".into());
        }
        let mut seen = [false; N];
        for line in &self.lines {
            let k = line.stat;
            if k == self.main || seen[k] || data().rolls[k].is_none() {
                return Err(format!(
                    "Invalid or repeated {} substat on {}",
                    label(k),
                    SLOTS[slot]
                ));
            }
            seen[k] = true;
            if line.tiers.is_empty() || line.tiers.len() > self.initial + 2 {
                return Err(format!(
                    "Too many or too few {} rolls on {}",
                    label(k),
                    SLOTS[slot]
                ));
            }
            let tier = if k == SPD {
                plan.speed_tier
            } else if plan.counted(k) {
                plan.tier as i32
            } else {
                0
            };
            if line
                .tiers
                .iter()
                .any(|&t| t > roll(k).max || (tier >= 0 && t != tier as usize))
            {
                return Err(format!("Illegal {} roll tier on {}", label(k), SLOTS[slot]));
            }
        }
        if self.total() != self.initial + 5 {
            return Err("A +15 piece must account for all five upgrades".into());
        }
        Ok(())
    }
    fn report(&self, plan: &Plan) -> Value {
        let main = data().mains[self.slot][self.main].unwrap();
        let lines: Vec<_> = self.lines.iter().map(|line| line.report(plan)).collect();
        json!({"slot":SLOTS[self.slot],"initial":self.initial,"rolls":self.total(),
            "main":label(self.main),"main_key":KEYS[self.main],"main_value":main,
            "main_text":stat_text(self.main,main),"lines":lines})
    }
    fn add(&mut self, stat: Stat, tier: usize) {
        if let Some(line) = self.lines.iter_mut().find(|l| l.stat == stat) {
            line.tiers.push(tier);
        } else {
            self.lines.push(Line {
                stat,
                tiers: vec![tier],
            });
        }
    }
    fn has(&self, k: Stat) -> bool {
        self.lines.iter().any(|l| l.stat == k)
    }
}

pub(crate) struct Gear {
    pieces: [Piece; 6],
    counts: [usize; N],
    useful: usize,
    props: Stats,
}
struct Counts<'a>(&'a [usize; N]);
impl Serialize for Counts<'_> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_map(
            SUBSTATS
                .into_iter()
                .filter(|&k| self.0[k] > 0)
                .map(|k| (KEYS[k], self.0[k])),
        )
    }
}

fn pick(
    plan: &Plan,
    available: &[Stat],
    values: &Stats,
    counts: &[usize; N],
) -> Result<Stat, String> {
    let score = |k: Stat| -> (f64, i32) {
        let gap = plan.unit.goals[k] - values[k];
        if k == CR && values[CR] >= 1. - 1e-9 {
            return (0., 0);
        }
        if k == RES && values[RES] < plan.unit.goals[RES] {
            return (5., 0);
        }
        let mut adj = 1. + ((gap / roll(k).at(1)).max(0.) * 0.25).min(2.);
        if matches!(k, EHR | RES) && gap <= 0. {
            adj = 0.12;
        }
        (
            plan.weights[k] * adj / (1. + counts[k] as f64 * 0.07),
            -(counts[k] as i32),
        )
    };
    let mut best = None;
    for &k in available {
        let priority = score(k);
        if best.is_none_or(|(_, old)| priority > old) {
            best = Some((k, priority));
        }
    }
    best.map(|(k, _)| k)
        .ok_or_else(|| "No legal substat for this piece".to_owned())
}

impl Gear {
    pub fn build(plan: &Plan, point: Speed) -> Result<Self, String> {
        if !plan.boots.contains(&point.boot)
            || point.steps > point.count * roll(SPD).max
            || (plan.speed_tier >= 0 && point.steps != point.count * plan.speed_tier as usize)
        {
            return Err("Illegal SPD roll distribution or boots".into());
        }
        let mut mains = plan.mains;
        mains[3] = point.boot;
        let allocations = plan.assign(mains, point.count)?;
        let mut values = plan.unit.static_props;
        let mut count = [0_usize; N];
        let mut pieces = std::array::from_fn(|slot| {
            values[mains[slot]] += data().mains[slot][mains[slot]].unwrap();
            Piece {
                slot,
                main: mains[slot],
                initial: plan.initial,
                lines: Vec::with_capacity(4),
            }
        });
        let tier = point.steps / point.count.max(1);
        let remainder = point.steps % point.count.max(1);
        let mut used = 0;
        for (piece, a) in pieces.iter_mut().zip(allocations) {
            // A tier sum maps to real per-roll choices. Prefer mid tier.
            for _ in 0..a.speed {
                piece.add(SPD, tier + usize::from(used < remainder));
                used += 1;
            }
            let mut chosen = Vec::with_capacity(4);
            for j in 0..a.useful {
                let k = if j < a.starts {
                    let options: Vec<_> = plan
                        .priority
                        .iter()
                        .copied()
                        .filter(|&k| k != piece.main && !piece.has(k))
                        .collect();
                    let selected = pick(plan, &options, &values, &count)?;
                    chosen.push(selected);
                    selected
                } else {
                    pick(plan, &chosen, &values, &count)?
                };
                piece.add(k, plan.tier);
                count[k] += 1;
                values[k] += roll(k).at(plan.tier);
            }
            // Fill remaining lines and upgrades with actual low-tier rolls.
            // Every one contributes to the final panel, even above the
            // useful roll budget.
            const FILLER: [Stat; 11] = [EHR, RES, BE, FDEF, FHP, FATK, DEF, HP, ATK, CD, CR];
            for _ in 0..plan.initial + 5 - a.speed - a.useful {
                let k = if piece.lines.len() < 4 {
                    FILLER
                        .iter()
                        .copied()
                        .find(|&k| k != piece.main && !piece.has(k) && !plan.counted(k))
                } else {
                    piece
                        .lines
                        .iter()
                        .filter(|l| !plan.counted(l.stat))
                        .min_by_key(|l| l.tiers.len())
                        .map(|l| l.stat)
                }
                .ok_or("No legal filler upgrade for this main stat")?;
                piece.add(k, 0);
            }
        }
        Self::validate(plan, point, pieces)
    }
    fn validate(plan: &Plan, point: Speed, pieces: [Piece; 6]) -> Result<Self, String> {
        let mut counts = [0; N];
        let mut totals = [0.; N];
        for (slot, piece) in pieces.iter().enumerate() {
            piece.validate(plan, slot)?;
            totals[piece.main] += data().mains[slot][piece.main].unwrap();
            for line in &piece.lines {
                counts[line.stat] += line.tiers.len();
                totals[line.stat] += line.value();
            }
        }
        let useful = SUBSTATS
            .into_iter()
            .filter(|&k| plan.counted(k))
            .map(|k| counts[k])
            .sum();
        if useful > plan.budget {
            return Err("Useful rolls exceed the shared budget".into());
        }
        if counts[SPD] != point.count || counts[SPD] > plan.limit(point.boot) {
            return Err("SPD count does not fit the equipped pieces".into());
        }
        let props = std::array::from_fn(|i| plan.unit.static_props[i] + totals[i]);
        if (plan.unit.speed(&props) - point.value).abs() > 1e-8 {
            return Err("SPD target does not match the six-piece allocation".into());
        }
        Ok(Self {
            pieces,
            counts,
            useful,
            props,
        })
    }
    pub fn report(&self, plan: &Plan, options: Options, compact: bool) -> (Value, Value) {
        let p = self.props;
        let u = &plan.unit;
        let spd = u.speed(&p);
        let atk = u.base_atk * (1. + p[ATK]) + p[FATK];
        let defense = u.base_def * (1. + p[DEF]) + p[FDEF];
        let hp = u.base_hp * (1. + p[HP]) + p[FHP];
        let dmg = p[u.element] + p[ALL_DMG];
        let err = 1. + p[ERR];
        // The solver accepts UI percentage points. The diagnostic panel
        // keeps the fractional units of relic_builds.report for parity.
        let unit = json!({
            "char_id":u.char_id,"cone_id":u.cone_id,"eidolon":u.eidolon,"superimposition":u.rank,
            "cavern_id":u.cavern_id,"planar_id":u.planar_id,"spd":spd,"auto_spd":false,"generated":true,
            "atk":atk,"hp":hp,"defense":defense,"cr":100.*p[CR],"cd":100.*p[CD],
            "dmg_bonus":100.*dmg,"err":100.*err,"healing":100.*p[HEAL],
            "ehr":100.*p[EHR],"res":100.*p[RES],"be":100.*p[BE],
        });
        let mut report = json!({
            "name":u.name,"cavern":u.cavern,"planar":u.planar,"spd":spd,"speed_base":plan.base_speed,
            "speed_bounds":options.range,"speed_rolls":self.counts[SPD],"useful":self.useful,
            "budget":plan.budget,"total":self.counts.iter().sum::<usize>(),
            "target":u.target,"delta":speed(spd-u.target),
        });
        if !options.grid.is_empty() {
            report["speed_grid"] = json!(options.grid);
        }
        if !compact {
            let counted: Vec<_> = std::iter::once(SPD)
                .chain(plan.priority.iter().copied())
                .map(label)
                .collect();
            let pieces: Vec<_> = self.pieces.iter().map(|piece| piece.report(plan)).collect();
            report["counts"] = json!(Counts(&self.counts));
            report["counted"] = json!(counted);
            report["pieces"] = Value::Array(pieces);
            report["panel"] = json!({"panel_spd":spd,"atk":atk,"hp":hp,"defense":defense,
                "cr":p[CR],"cd":p[CD],"dmg_bonus":dmg,"err":err,"healing":p[HEAL],
                "ehr":p[EHR],"res":p[RES],"be":p[BE]});
        }
        (unit, report)
    }
}
