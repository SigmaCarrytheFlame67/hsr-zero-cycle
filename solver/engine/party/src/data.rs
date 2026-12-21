//! Static character metadata is shared by every branch in one search.
//! Only the selected level and Light Cone rows survive parsing.
use super::*;

pub(super) fn catalog() -> Result<Value, String> {
    serde_json::from_str(include_str!("../catalog.json")).map_err(|e| e.to_string())
}

pub(super) fn parse<T: serde::de::DeserializeOwned>(
    v: &Value,
    key: &str,
    default: T,
) -> Result<T, String> {
    v.get(key).map_or_else(
        || Ok(default),
        |x| serde_json::from_value(x.clone()).map_err(|_| format!("Invalid {key}")),
    )
}
fn required<T: serde::de::DeserializeOwned>(v: &Value, key: &str) -> Result<T, String> {
    serde_json::from_value(v[key].clone()).map_err(|_| format!("Missing or invalid {key}"))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Elem {
    Physical,
    Fire,
    Wind,
    Ice,
    Quantum,
    Imaginary,
    Lightning,
}
impl Elem {
    fn from(s: &str) -> Result<Self, String> {
        use Elem::*;
        Ok(match s {
            "Physical" => Physical,
            "Fire" => Fire,
            "Wind" => Wind,
            "Ice" => Ice,
            "Quantum" => Quantum,
            "Imaginary" => Imaginary,
            "Lightning" => Lightning,
            _ => return Err("Unsupported element".into()),
        })
    }
    pub(super) fn name(self) -> &'static str {
        use Elem::*;
        match self {
            Physical => "Physical",
            Fire => "Fire",
            Wind => "Wind",
            Ice => "Ice",
            Quantum => "Quantum",
            Imaginary => "Imaginary",
            Lightning => "Lightning",
        }
    }
    pub(super) fn weak(self) -> bool {
        matches!(
            self,
            Self::Physical | Self::Fire | Self::Quantum | Self::Imaginary
        )
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Buff {
    Banana,
    Empire,
    Magic,
}

macro_rules! cone_fields{
    ($($field:ident),+ $(,)?)=>{
        #[derive(Debug,Default,Clone,Copy)]
        pub(super) struct Cone {$(pub $field:f64,)+}
        impl Cone {
            fn read(raw:&Value)->Result<Self,String>{
                let cone=Self{$($field:parse(raw,stringify!($field),0.)?,)+};
                for key in raw.as_object().ok_or("Missing Light Cone data")?.keys(){
                    if !matches!(key.as_str(),$(stringify!($field))|+){
                        return Err(format!("Unmodeled combat effect {key}"))
                    }
                }
                Ok(cone)
            }
        }
    }
}
cone_fields! {
    team_dmg,team_cd,team_cr,team_def_ignore,ult_aa_team,team_start_energy,ult_sp,
    dmg_bonus,skill_dmg,ult_dmg,start_energy,cr_bonus,cd_bonus,def_ignore,attack_energy,hit_energy,
    turn_energy,basic_aa_self,ult_energy,mirage,mirage_ult,umbra_turns,umbra_atk,umbra_count,umbra_vuln,
    redoubt_dmg,redoubt_summon,redoubt_turns,redoubt_heal,redoubt_extra,concert
}

pub(super) struct Unit {
    pub role: Role,
    pub name: String,
    pub path: String,
    pub elem: Elem,
    pub eid: usize,
    pub cone: Cone,
    pub panel_only: bool,
    pub cavern: usize,
    pub planar: usize,
    pub keel_active: bool,
    pub atk: f64,
    pub hp: f64,
    pub defense: f64,
    pub spd: f64,
    pub energy_cap: f64,
    pub aggro: f64,
    pub base_atk: f64,
    pub base_spd: f64,
    pub base_hp: f64,
    pub base_def: f64,
    pub cr: f64,
    pub cd: f64,
    pub bonus: f64,
    pub err: f64,
    pub ehr: f64,
    pub be: f64,
    pub res: f64,
    pub autocast_attack: bool,
    pub healing: f64,
    skills: [Vec<f64>; 64],
    traces: [Vec<f64>; 3],
    ranks: [Vec<f64>; 6],
}
impl Unit {
    pub(super) fn p(&self, id: usize, k: usize) -> f64 {
        self.skills[id][k]
    }
    pub(super) fn trace(&self, id: usize, k: usize) -> f64 {
        self.traces[id - 101][k]
    }
    /// A stepped stat conversion from four consecutive trace parameters.
    pub(super) fn stairs(&self, id: usize, x: f64) -> f64 {
        let (threshold, step, rate, cap) = (
            self.trace(id, 0),
            self.trace(id, 1),
            self.trace(id, 2),
            self.trace(id, 3),
        );
        cap.min(((x - threshold) / step + 1e-8).floor().max(0.) * rate)
    }
    pub(super) fn rank(&self, id: usize, k: usize) -> f64 {
        self.ranks[id - 1][k]
    }
    fn new(raw: &Value, catalog: &Value, db: &Value) -> Result<Self, String> {
        let id = raw["char_id"]
            .as_str()
            .ok_or("Choose a character by char_id")?;
        let role = Role::from_id(id).ok_or_else(|| format!("No kit registered for {id}"))?;
        let base = catalog["units"]
            .as_array()
            .unwrap()
            .iter()
            .find(|v| v["char_id"] == id)
            .ok_or("Missing registered character")?;
        let mut panel = base.clone();
        for (key, value) in raw.as_object().ok_or("Each slot needs a panel")? {
            panel[key] = value.clone();
        }
        let selected = panel["cone_id"].as_str().ok_or("Use a string cone_id")?;
        let cone = catalog["cones"]
            .as_array()
            .unwrap()
            .iter()
            .find(|c| c["cone_id"] == selected)
            .ok_or_else(|| format!("Unsupported Light Cone {selected}"))?;
        if cone["path"] != base["path"] {
            return Err("Choose a Light Cone on the character's Path".into());
        }
        let eid: usize = required(&panel, "eidolon")?;
        let rank: usize = required(&panel, "superimposition")?;
        if eid > 6 || !(1..=5).contains(&rank) {
            return Err("Choose E0–6 and S1–5".into());
        }
        if parse(&panel, "auto_spd", false)? {
            return Err("Run the relic planner before combat for Auto SPD".into());
        }
        let generated: bool = parse(&panel, "generated", false)?;
        let stat = |key: &str, lo: f64, hi: f64| -> Result<f64, String> {
            let value: f64 = required(&panel, key)?;
            if (lo..=hi).contains(&value) {
                Ok(value)
            } else {
                Err(format!("{key} must be in {lo}–{hi}"))
            }
        };
        let pct = |key: &str| stat(key, 0., 2000.).map(|v| v / 100.);
        let set = |key: &str, options: &str| -> Result<usize, String> {
            let val = &panel[key];
            if !catalog[options].as_array().unwrap().contains(val) {
                return Err(format!("Unknown {key}"));
            }
            if val == "mixed" {
                return Ok(0);
            }
            val.as_str()
                .and_then(|v| v.parse().ok())
                .ok_or_else(|| format!("Use a string {key}"))
        };
        let c = &db["actors"][id];
        let l = &db["cones"][selected];
        let base_value = |key: &str| -> Result<f64, String> {
            Ok(required::<f64>(&c["base"], key)? + required::<f64>(&l["base"], key)?)
        };
        let coeff = &c["skills"][if eid >= 5 {
            "5"
        } else if eid >= 3 {
            "3"
        } else {
            "0"
        }];
        let mut skills = std::array::from_fn(|_| Vec::<f64>::new());
        for (key, row) in coeff.as_object().ok_or("Missing skill data")? {
            let index: usize = key.parse().map_err(|_| "Invalid skill ID")?;
            skills[index] =
                serde_json::from_value(row.clone()).map_err(|_| "Invalid skill parameters")?;
        }
        let effect = &l["effects"][rank - 1];
        Ok(Self {
            role,
            name: required(base, "name")?,
            path: required(base, "path")?,
            elem: Elem::from(base["element"].as_str().unwrap())?,
            eid,
            cone: Cone::read(effect)?,
            panel_only: effect.as_object().is_some_and(|v| v.is_empty()),
            cavern: set("cavern_id", "cavern_ids")?,
            planar: set("planar_id", "planar_ids")?,
            keel_active: !generated || pct("res")? >= 0.30 - 1e-8,
            atk: stat("atk", 1., 50000.)?,
            hp: stat("hp", 1., 50000.)?,
            defense: stat("defense", 1., 50000.)?,
            spd: stat("spd", 1., 400.)?,
            energy_cap: required(c, "max_energy")?,
            aggro: required(c, "aggro")?,
            base_atk: base_value("atk")?,
            base_def: base_value("def")?,
            base_hp: base_value("hp")?,
            base_spd: required(&c["base"], "spd")?,
            cr: pct("cr")?,
            cd: pct("cd")?,
            bonus: pct("dmg_bonus")?,
            err: pct("err")?,
            ehr: pct("ehr")?,
            be: pct("be")?,
            res: pct("res")?,
            healing: pct("healing")?,
            skills,
            autocast_attack: required(c, "autocast_attack")?,
            traces: required(c, "traces")?,
            ranks: required(c, "ranks")?,
        })
    }
}

pub(super) struct Config {
    pub moc: Option<moc::Options>,
    pub actors: [Unit; 4],
    pub tech: [bool; 4],
    pub starter: usize,
    pub dimension: Option<usize>,
    pub all_targets: bool,
    pub max_av: f64,
    pub buff: Buff,
    pub forced: Vec<Option<usize>>,
    pub castorice: bool,
    pub keel: f64,
    pub lushaka: f64,
    pub city: bool,
    pub fleet: bool,
    pub timed_gear: bool,
    pub izumo: [bool; 4],
    pub lc_ign: f64,
    pub lc_cr: f64,
    pub lc_cd: f64,
    pub lc_dmg: f64,
}
impl Config {
    pub(super) fn new(req: &Value) -> Result<Rc<Self>, String> {
        if req.get("team").is_some_and(|v| v != "party") {
            return Err("Use the party roster".into());
        }
        let cat = catalog()?;
        let db: Value =
            serde_json::from_str(include_str!("../data.json")).map_err(|e| e.to_string())?;
        let panels = match req.get("units") {
            None => &cat["units"].as_array().unwrap()[..4],
            Some(v) => v
                .as_array()
                .filter(|v| v.len() == 4)
                .ok_or("Choose exactly four characters")?
                .as_slice(),
        };
        let mut actors = Vec::<Unit>::new();
        let mut enabled = [true; 4];
        for (i, row) in panels.iter().enumerate() {
            let unit = Unit::new(row, &cat, &db).map_err(|e| format!("Slot {}. {e}", i + 1))?;
            if actors.iter().any(|u| u.role == unit.role) {
                return Err(format!("{} occupies two slots", unit.name));
            }
            actors.push(unit);
            enabled[i] = parse(row, "use_tech", true)?;
        }
        let mut actors: [Unit; 4] = actors.try_into().map_err(|_| "Expected four actors")?;
        let tech = parse(req, "use_tech", enabled)?;
        let starter: usize = parse(req, "tech_starter", 0)?;
        if starter > 3 {
            return Err("Use a technique starter in slots 0–3".into());
        }
        let dim: i32 = parse(req, "active_dim_slot", -1)?;
        if !(-1..=3).contains(&dim) {
            return Err("Dimension slot must be -1 or 0–3".into());
        }
        let valid_dim =
            |i: usize| tech[i] && matches!(actors[i].role, Role::Welt | Role::Gilgamesh);
        let dimension = if dim < 0 {
            (0..4).find(|&j| valid_dim(j))
        } else if valid_dim(dim as usize) {
            Some(dim as usize)
        } else {
            return Err("Choose an enabled dimension technique".into());
        };
        let max_av = parse(req, "max_av", 300.)?;
        if !(0.0..=2000.0).contains(&max_av) {
            return Err("Choose a budget of 0–2000 AV".into());
        }
        let forced: Vec<Option<usize>> = if req["forced"].is_null() {
            Vec::new()
        } else {
            parse(req, "forced", Vec::new())?
        };
        if forced.len() > 512 || forced.iter().flatten().any(|&v| v > 3) {
            return Err("Choose 0–3 or null for each forced hit".into());
        }
        let moc = moc::Options::read(req, &panels[0])?;
        if moc.is_some() && !forced.is_empty() {
            return Err("Memory of Chaos requires natural enemy targets".into());
        }
        let castorice = parse(
            req,
            "global_castorice",
            parse(&panels[0], "global_castorice", false)?,
        )?;
        let buff = match req.get("buff") {
            None => Buff::Banana,
            Some(v) if v == "banana" => Buff::Banana,
            Some(v) if v == "magic" => Buff::Magic,
            Some(v) if v == "empire" => Buff::Empire,
            _ => return Err("Choose banana, magic or empire".into()),
        };
        let keel = actors
            .iter()
            .filter(|a| a.planar == 310 && a.keel_active)
            .count() as f64
            * 0.1;
        let lushaka = actors[0].base_atk
            * 0.12
            * actors[1..].iter().filter(|a| a.planar == 317).count() as f64;
        // Penacony buffs other characters of the same combat type. The registered
        // kits here use ordinary damage. A future Elation calculation must
        // keep this percentage out of its independent multiplier.
        for i in SLOTS {
            let peers = SLOTS
                .filter(|&j| i != j && actors[j].planar == 312 && actors[i].elem == actors[j].elem)
                .count();
            actors[i].bonus += 0.10 * peers as f64;
        }
        let city = actors.iter().any(|a| a.planar == 326);
        let fleet = actors.iter().any(|u| u.planar == 302);
        let timed_gear = city
            || actors
                .iter()
                .any(|u| matches!(u.cavern, 114 | 121 | 122 | 131) || u.cone.umbra_count > 0.);
        let izumo = std::array::from_fn(|i| {
            actors[i].planar == 314 && (0..4).any(|j| i != j && actors[j].path == actors[i].path)
        });
        let lc_ign = actors.iter().map(|a| a.cone.team_def_ignore).sum();
        let lc_cr = actors.iter().map(|a| a.cone.team_cr).sum();
        let lc_cd = actors.iter().map(|a| a.cone.team_cd).sum();
        let lc_dmg = actors.iter().map(|a| a.cone.team_dmg).sum();
        Ok(Rc::new(Config {
            moc,
            actors,
            tech,
            starter,
            dimension,
            all_targets: parse(req, "all_targets", false)?,
            max_av,
            buff,
            forced,
            castorice,
            keel,
            lushaka,
            city,
            fleet,
            timed_gear,
            izumo,
            lc_ign,
            lc_cr,
            lc_cd,
            lc_dmg,
        }))
    }
}
