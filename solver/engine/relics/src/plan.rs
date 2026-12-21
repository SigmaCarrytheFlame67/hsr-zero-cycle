//! Select mains, enumerate realizable SPD totals and distribute upgrades.
use super::data::*;
use serde_json::Value;

pub(crate) struct Plan {
    pub unit: Unit,
    pub initial: usize,
    pub budget: usize,
    pub tier: usize,
    pub speed_tier: i32,
    pub boots: Vec<Stat>,
    pub mains: [Stat; 6],
    pub priority: Vec<Stat>,
    pub weights: Stats,
    pub base_speed: f64,
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Speed {
    pub value: f64,
    pub boot: Stat,
    pub count: usize,
    pub steps: usize,
}
pub(crate) struct Options {
    pub best: Speed,
    pub range: [f64; 2],
    pub grid: Vec<f64>,
}

fn main_stat(slot: usize, element: Stat, v: &Value) -> Result<Option<Stat>, String> {
    if v.is_null() || v == "" || v == "auto" {
        return Ok(None);
    }
    let Some(raw) = v.as_str() else {
        return Err(format!("Invalid main stat for {}", SLOTS[slot]));
    };
    let s = raw.to_ascii_lowercase();
    let stat = if matches!(s.as_str(), "element" | "dmg") {
        Some(element)
    } else {
        data().json["aliases"][&s].as_str().and_then(key)
    };
    stat.filter(|&i| data().mains[slot][i].is_some())
        .map(Some)
        .ok_or_else(|| format!("Invalid {} main stat {raw}", SLOTS[slot]))
}
fn raise(priority: &mut Vec<Stat>, weights: &mut Stats, k: Stat, minimum: f64) {
    if !priority.contains(&k) {
        priority.push(k);
    }
    weights[k] = weights[k].max(minimum);
}

impl Plan {
    pub fn new(raw: &Value, budget: usize) -> Result<Self, String> {
        let mut u = Unit::read(raw)?;
        let budget = integer(raw, "max_subs", budget as i32, 0, 54)? as usize;
        let initial = integer(raw, "initial_substats", 4, 3, 4)? as usize;
        let tier = integer(raw, "substat_tier", 1, 0, 2)? as usize;
        let speed_tier = integer(raw, "speed_tier", -1, -1, 2)?;
        let weights = u.weights;
        let body = if u.prefer_heal {
            HEAL
        } else if weights[EHR] >= 0.8 && u.goals[EHR] >= 0.4 {
            EHR
        } else if weights[CD].max(weights[CR]) < 0.5 {
            u.primary
        } else if u.goals[CD] - u.static_props[CD]
            > 0.6_f64.max(2. * (u.goals[CR] - u.static_props[CR]))
        {
            CD
        } else {
            CR
        };
        let orb = if u.prefer_element && data().mains[4][u.element].is_some() {
            u.element
        } else {
            u.primary
        };
        let rope = if u.prefer_err {
            ERR
        } else if weights[BE] >= 0.8 {
            BE
        } else {
            u.primary
        };
        let mut mains = [FHP, FATK, body, u.primary, orb, rope];
        let mut boots = vec![u.primary, SPD];
        if !raw["relic_mains"].is_null() {
            let entries = raw["relic_mains"]
                .as_object()
                .ok_or("relic_mains must map slot names to main stats")?;
            let mut set = [false; 6];
            for (name, value) in entries {
                let key = name.to_ascii_lowercase();
                let slot = match key.as_str() {
                    "boots" => 3,
                    "orb" => 4,
                    other => SLOTS
                        .iter()
                        .position(|n| n.eq_ignore_ascii_case(other))
                        .ok_or_else(|| format!("Unknown relic slot {name}"))?,
                };
                if let Some(stat) = main_stat(slot, u.element, value)? {
                    if set[slot] && mains[slot] != stat {
                        return Err(format!("Conflicting main stats for {}", SLOTS[slot]));
                    }
                    set[slot] = true;
                    mains[slot] = stat;
                    if slot == 3 {
                        boots = vec![stat];
                    }
                }
            }
        }
        let mut priority = vec![];
        let mut bonus = [0.; N];
        for (i, _) in PRIORITIES {
            if weights[i] >= 0.35 {
                priority.push(i);
                bonus[i] = weights[i];
            }
        }
        raise(&mut priority, &mut bonus, u.primary, 0.4);
        let flat = match u.primary {
            HP => FHP,
            DEF => FDEF,
            _ => FATK,
        };
        priority.push(flat);
        bonus[flat] = 0.4 * bonus[u.primary];
        if u.planar_id == "310" {
            raise(&mut priority, &mut bonus, RES, 0.6);
        }
        u.goals[CR] = u.goals[CR].min(1.);
        let base_speed = u.speed(&u.static_props);
        Ok(Self {
            unit: u,
            initial,
            budget,
            tier,
            speed_tier,
            boots,
            mains,
            priority,
            weights: bonus,
            base_speed,
        })
    }
    pub fn counted(&self, key: Stat) -> bool {
        key == SPD || self.priority.contains(&key)
    }
    pub fn limit(&self, boot: Stat) -> usize {
        self.budget
            .min((if boot == SPD { 5 } else { 6 }) * (self.initial + 2))
    }
    /// Visit each legal SPD roll total with its boot main and roll cost.
    /// Distinct boots and roll counts can land on the same panel speed.
    pub(crate) fn each_speed(&self, mut visit: impl FnMut(Speed)) {
        let roll = roll(SPD);
        for &boot in &self.boots {
            let start = self.base_speed
                + if boot == SPD {
                    data().mains[3][SPD].unwrap()
                } else {
                    0.
                };
            for count in 0..=self.limit(boot) {
                let levels = if self.speed_tier < 0 {
                    0..=roll.max * count
                } else {
                    let steps = self.speed_tier as usize * count;
                    steps..=steps
                };
                for steps in levels {
                    let value = speed(start + roll.base * count as f64 + roll.step * steps as f64);
                    visit(Speed {
                        value,
                        boot,
                        count,
                        steps,
                    });
                }
            }
        }
    }
    pub fn options(&self, include_grid: bool) -> Options {
        let mut best = None;
        let mut range = [f64::INFINITY, 0_f64];
        let mut grid = vec![];
        // A given total may be made with different roll counts. An exact
        // discrete comparison favours the cheapest at each speed, then
        // the tier sum closest to all-medium, then the higher speed.
        let score = |x: Speed| {
            (
                speed((x.value - self.unit.target).abs()),
                x.count,
                x.count.abs_diff(x.steps),
                -x.value,
            )
        };
        self.each_speed(|candidate| {
            if include_grid {
                grid.push(candidate.value);
            }
            range[0] = range[0].min(candidate.value);
            range[1] = range[1].max(candidate.value);
            if best.is_none_or(|old| score(candidate) < score(old)) {
                best = Some(candidate);
            }
        });
        grid.sort_unstable_by(f64::total_cmp);
        grid.dedup();
        Options {
            best: best.expect("nonempty boot options include zero SPD substats"),
            range,
            grid,
        }
    }
    pub fn assign(&self, mains: [Stat; 6], spd: usize) -> Result<[Allocation; 6], String> {
        let eligible: Vec<_> = (0..6).filter(|&i| mains[i] != SPD).collect();
        let mut counts = [0; 6];
        for i in 0..spd {
            counts[eligible[i % eligible.len()]] += 1;
        }
        if spd > self.budget || counts.iter().any(|&v| v > self.initial + 2) {
            return Err("SPD rolls exceed the piece or budget limits".into());
        }
        let remaining = self.budget - spd;
        let mut current = vec![Route::default()];
        for (slot, &main) in mains.iter().enumerate() {
            let n = counts[slot];
            let lines = 4 - usize::from(n > 0);
            let upgrades = self.initial + 5 - n - lines;
            let good = self.priority.iter().filter(|&&k| k != main).count();
            let filler = SUBSTATS
                .iter()
                .filter(|&&k| k != main && !self.counted(k))
                .count();
            let mut opts: Vec<Allocation> = vec![];
            for starts in 0..=lines {
                let other = lines - starts;
                if starts > good || other > filler {
                    continue;
                }
                for extra in 0..=upgrades {
                    if (starts == 0 && extra > 0) || (other == 0 && extra < upgrades) {
                        continue;
                    }
                    let useful = starts + extra;
                    if let Some(old) = opts.iter_mut().find(|o| o.useful == useful) {
                        old.starts = starts;
                    } else {
                        opts.push(Allocation {
                            speed: n,
                            useful,
                            starts,
                        });
                    }
                }
            }
            // Bounded knapsack. Keep the largest useful count under the
            // budget and minimize concentration by sum of squared counts.
            // Retain insertion order for stable, reproducible tie breaking.
            let mut next: Vec<Route> = vec![];
            let mut index = [None::<usize>; 55];
            for route in current {
                for &allocation in &opts {
                    let total = route.total + allocation.useful;
                    if total > remaining {
                        continue;
                    }
                    let cost = route.cost + (allocation.useful + n).pow(2);
                    let mut new = Route {
                        cost,
                        total,
                        pieces: route.pieces,
                    };
                    new.pieces[slot] = allocation;
                    if let Some(j) = index[total] {
                        if cost < next[j].cost {
                            next[j] = new;
                        }
                    } else {
                        index[total] = Some(next.len());
                        next.push(new);
                    }
                }
            }
            current = next;
        }
        current
            .iter()
            .max_by_key(|r| r.total)
            .map(|r| r.pieces)
            .ok_or_else(|| {
                "This combination of main stats and budget cannot equip six legal pieces".to_owned()
            })
    }
}

#[derive(Clone, Copy, Default, Debug)]
pub(crate) struct Allocation {
    pub speed: usize,
    pub useful: usize,
    pub starts: usize,
}
#[derive(Clone, Copy, Default)]
struct Route {
    cost: usize,
    total: usize,
    pieces: [Allocation; 6],
}
