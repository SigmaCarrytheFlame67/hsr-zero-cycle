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
    pub percent_points: bool,
    #[serde(default)]
    pub res: f64,
    #[serde(default)]
    pub healing: f64,
    #[serde(default)]
    pub be: f64,
    #[serde(default)]
    pub ehr: f64,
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
    pub base_atk: f64,
    pub base_def: f64,
    pub be: f64,
    pub ehr: f64,
    pub res: f64,
}

#[derive(PartialEq, Clone, Copy)]
pub enum Buff {
    Banana,
    Empire,
    Magic,
    None,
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
    pub global_sw: bool,
    pub stage: Option<&'static dyn hsr_stages::Stage>,
    pub elite_energy: f64,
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
    pub fn king(&self, bonus: f64) -> f64 {
        if self.stage.is_none() {
            bonus
        } else {
            0.
        }
    }

    pub fn new(req: &Value) -> Result<Self, String> {
        let d = data();
        let raw: [Panel; 4] = read(req, "units", d.units.clone())?;
        // Legacy fixed panels omitted these stats. In a displayed percentage
        // panel an explicitly typed zero is a real value, just like a generated zero.
        let entered = |i: usize, key: &str| {
            raw[i].generated || (raw[i].percent_points && req["units"][i][key].is_number())
        };
        let key = req.get("stage").and_then(Value::as_str).unwrap_or("pompom");
        let stage = if key == "pompom" {
            None
        } else {
            let nemesis: Option<usize> = read(req, "nemesis", None)?;
            Some(hsr_stages::stage_for_party(key, nemesis)?)
        };
        let elite_energy = if stage.is_some() {
            number(req, "elite_energy", 15, 10, 15)?
        } else {
            10
        };
        if !matches!(elite_energy, 10 | 15) {
            return Err("Elite Energy must be 10 or 15".into());
        }
        let buff = if stage.is_some() {
            Buff::None
        } else {
            match req.get("buff").and_then(Value::as_str).unwrap_or("banana") {
                "banana" => Buff::Banana,
                "magic" => Buff::Magic,
                "empire" => Buff::Empire,
                _ => return Err("Unknown Apocalyptic Shadow buff".into()),
            }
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
                || !(0.0..=1000.).contains(&r.be)
                || !(0.0..=1000.).contains(&r.ehr)
                || !(0.0..=1000.).contains(&r.res)
                || !(0.0..=1000.).contains(&r.healing)
                || (r.generated || r.percent_points) && r.err < 100.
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
        let u = std::array::from_fn(|i| {
            let r = &raw[i];
            // The browser uses points even for small percentages. Old solver
            // payloads may still supply ratios if the units were unspecified.
            let frac = |v: f64, limit: f64| {
                if r.percent_points || r.generated || v > limit {
                    v / 100.
                } else {
                    v
                }
            };
            let k = &d.kits[i];
            let c = &d.cones[&r.cone_id][r.superimposition - 1];
            let lc = r.cone_id.parse().unwrap();
            let (base_atk, base_def) = moc::base_stats(i, lc);
            let res = if r.res == 0. && !entered(i, "res") {
                // Old fixed panels omitted RES. Include Pearl's trace and
                // Broken Keel itself, without inventing relic substats.
                0.10 * f64::from(i == P) + 0.10 * f64::from(r.planar_id == "310")
            } else {
                (r.res / 100.).min(1.)
            };
            let lushaka = if i == E {
                base_atk * 0.12 * raw[1..].iter().filter(|r| r.planar_id == "317").count() as f64
            } else {
                0.
            };
            let penacony = 0.10
                * ALL
                    .into_iter()
                    .filter(|&j| i != j && raw[j].planar_id == "312" && ELEMENT[i] == ELEMENT[j])
                    .count() as f64;
            let (hp, atk, def) = if stage.is_some() {
                (r.hp, r.atk + lushaka, r.defense)
            } else {
                (r.hp + 600., r.atk + 300. + lushaka, r.defense + 240.)
            };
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
                hp,
                atk,
                def,
                base_atk,
                base_def,
                be: r.be / 100.,
                ehr: r.ehr / 100.,
                res,
                dmg: frac(r.dmg_bonus, 2.) + penacony,
                heal: if entered(i, "healing") {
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
        if stage.is_some() && forced.iter().any(Option::is_some) {
            return Err("MoC uses natural enemy targeting only".into());
        }
        let max_av: f64 = if stage.is_some() {
            150.
        } else {
            read(req, "max_av", 0.)?
        };
        if !(0.0..=2000.0).contains(&max_av) {
            return Err("AV budget must be between 0 and 2000".into());
        }
        Ok(Self {
            stage,
            elite_energy: elite_energy as f64,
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
                    .enumerate()
                    .filter(|(i, r)| {
                        r.planar_id == "310" && (!entered(*i, "res") || r.res >= 30. - 1e-6)
                    })
                    .count() as f64,
            starter: number(req, "tech_starter", 0, 0, 3)?,
            castorice: read(req, "global_castorice", false)?,
            global_sw: read(req, "global_sw", false)?,
            diviner: u.iter().any(|x| x.cavern == 130),
            converging: count("326") > 0.,
        })
    }
}

#[test]
fn explicit_effect_res_and_healing_on_displayed_panels() {
    let data: Value = serde_json::from_str(include_str!("data.json")).unwrap();
    let mut req = json!({"units":data["units"]});
    req["units"][P]["percent_points"] = json!(true);
    req["units"][P]["planar_id"] = json!("310");
    let legacy = Config::new(&req).unwrap();
    req["units"][P]["res"] = json!(0.);
    req["units"][P]["healing"] = json!(34.56);
    let zero = Config::new(&req).unwrap();
    assert_eq!(zero.u[P].res, 0.);
    assert!((zero.u[P].heal - 0.3456).abs() < 1e-9);
    assert!((legacy.keel - zero.keel - 0.1).abs() < 1e-9);
    req["units"][P]["res"] = json!(29.99);
    assert_eq!(Config::new(&req).unwrap().keel, zero.keel);
    req["units"][P]["res"] = json!(30.);
    assert_eq!(Config::new(&req).unwrap().keel, legacy.keel);
}
