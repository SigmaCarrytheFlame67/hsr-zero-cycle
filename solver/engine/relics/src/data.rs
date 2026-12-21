//! Auditable static panel inputs. tools/relics_data.py exports the same
//! character, light cone and set properties consumed by relic_builds.py.
use serde_json::Value;
use std::sync::OnceLock;

pub(crate) const SLOTS: [&str; 6] = ["Head", "Hands", "Body", "Feet", "Sphere", "Rope"];
pub(crate) type Stat = usize;
pub(crate) const SPD: Stat = 0;
pub(crate) const HP: Stat = 1;
pub(crate) const ATK: Stat = 2;
pub(crate) const DEF: Stat = 3;
pub(crate) const CR: Stat = 4;
pub(crate) const CD: Stat = 5;
pub(crate) const ERR: Stat = 6;
pub(crate) const HEAL: Stat = 7;
pub(crate) const BE: Stat = 8;
pub(crate) const EHR: Stat = 9;
pub(crate) const RES: Stat = 10;
pub(crate) const FHP: Stat = 11;
pub(crate) const FATK: Stat = 12;
pub(crate) const FDEF: Stat = 13;
pub(crate) const ALL_DMG: Stat = 21;
pub(crate) const SPEED_PCT: Stat = 22;
pub(crate) const N: usize = 23;
pub(crate) type Stats = [f64; N];
pub(crate) const KEYS: [&str; N] = [
    "SpeedDelta",
    "HPAddedRatio",
    "AttackAddedRatio",
    "DefenceAddedRatio",
    "CriticalChanceBase",
    "CriticalDamageBase",
    "SPRatioBase",
    "HealRatioBase",
    "BreakDamageAddedRatioBase",
    "StatusProbabilityBase",
    "StatusResistanceBase",
    "HPDelta",
    "AttackDelta",
    "DefenceDelta",
    "FireAddedRatio",
    "IceAddedRatio",
    "ImaginaryAddedRatio",
    "PhysicalAddedRatio",
    "QuantumAddedRatio",
    "ThunderAddedRatio",
    "WindAddedRatio",
    "AllDamageTypeAddedRatio",
    "SpeedAddedRatio",
];

pub(crate) const SUBSTATS: [Stat; 12] = [SPD, HP, ATK, DEF, CR, CD, BE, EHR, RES, FHP, FATK, FDEF];
pub(crate) const PRIORITIES: [(Stat, &str); 8] = [
    (HP, "HP"),
    (DEF, "Defence"),
    (ATK, "Attack"),
    (CR, "CriticalChance"),
    (CD, "CriticalDamage"),
    (RES, "StatusResistance"),
    (EHR, "StatusProbability"),
    (BE, "BreakDamage"),
];

#[derive(Clone, Copy)]
pub(crate) struct Roll {
    pub base: f64,
    pub step: f64,
    pub max: usize,
}
impl Roll {
    pub fn at(self, tier: usize) -> f64 {
        self.base + self.step * tier as f64
    }
    pub fn sum(self, tiers: &[usize]) -> f64 {
        self.base * tiers.len() as f64 + self.step * tiers.iter().sum::<usize>() as f64
    }
}

pub(crate) struct Data {
    pub json: Value,
    pub mains: [[Option<f64>; N]; 6],
    pub rolls: [Option<Roll>; N],
}
pub(crate) fn data() -> &'static Data {
    static TABLE: OnceLock<Data> = OnceLock::new();
    TABLE.get_or_init(|| {
        let json: Value =
            serde_json::from_str(include_str!("../data.json")).expect("embedded relic tables");
        let mains = std::array::from_fn(|slot| {
            std::array::from_fn(|i| json["mains"][slot][KEYS[i]].as_f64())
        });
        let rolls = std::array::from_fn(|i| {
            let r = &json["subs"][KEYS[i]];
            r.as_array().map(|_| Roll {
                base: r[0].as_f64().unwrap(),
                step: r[1].as_f64().unwrap(),
                max: r[2].as_u64().unwrap() as usize,
            })
        });
        Data { json, mains, rolls }
    })
}
pub(crate) fn roll(i: Stat) -> Roll {
    data().rolls[i].expect("listed substat")
}
pub(crate) fn key(s: &str) -> Option<Stat> {
    KEYS.iter().position(|&v| v == s)
}
pub(crate) fn label(i: Stat) -> &'static str {
    data().json["labels"][KEYS[i]].as_str().unwrap()
}
pub(crate) fn stat_text(i: Stat, v: f64) -> String {
    let flat = matches!(i, SPD | FATK | FDEF | FHP);
    let text = if flat {
        format!("{v:.3}")
    } else {
        format!("{:.4}", v * 100.)
    };
    let mut text = text.trim_end_matches('0').trim_end_matches('.').to_string();
    if !flat {
        text.push('%');
    }
    text
}
fn accumulate(props: &mut Stats, rows: &Value) {
    if let Some(items) = rows.as_array() {
        for row in items {
            if let Some(i) = key(row[0].as_str().unwrap()) {
                props[i] += row[1].as_f64().unwrap();
            }
        }
    }
}
pub(crate) fn speed(value: f64) -> f64 {
    (value * 1e9).round_ties_even() / 1e9
}

