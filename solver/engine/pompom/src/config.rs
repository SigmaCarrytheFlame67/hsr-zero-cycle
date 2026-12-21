use super::*;
use serde::Deserialize;
use std::{collections::BTreeMap, sync::OnceLock};

#[derive(Deserialize, Clone, Debug)]
pub struct Panel {
    pub char_id: String,
    pub eidolon: usize,
    pub cone_id: String,
    pub superimposition: usize,
    pub cavern_id: String,
    pub planar_id: String,
    pub spd: f64,
    pub cr: f64,
    pub cd: f64,
    pub atk: f64,
    pub defense: f64,
    pub hp: f64,
    pub dmg_bonus: f64,
    pub err: f64,
    #[serde(default)]
    pub generated: bool,
    #[serde(default)]
    pub res: f64,
    #[serde(default)]
    pub healing: f64,
}

#[derive(Deserialize)]
pub struct Data {
    pub units: [Panel; 4],
    pub kits: [Kit; 4],
    pub cones: BTreeMap<String, Vec<Cone>>,
    pub boss: [f64; 2],
    pub toughness: [f64; 2],
    pub adds: [f64; 4],
    pub debt: [f64; 3],
}
#[derive(Deserialize)]
pub struct Kit {
    id: String,
    base_spd: f64,
    max_energy: f64,
    elation: f64,
    healing: f64,
    levels: Vec<Skills>,
    faces: [Vec<f64>; 2],
    ranks: Vec<Vec<f64>>,
    traces: [Vec<f64>; 3],
}
#[derive(Deserialize)]
pub struct Skills {
    pub basic: Vec<f64>,
    pub skill: Vec<f64>,
    pub ult: Vec<f64>,
    pub talent: Vec<f64>,
    pub tech: Vec<f64>,
    pub elation: Vec<f64>,
    #[serde(default)]
    pub eba: Vec<f64>,
}
#[derive(Deserialize)]
pub struct Cone {
    pub el: f64,
    pub flat: f64,
    pub cd: f64,
    pub ignore: f64,
    pub team_cd: f64,
    pub team_el: f64,
    pub values: Vec<f64>,
}
#[derive(Clone, Copy)]
pub struct Unit {
    pub e: usize,
    pub s: usize,
    pub lc: u32,
    pub cavern: u32,
    pub planar: u32,
    pub cone: &'static Cone,
    pub skills: &'static Skills,
    pub faces: &'static [f64],
    pub rank: &'static [Vec<f64>],
    pub trace: &'static [Vec<f64>],
    pub base_spd: f64,
    pub panel_spd: f64,
    pub max_en: f64,
    pub err: f64,
    pub cr: f64,
    pub cd: f64,
    pub hp: f64,
    pub atk: f64,
    pub def: f64,
    pub dmg: f64,
    pub heal: f64,
    pub el: f64,
}

#[derive(PartialEq, Clone, Copy)]
pub enum Buff {
    Banana,
    Empire,
    Magic,
}

pub struct Config {
    pub u: [Unit; 4],
    pub data: &'static Data,
    pub buff: Buff,
    pub forced: Vec<Option<usize>>,
    pub starter: usize,
    pub tech: [bool; 4],
    pub fortune: usize,
    pub converging: bool,
    pub diviner: bool,
    pub team_cd: f64,
    pub team_el: f64,
    pub keel: f64,
    pub floor: f64,
    pub max_av: f64,
    pub castorice: bool,
}

pub fn data() -> &'static Data {
    static DATA: OnceLock<Data> = OnceLock::new();
    DATA.get_or_init(|| {
        serde_json::from_str(include_str!("data.json")).expect("checked-in skill tables")
    })
}
pub fn read<T: serde::de::DeserializeOwned>(req: &Value, k: &str, default: T) -> Result<T, String> {
    match req.get(k) {
        None => Ok(default),
        Some(v) => serde_json::from_value(v.clone()).map_err(|e| format!("Invalid {k}: {e}")),
    }
}
pub fn number(
    req: &Value,
    k: &str,
    default: usize,
    min: usize,
    max: usize,
) -> Result<usize, String> {
    let n = read(req, k, default)?;
    if n < min || n > max {
        Err(format!("{k} must be in {min}–{max}"))
    } else {
        Ok(n)
    }
}

