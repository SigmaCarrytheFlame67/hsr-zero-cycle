//! Fixed-party 4.7 data and panel validation. See tools/teams_data.py.
use super::*;
use std::collections::HashMap;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Elem {
    Fire,
    Physical,
    Quantum,
    Imaginary,
    Ice,
    Lightning,
    Wind,
}
impl Elem {
    fn read(raw: &Value) -> Result<Self, String> {
        match raw.as_str() {
            Some("Fire") => Ok(Self::Fire),
            Some("Physical") => Ok(Self::Physical),
            Some("Ice") => Ok(Self::Ice),
            Some("Imaginary") => Ok(Self::Imaginary),
            Some("Quantum") => Ok(Self::Quantum),
            Some("Lightning") => Ok(Self::Lightning),
            Some("Wind") => Ok(Self::Wind),
            _ => Err("Invalid roster element".into()),
        }
    }
    pub(super) fn name(self) -> &'static str {
        match self {
            Self::Fire => "Fire",
            Self::Physical => "Physical",
            Self::Quantum => "Quantum",
            Self::Imaginary => "Imaginary",
            Self::Ice => "Ice",
            Self::Lightning => "Lightning",
            Self::Wind => "Wind",
        }
    }
    pub(super) fn weak(self) -> bool {
        matches!(
            self,
            Self::Fire | Self::Physical | Self::Quantum | Self::Imaginary
        )
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Buff {
    None,
    Magic,
    Banana,
    Empire,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Team {
    SilverWolf,
    Nova,
    Waveflair,
}

struct Row {
    name: String,
    preset: Value,
    element: Elem,
    max_energy: f64,
    aggro: f64,
    trace_elation: f64,
    base_spd: f64,
    base_atk: f64,
    base_def: f64,
    base_hp: f64,
    trace_be: f64,
    cone: [Vec<f64>; 5],
    ranks: [Vec<f64>; 6],
    traces: HashMap<usize, Vec<f64>>,
    skills: HashMap<usize, HashMap<usize, Vec<f64>>>,
}

struct Panel {
    char_id: String,
    cone_id: String,
    eidolon: usize,
    superimposition: usize,
    cavern_id: String,
    planar_id: String,
    atk: f64,
    hp: f64,
    defense: f64,
    spd: f64,
    dmg_bonus: f64,
    cr: f64,
    cd: f64,
    err: f64,
    generated: bool,
    percent_points: bool,
    healing: f64,
    res: f64,
    ehr: f64,
    auto_spd: bool,
    be: Option<f64>,
}

fn field<T: serde::de::DeserializeOwned>(v: &Value, key: &str) -> Result<T, String> {
    serde_json::from_value(v[key].clone()).map_err(|e| format!("Invalid {key}: {e}"))
}
impl Row {
    fn read(v: &Value) -> Result<Self, String> {
        Ok(Self {
            name: field(v, "name")?,
            preset: v["preset"].clone(),
            element: Elem::read(&v["element"])?,
            max_energy: field(v, "max_energy")?,
            aggro: field(v, "aggro")?,
            trace_elation: field(v, "trace_elation")?,
            base_spd: field(v, "base_spd")?,
            base_atk: field(v, "base_atk")?,
            base_def: field(v, "base_def")?,
            base_hp: field(v, "base_hp")?,
            trace_be: field(v, "trace_be")?,
            cone: field(v, "cone")?,
            ranks: field(v, "ranks")?,
            traces: field(v, "traces")?,
            skills: field(v, "skills")?,
        })
    }
}
impl Panel {
    fn read(v: &Value) -> Result<Self, String> {
        Ok(Self {
            char_id: field(v, "char_id")?,
            cone_id: field(v, "cone_id")?,
            eidolon: field(v, "eidolon")?,
            superimposition: field(v, "superimposition")?,
            cavern_id: field(v, "cavern_id")?,
            planar_id: field(v, "planar_id")?,
            atk: field(v, "atk")?,
            hp: field(v, "hp")?,
            defense: field(v, "defense")?,
            spd: field(v, "spd")?,
            dmg_bonus: field(v, "dmg_bonus")?,
            cr: field(v, "cr")?,
            cd: field(v, "cd")?,
            err: field(v, "err")?,
            generated: parse(v, "generated", false)?,
            percent_points: parse(v, "percent_points", false)?,
            healing: parse(v, "healing", 0.)?,
            res: parse(v, "res", 0.)?,
            ehr: parse(v, "ehr", 0.)?,
            auto_spd: parse(v, "auto_spd", false)?,
            be: parse(v, "be", None)?,
        })
    }
}

#[derive(Debug)]
pub(super) struct Unit {
    pub name: String,
    pub elem: Elem,
    pub max_energy: f64,
    pub aggro: f64,
    pub base_atk: f64,
    pub base_def: f64,
    pub base_spd: f64,
    pub base_hp: f64,
    pub be: f64,
    pub res: f64,
    pub ehr: f64,
    pub atk: f64,
    pub hp: f64,
    pub defense: f64,
    pub spd: f64,
    pub healing: f64,
    pub keel_active: bool,
    pub cr: f64,
    pub cd: f64,
    pub bonus: f64,
    pub err: f64,
    pub elation: f64,
    pub eid: usize,
    pub lc: u32,
    pub cone: Vec<f64>,
    pub cavern: usize,
    pub planar: usize,
    skills: [Vec<f64>; 47],
    traces: [Vec<f64>; 4],
    ranks: [Vec<f64>; 6],
}
impl Unit {
    pub(super) fn p(&self, k: usize, index: usize) -> f64 {
        self.skills[k][index]
    }
    pub(super) fn t(&self, k: usize, index: usize) -> f64 {
        self.traces[k % 100][index]
    }
    pub(super) fn rank(&self, k: usize, index: usize) -> f64 {
        self.ranks[k - 1][index]
    }
    fn build(mut row: Row, raw: Option<&Value>) -> Result<Self, String> {
        let mut panel = row.preset.clone();
        if let Some(overrides) = raw {
            let pairs = overrides
                .as_object()
                .ok_or("Each slot needs a unit record")?;
            for (k, v) in pairs {
                panel[k] = v.clone();
            }
        }
        let p = Panel::read(&panel).map_err(|e| format!("{} panel: {e}", row.name))?;
        if p.char_id != row.preset["char_id"] {
            return Err(format!("Keep {} in this slot", row.name));
        }
        let catalog = cones::catalog();
        let options = &catalog["supported"][&p.char_id];
        if !options
            .as_array()
            .is_some_and(|ids| ids.iter().any(|id| id == &p.cone_id))
        {
            return Err(format!(
                "{} does not support Light Cone {}. Supported IDs: {}",
                row.name, p.cone_id, options
            ));
        }
        let lc = p.cone_id.parse::<u32>().map_err(|_| "Invalid cone_id")?;
        if p.eidolon > 6 || !(1..=5).contains(&p.superimposition) {
            return Err(format!("{} needs E0–6 and S1–5", row.name));
        }
        if p.auto_spd || !(1.0..=400.0).contains(&p.spd) {
            return Err(format!(
                "{} needs a fixed panel SPD from 1 to 400",
                row.name
            ));
        }
        if ![p.atk, p.defense, p.hp]
            .iter()
            .all(|v| (1.0..=50000.0).contains(v))
            || ![p.cr, p.cd, p.dmg_bonus, p.err, p.res, p.ehr, p.healing]
                .iter()
                .all(|v| (0.0..=2000.0).contains(v))
        {
            return Err(format!("{} has an invalid panel stat", row.name));
        }
        if (p.percent_points || p.generated) && !(100.0..=300.0).contains(&p.err) {
            return Err("Energy Regen must be 100–300 percentage points".into());
        }
        let cavern = match p.cavern_id.as_str() {
            "mixed" => 0,
            "110" => 110,
            "127" => 127,
            "129" => 129,
            "130" => 130,
            "133" => 133,
            _ => return Err(format!("Unsupported four-piece set for {}", row.name)),
        };
        let planar = match p.planar_id.as_str() {
            "mixed" => 0,
            "308" => 308,
            "310" => 310,
            "312" => 312,
            "317" => 317,
            "325" => 325,
            "326" => 326,
            "329" => 329,
            _ => return Err(format!("Unsupported planar set for {}", row.name)),
        };
        let curve = if p.eidolon >= 5 {
            5
        } else if p.eidolon >= 3 {
            3
        } else {
            0
        };
        let mut levels = row
            .skills
            .remove(&curve)
            .ok_or("Missing skill coefficients")?;
        let percent = |v: f64, threshold: f64| {
            if p.generated || p.percent_points || v > threshold {
                v / 100.
            } else {
                v
            }
        };
        let selected = &catalog["cones"][&p.cone_id];
        let tier = p.superimposition - 1;
        let props = &selected["properties"][tier];
        let cone = if p.cone_id == row.preset["cone_id"] {
            row.cone[tier].clone()
        } else {
            // A fixed panel already contains unconditional equipment bonuses.
            // Keep the underlying base stats in sync for percentage buffs.
            let base = |k: &str| {
                catalog["characters"][&p.char_id][k].as_f64().unwrap()
                    + selected["base_stats"][k].as_f64().unwrap()
            };
            row.base_atk = base("atk");
            row.base_def = base("def");
            row.base_hp = base("hp");
            serde_json::from_value(selected["params"][tier].clone())
                .map_err(|e| format!("Invalid Light Cone data: {e}"))?
        };
        let base_spd = row.base_spd + if p.cone_id == "23065" { cone[0] } else { 0. };
        let be = p.be.map(|v| v / 100.).unwrap_or_else(|| {
            row.trace_be + props["BreakDamageAddedRatioBase"].as_f64().unwrap_or(0.)
        });
        if !(0.0..=20.0).contains(&be) {
            return Err("Invalid Break Effect".into());
        }
        // Elation is a combat stat, absent from the fixed and generated panel.
        let elation =
            row.trace_elation + props["ElationDamageAddedRatioBase"].as_f64().unwrap_or(0.);
        Ok(Unit {
            name: row.name,
            elem: row.element,
            max_energy: row.max_energy,
            aggro: row.aggro,
            base_atk: row.base_atk,
            base_def: row.base_def,
            base_spd,
            base_hp: row.base_hp,
            be,
            atk: p.atk,
            defense: p.defense,
            hp: p.hp,
            spd: p.spd,
            healing: p.healing / 100.,
            res: p.res / 100.,
            ehr: p.ehr / 100.,
            keel_active: !(p.generated
                || p.percent_points && raw.is_some_and(|u| u["res"].is_number()))
                || p.res / 100. >= 0.30 - 1e-8,
            bonus: percent(p.dmg_bonus, 2.),
            cr: percent(p.cr, 1.5),
            cd: percent(p.cd, 10.),
            err: percent(p.err, 10.),
            elation,
            lc,
            cone,
            cavern,
            planar,
            eid: p.eidolon,
            skills: std::array::from_fn(|i| levels.remove(&i).unwrap_or_default()),
            traces: std::array::from_fn(|i| row.traces.remove(&(100 + i)).unwrap_or_default()),
            ranks: row.ranks,
        })
    }
}

pub(super) struct Config {
    pub stage: Option<&'static dyn hsr_stages::Stage>,
    pub elite_energy: f64,
    pub firewall: bool,
    pub trace: bool,
    pub actors: [Unit; 4],
    pub team: Team,
    pub dimension: i32,
    pub tech: [bool; 4],
    pub starter: usize,
    pub all_targets: bool,
    pub max_av: f64,
    pub buff: Buff,
    pub forced: Vec<Option<usize>>,
    pub castorice: bool,
    pub aha_base: f64,
    pub keel: f64,
    pub lushaka: f64,
    pub diviner: bool,
    pub city: bool,
    pub sp_cap: i32,
}

pub(super) fn parse<T: serde::de::DeserializeOwned>(
    v: &Value,
    key: &str,
    default: T,
) -> Result<T, String> {
    match v.get(key) {
        Some(raw) => serde_json::from_value(raw.clone()).map_err(|e| format!("Invalid {key}: {e}")),
        None => Ok(default),
    }
}

impl Config {
    pub(super) fn new(req: &Value) -> Result<Rc<Self>, String> {
        let stage = match req.get("stage") {
            None => None,
            Some(v) if v == "pompom" => None,
            Some(v) => Some(hsr_stages::stage_for_party(
                v.as_str().ok_or("Invalid stage")?,
                parse(req, "nemesis", None)?,
            )?),
        };
        let elite_energy = if stage.is_some() {
            parse(req, "elite_energy", 15)?
        } else {
            15
        };
        if !matches!(elite_energy, 10 | 15) {
            return Err("Elite defeat Energy must be 10 or 15".into());
        }
        let trace = stage.is_some() && parse(req, "trace", false)?;
        let name = req["team"].as_str().ok_or("Supply a team")?;
        let team = match name {
            "silver-wolf" => Team::SilverWolf,
            "nova" => Team::Nova,
            "waveflair" => Team::Waveflair,
            _ => return Err("Expected silver-wolf, nova or waveflair".into()),
        };
        let buff = if stage.is_some() {
            Buff::None
        } else {
            match req.get("buff") {
                None => Buff::Banana,
                Some(v) => match v.as_str() {
                    Some("banana") => Buff::Banana,
                    Some("magic") => Buff::Magic,
                    Some("empire") => Buff::Empire,
                    _ => return Err("Choose magic, banana or empire".into()),
                },
            }
        };
        let data: Value =
            serde_json::from_str(include_str!("../data.json")).map_err(|e| e.to_string())?;
        let preset = data[name].as_array().ok_or("Team data is missing")?;
        let custom = match req.get("units") {
            None => None,
            Some(v) => Some(
                v.as_array()
                    .filter(|a| a.len() == 4)
                    .ok_or("Expected four unit records")?,
            ),
        };
        let mut units = Vec::new();
        for (i, row) in preset.iter().enumerate() {
            units.push(Unit::build(Row::read(row)?, custom.map(|a| &a[i]))?);
        }
        let mut actors: [Unit; 4] = units
            .try_into()
            .map_err(|_| "Expected exactly four actors")?;
        let mut globals = Value::Object(Default::default());
        for key in [
            "global_aha",
            "global_sw",
            "global_castorice",
            "global_aha_base_spd",
        ] {
            if let Some(v) = req.get(key).or_else(|| custom.and_then(|a| a[0].get(key))) {
                globals[key] = v.clone()
            }
        }
        let global_aha = parse(&globals, "global_aha", false)?;
        let firewall = parse(&globals, "global_sw", false)? || team == Team::SilverWolf;
        let castorice = parse(&globals, "global_castorice", false)?;
        let base_speed: usize = parse(&globals, "global_aha_base_spd", 94)?;
        if ![94, 106, 108, 110, 112, 114].contains(&base_speed) {
            return Err("Invalid off-team Aha SPD".into());
        }
        let aha_base = if team == Team::Waveflair {
            actors[AHA].base_spd.max(80.)
        } else if global_aha {
            base_speed as f64
        } else {
            80.
        };
        let forced: Vec<Option<usize>> = if req["forced"].is_null() {
            Vec::new()
        } else {
            parse(req, "forced", Vec::new())?
        };
        // Slot 4 is a conditional replay probe. Its public index is the same
        // as the opening histogram. Never inject a summon into the search.
        let probe_flock = team == Team::Waveflair
            && matches!(req["op"].as_str(), Some("replay" | "diagnose" | "resume"));
        let max_slot = if probe_flock { 4 } else { 3 };
        if forced.iter().flatten().any(|&n| n > max_slot) || forced.len() > 512 {
            return Err(format!(
                "Forced hits are ally slots 0–{max_slot} or null, up to 512 entries"
            ));
        }
        if stage.is_some() && !forced.is_empty() {
            return Err("Memory of Chaos requires natural enemy targets".into());
        }
        let tech = parse(req, "use_tech", [true; 4])?;
        let starter: usize = parse(req, "tech_starter", 0)?;
        let dimension: i32 = parse(req, "active_dim_slot", -1)?;
        if !(-1..=3).contains(&dimension) {
            return Err("Invalid active dimension slot".into());
        }
        // Only one Special Dimension survives the opener. The browser can
        // select either when both Techniques are enabled.
        let dimension = if team == Team::Waveflair && tech[AHA] && tech[DAHLIA] {
            match dimension {
                -1 | 3 => 3,
                2 => 2,
                _ => return Err("Choose The Dahlia or Aha for the active Dimension".into()),
            }
        } else if team == Team::Waveflair {
            -1
        } else {
            dimension
        };
        if starter > 3 {
            return Err("Technique starter must be a slot from 0 to 3".into());
        }
        let all_targets = parse(req, "all_targets", false)?;
        let max_av = if stage.is_some() {
            150.
        } else {
            parse(req, "max_av", 300.)?
        };
        if !(0.0..=2000.0).contains(&max_av) {
            return Err("Choose an AV budget from 0 to 2000".into());
        }
        for i in 0..4 {
            let others = actors
                .iter()
                .enumerate()
                .filter(|(j, u)| i != *j && u.planar == 312 && u.elem == actors[i].elem)
                .count();
            actors[i].bonus += 0.10 * others as f64;
        }
        let count = |planar| actors.iter().filter(|a| a.planar == planar).count() as f64;
        let keel = actors
            .iter()
            .filter(|a| a.planar == 310 && a.keel_active)
            .count() as f64
            * 0.10;
        let lushaka = actors[0].base_atk
            * 0.12
            * actors[1..].iter().filter(|u| u.planar == 317).count() as f64;
        let city = count(326) > 0.;
        let diviner = actors.iter().any(|u| u.cavern == 130);
        let sp_cap = if team == Team::SilverWolf && actors[SPARX].lc == 23053 {
            let p = &actors[SPARX].cone;
            5 + (4. * p[1]).min(p[2]) as i32
        } else {
            5
        };
        Ok(Rc::new(Config {
            sp_cap,
            stage,
            elite_energy: elite_energy as f64,
            firewall,
            trace,
            actors,
            team,
            dimension,
            all_targets,
            forced,
            buff,
            max_av,
            tech,
            starter,
            aha_base,
            castorice,
            keel,
            lushaka,
            city,
            diviner,
        }))
    }
}