pub(crate) fn num(value: &Value, field: &str) -> Result<f64, String> {
    value
        .as_f64()
        .or_else(|| value.as_str()?.parse::<f64>().ok())
        .filter(|v| v.is_finite())
        .ok_or_else(|| format!("A finite number is required for {field}"))
}
pub(crate) fn integer(
    raw: &Value,
    field: &str,
    default: i32,
    min: i32,
    max: i32,
) -> Result<i32, String> {
    let Some(v) = raw.get(field) else {
        return Ok(default);
    };
    let n = num(v, field)?;
    if n.fract() != 0. || n < f64::from(min) || n > f64::from(max) {
        return Err(format!("{field} must be an integer in {min}–{max}"));
    }
    Ok(n as i32)
}
fn item(raw: &Value, group: &str, field: &str) -> Result<(String, &'static Value), String> {
    let v = &raw[field];
    let id = if let Some(s) = v.as_str() {
        s.to_owned()
    } else if let Some(n) = v.as_u64() {
        n.to_string()
    } else {
        return Err(format!("Supply {field}"));
    };
    let entry = data().json[group]
        .get(&id)
        .ok_or_else(|| format!("Unknown {field} {id}"))?;
    Ok((id, entry))
}
fn opt(raw: &Value, field: &str, default: f64) -> Result<f64, String> {
    match raw.get(field) {
        None | Some(Value::Null) => Ok(default),
        Some(v) if v == "" => Ok(default),
        Some(v) => num(v, field),
    }
}
fn pct(value: f64, limit: f64) -> f64 {
    if value > limit {
        value / 100.
    } else {
        value
    }
}

pub(crate) struct Unit {
    pub char_id: String,
    pub cone_id: String,
    pub cavern_id: String,
    pub planar_id: String,
    pub name: &'static str,
    pub cavern: &'static str,
    pub planar: &'static str,
    pub eidolon: usize,
    pub rank: usize,
    pub path_match: bool,
    pub base_hp: f64,
    pub base_atk: f64,
    pub base_def: f64,
    pub base_spd: f64,
    pub element: Stat,
    pub static_props: Stats,
    pub weights: Stats,
    pub primary: Stat,
    pub goals: Stats,
    pub target: f64,
    pub prefer_heal: bool,
    pub prefer_err: bool,
    pub prefer_element: bool,
}