impl Config {
    pub fn new(req: &Value) -> Result<Self, String> {
        let d = data();
        let raw: [Panel; 4] = read(req, "units", d.units.clone())?;
        let buff = match req.get("buff").and_then(Value::as_str).unwrap_or("banana") {
            "banana" => Buff::Banana,
            "magic" => Buff::Magic,
            "empire" => Buff::Empire,
            _ => return Err("Unknown Apocalyptic Shadow buff".into()),
        };
        let mut fortune = NONE;
        for (i, r) in raw.iter().enumerate() {
            if r.char_id != d.kits[i].id {
                return Err(format!("Expected {} in slot {}", NAMES[i], i + 1));
            }
            if r.eidolon > 6
                || !(1..=5).contains(&r.superimposition)
                || !d.cones.contains_key(&r.cone_id)
            {
                return Err(format!(
                    "Check {}'s Elation Light Cone, rank and eidolons",
                    NAMES[i]
                ));
            }
            if r.cone_id == "23054"
                && (fortune == NONE || r.superimposition > raw[fortune].superimposition)
            {
                fortune = i;
            }
            if !(30.0..=400.0).contains(&r.spd)
                || !(0.0..=300.0).contains(&r.cr)
                || !(0.0..=1000.0).contains(&r.cd)
                || !(0.0..=500.0).contains(&r.dmg_bonus)
                || !(1.0..=300.0).contains(&r.err)
                || [r.hp, r.atk, r.defense]
                    .iter()
                    .any(|n| !(1.0..=50000.0).contains(n))
            {
                return Err(format!("Check {}'s fixed panel stats", NAMES[i]));
            }
            if r.cavern_id.parse::<u32>().is_err() || r.planar_id.parse::<u32>().is_err() {
                return Err("Expected numeric relic set IDs".into());
            }
        }
        let count = |id: &str| raw.iter().filter(|r| r.planar_id == id).count() as f64;
        let a2 = usize::from(raw[A].eidolon >= 2);
        let frac = |v: f64, limit: f64| if v > limit { v / 100. } else { v };
        let u = std::array::from_fn(|i| {
            let r = &raw[i];
            let k = &d.kits[i];
            let c = &d.cones[&r.cone_id][r.superimposition - 1];
            let lc = r.cone_id.parse().unwrap();
            Unit {
                e: r.eidolon,
                s: r.superimposition,
                lc,
                cavern: r.cavern_id.parse().unwrap(),
                planar: r.planar_id.parse().unwrap(),
                cone: c,
                skills: &k.levels[r.eidolon],
                faces: &k.faces[a2],
                rank: &k.ranks,
                trace: &k.traces,
                base_spd: k.base_spd + if lc == 23065 { c.values[0] } else { 0. },
                panel_spd: r.spd,
                max_en: k.max_energy,
                err: frac(r.err, 10.),
                cr: frac(r.cr, 1.5),
                cd: frac(r.cd, 10.),
                hp: r.hp + 600.,
                atk: r.atk + 300. + if i == 0 { 110. * count("317") } else { 0. },
                def: r.defense + 240.,
                dmg: frac(r.dmg_bonus, 2.),
                heal: if r.generated {
                    r.healing / 100.
                } else {
                    k.healing
                },
                el: k.elation + c.el,
            }
        });
        let tc = sum(u.iter().map(|x| x.cone.team_cd));
        let te = sum(u.iter().map(|x| x.cone.team_el));

        let floor = if u[A].e >= 6 { u[A].rank[6][0] } else { 0. };
        let mut tech = read(req, "use_tech", [true; 4])?;
        let dim: i32 = read(req, "active_dim_slot", -1)?;
        if ![-1, A as i32].contains(&dim) {
            tech[A] = false;
        }
        let forced: Vec<Option<usize>> = read(req, "forced", vec![])?;
        if forced.len() > 1000 || forced.iter().flatten().any(|&i| i >= 4) {
            return Err("Target pins must be slots 0–3 or null".into());
        }
        let max_av: f64 = read(req, "max_av", 0.)?;
        if !(0.0..=2000.0).contains(&max_av) {
            return Err("AV budget must be between 0 and 2000".into());
        }
        Ok(Self {
            data: d,
            u,
            buff,
            floor,
            fortune,
            tech,
            forced,
            max_av,
            team_cd: tc,
            team_el: te,
            keel: 0.10
                * raw
                    .iter()
                    .filter(|r| r.planar_id == "310" && (!r.generated || r.res >= 30. - 1e-6))
                    .count() as f64,
            starter: number(req, "tech_starter", 0, 0, 3)?,
            castorice: read(req, "global_castorice", false)?,
            diviner: u.iter().any(|x| x.cavern == 130),
            converging: count("326") > 0.,
        })
    }
}