impl Unit {
    pub fn read(raw: &Value) -> Result<Self, String> {
        if !raw.is_object() {
            return Err("Expected a unit record".into());
        }
        let (char_id, c) = item(raw, "characters", "char_id")?;
        let (cone_id, lc) = item(raw, "cones", "cone_id")?;
        let (cavern_id, cav) = item(raw, "sets", "cavern_id")?;
        let (planar_id, planar) = item(raw, "sets", "planar_id")?;
        if cav["kind"] != "cavern" || planar["kind"] != "planar" {
            return Err("Check cavern and planar set IDs".into());
        }
        let eidolon = integer(raw, "eidolon", 0, 0, 6)? as usize;
        let rank = integer(raw, "superimposition", 1, 1, 5)? as usize;
        let name = c["name"].as_str().unwrap();
        let path = c["path"].as_str().unwrap();
        let path_match = lc["path"] == path;
        let max_energy = c["max_energy"].as_f64().unwrap();
        let elem = match c["element"].as_str().unwrap() {
            "Lightning" => "Thunder",
            other => other,
        };
        let element =
            key(&format!("{elem}AddedRatio")).ok_or_else(|| format!("Unknown element {elem}"))?;
        let combined = |i: usize| c["base"][i].as_f64().unwrap() + lc["base"][i].as_f64().unwrap();
        let (base_hp, base_atk, base_def) = (combined(0), combined(1), combined(2));
        let mut base_spd = c["base"][3].as_f64().unwrap();
        let mut props = [0.; N];
        accumulate(&mut props, &c["trace"]);
        accumulate(&mut props, &cav["props"]);
        accumulate(&mut props, &planar["props"]);
        if path_match {
            accumulate(&mut props, &lc["props"][rank - 1]);
            let p = &lc["params"][rank - 1];
            if cone_id == "23058" {
                let extra = (max_energy - p[4].as_f64().unwrap())
                    .max(0.)
                    .min(p[6].as_f64().unwrap());
                props[ERR] +=
                    p[3].as_f64().unwrap() + p[5].as_f64().unwrap() * (extra / 10.).floor();
            }
            if cone_id == "23065" && path == "Elation" {
                base_spd += p[0].as_f64().unwrap();
            }
        }
        let mut weights = [0.; N];
        for (i, category) in PRIORITIES {
            weights[i] = c["weights"][category].as_f64().unwrap_or(0.);
        }
        let mut primary = HP;
        for stat in [DEF, ATK] {
            if weights[stat] > weights[primary] {
                primary = stat;
            }
        }
        if c["hp_scaling"] == true || matches!(char_id.as_str(), "1403" | "1512") {
            primary = HP;
        } else if char_id == "1503" {
            primary = DEF;
        } else if weights[primary] <= 0.1 {
            primary = ATK;
        }

        // The requested panel provides preferences only. Every returned
        // combat stat is rebuilt from six explicit pieces and static props.
        let defaults = &c["panel"];
        let trace = |stat: Stat| {
            c["trace"]
                .as_array()
                .unwrap()
                .iter()
                .find(|pair| pair[0] == KEYS[stat])
                .and_then(|pair| pair[1].as_f64())
                .unwrap_or(0.)
        };
        let want = |k: &str, mult: f64| opt(raw, k, defaults[k].as_f64().unwrap() * mult);
        let in_points = raw["percent_points"] == true || raw["generated"] == true;
        let read_pct = |k: &str, raw_value: f64, threshold: f64| {
            if in_points && raw.get(k).is_some_and(Value::is_number) {
                raw_value / 100.
            } else {
                pct(raw_value, threshold)
            }
        };
        let cr = read_pct("cr", want("cr", 100.)?, 1.5);
        let cd = read_pct("cd", want("cd", 100.)?, 10.);
        let dmg = read_pct("dmg_bonus", want("dmg_bonus", 1.)?, 2.);
        let mut default_err = 1.;
        if matches!(planar_id.as_str(), "308" | "312" | "317") {
            default_err += 0.05;
        }
        if matches!(char_id.as_str(), "1502" | "1503" | "1505")
            || matches!(path, "Harmony" | "Preservation" | "Abundance")
        {
            default_err += 0.1944;
        }
        if cone_id == "23058" {
            default_err += 0.208;
        }
        let err = read_pct("err", opt(raw, "err", default_err)?, 10.);
        let prefer_err = err > 1. + props[ERR] + 0.09
            && max_energy > 0.
            && !matches!(char_id.as_str(), "1308" | "1511" | "1506");
        let prefer_heal = path == "Abundance" || char_id == "1409";
        let prefer_element = dmg > props[element] + 0.19;
        let preference = |key: &str, default: f64| -> Result<f64, String> {
            if let Some(v) = raw.get(key) {
                Ok(num(v, key)? / 100.)
            } else {
                Ok(default)
            }
        };
        let mut goals = [0.; N];
        goals[CR] = cr;
        goals[CD] = cd;
        goals[EHR] = preference("ehr", trace(EHR))?;
        goals[RES] = preference("res", trace(RES))?.max(if planar_id == "310" { 0.3 } else { 0. });
        let be_bonus = if char_id == "1321" && cone_id == "23050" {
            0.6 + 0.15 * (rank - 1) as f64
        } else {
            0.
        };
        goals[BE] = preference("be", trace(BE) + be_bonus)?;
        goals[HP] = (want("hp", 1.)? - data().mains[0][FHP].unwrap()) / base_hp - 1.;
        goals[DEF] = want("defense", 1.)? / base_def - 1.;
        goals[ATK] = (want("atk", 1.)? - data().mains[1][FATK].unwrap()) / base_atk - 1.;
        let speed_input = raw
            .get("spd_target")
            .filter(|v| !v.is_null() && *v != "")
            .unwrap_or(&raw["spd"]);
        let target = if speed_input.is_null() || speed_input == "" || speed_input == "auto" {
            defaults["spd"].as_f64().unwrap()
        } else {
            num(speed_input, "spd_target")?
        };
        if target <= 0. || target > 10000. {
            return Err("Choose a positive SPD target up to 10000".into());
        }
        Ok(Self {
            char_id,
            cone_id,
            cavern_id,
            planar_id,
            name,
            cavern: cav["name"].as_str().unwrap(),
            planar: planar["name"].as_str().unwrap(),
            eidolon,
            rank,
            path_match,
            base_hp,
            base_atk,
            base_def,
            base_spd,
            element,
            static_props: props,
            weights,
            primary,
            goals,
            target,
            prefer_heal,
            prefer_err,
            prefer_element,
        })
    }
    pub fn speed(&self, props: &Stats) -> f64 {
        speed(self.base_spd * (1. + props[SPEED_PCT]) + props[SPD])
    }
}
