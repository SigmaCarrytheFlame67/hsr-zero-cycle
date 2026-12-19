//! Exact King Pom-Pom Difficulty IV (4.7 AS Node 1, stage 420564) simulator
//! for SW999 E2S1 / Yao Guang E1S1 / Sparxie E0S5 Mushy / Pearl E0S5 Mushy.
//!
//! All state is plain `Copy`-friendly structs / fixed arrays for ~100k+ steps/sec per core.

pub const E80: f64 = 7535.107;
pub const BIG_ATK: f64 = 300.0;
pub const BIG_DEF: f64 = 240.0;
pub const BIG_SPD: f64 = 12.0;
pub const BIG_CD: f64 = 0.30;

pub const SW: usize = 0;
pub const YG: usize = 1;
pub const SP: usize = 2;
pub const PE: usize = 3;

pub const BOSS_HP: [f64; 2] = [19_357_998.0, 23_229_598.0];
pub const BOSS_TOUGH: [f64; 2] = [440.0, 770.0];
pub const ANTIBAC_STACKS: [u8; 2] = [2, 4];
pub const ANTIBAC_DR: [f64; 2] = [0.44, 0.22];
pub const POMMY_TRUE: [f64; 2] = [292_835.0, 174_221.0];
pub const BOSS_SPD: f64 = 175.4;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Elem {
    Imaginary = 0,
    Physical = 1,
    Fire = 2,
    Ice = 3,
    Quantum = 4,
}

pub const UNIT_ELEM: [Elem; 4] = [Elem::Imaginary, Elem::Physical, Elem::Fire, Elem::Ice];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum AsBuff {
    Empire,
    Magic,
    Banana,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Action {
    Ult(usize, usize), // (caster, target: meaningful for Pearl Ult)
    Skill,
    Basic,
    Eba,
    SparxieFarm(u8),   // clicks: 0 or 20
    Wait,              // decline casting an available Ult right now
}

#[derive(Clone, Copy, Debug)]
pub struct BuildConfig {
    pub panel_spd: [f64; 4],
    pub as_buff: AsBuff,
    pub tech_archetype: usize,
    pub sp_eagle: bool,
    pub sp_vonwacq: bool,
    pub yg_eagle: bool,
    pub sw_vonwacq: bool,
}

/// Fast deterministic SplitMix64 PRNG (zero external crates).
#[derive(Clone, Copy, Debug)]
pub struct Rng {
    state: u64,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        Self { state: seed.wrapping_add(0x9E37_79B9_7F4A_7C15) }
    }
    #[inline]
    pub fn next_u64(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    #[inline]
    pub fn f64(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 * (1.0 / ((1u64 << 53) as f64))
    }
    #[inline]
    pub fn range(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Add {
    pub elem: Elem,
    pub max_hp: f64,
    pub hp: f64,
    pub ff: bool,
    pub tally: u8,
    pub disheartened: bool,
    pub dead: bool,
    pub gauge: f64,
    pub spd: f64,
}

impl Add {
    fn empty() -> Self {
        Self {
            elem: Elem::Physical,
            max_hp: 0.0,
            hp: 0.0,
            ff: false,
            tally: 0,
            disheartened: false,
            dead: true,
            gauge: 10000.0,
            spd: 158.0,
        }
    }
    fn new(elem: Elem, hp: f64) -> Self {
        Self { elem, max_hp: hp, hp, ff: true, tally: 0, disheartened: false, dead: false, gauge: 10000.0, spd: 158.0 }
    }
}

/// Fixed-capacity ring/array for CB expiry layers (max 8 active stacks).
#[derive(Clone, Copy, Debug)]
pub struct CbLayers {
    pub amt: [i32; 8],
    pub dur: [u8; 8],
    pub len: usize,
}

impl CbLayers {
    fn new() -> Self {
        Self { amt: [0; 8], dur: [0; 8], len: 0 }
    }
    fn total(&self) -> i32 {
        let mut s = 0;
        for i in 0..self.len {
            s += self.amt[i];
        }
        s
    }
    fn push(&mut self, amt: i32, dur: u8) {
        if self.len < 8 {
            self.amt[self.len] = amt;
            self.dur[self.len] = dur;
            self.len += 1;
        } else {
            self.amt[self.len - 1] += amt;
        }
    }
    fn extend_all(&mut self) {
        for i in 0..self.len {
            self.dur[i] = self.dur[i].saturating_add(1);
        }
    }
    fn tick(&mut self) {
        let mut w = 0;
        for i in 0..self.len {
            if self.dur[i] > 1 {
                self.amt[w] = self.amt[i];
                self.dur[w] = self.dur[i] - 1;
                w += 1;
            }
        }
        self.len = w;
    }
}

#[derive(Clone, Copy, Debug)]
pub struct State {
    pub cfg: BuildConfig,
    pub spd: [f64; 4],
    pub aha_spd: f64,
    pub rng: Rng,

    pub gauge: [f64; 4],
    pub aha_gauge: f64,
    pub boss_gauge: f64,
    pub av: f64,

    pub sp: i32,
    pub thrill: i32,
    pub points: i32,
    pub punchline_total: i32,
    pub pommy: i32,
    pub energy: [f64; 4],
    pub mmr: i32,
    pub god: i32,
    pub e2_bank: i32,
    pub e2_given: i32,
    pub city_ready: bool,
    pub city_basics: u8,
    pub box_rate: f64,
    pub item_weights: [f64; 3],
    pub ruinous_sw_ready: bool,

    pub cb_layers: [CbLayers; 3], // SW, YG, SP
    pub pearl_cb: i32,
    pub pearl_turn_cb: i32,
    pub temp_cb_unit: i8,
    pub temp_cb_amt: i32,
    pub temp_pl_amt: i32,

    pub zone: u8,
    pub fortune: u8,
    pub diviner: bool,
    pub converging: bool,
    pub respen: [u8; 4],
    pub woe: u8,
    pub mushy_stacks: u8,
    pub mushy_timer: u8,
    pub pearl_proc: [bool; 4],
    pub learn: u8,
    pub archetype: usize,
    pub firewall: i8,

    // Extra turn queue (max 8): (unit, is_pearl_extra)
    pub extras: [(u8, bool); 8],
    pub extras_len: usize,
    pub pending_instants: [i32; 4],
    pub pending_instants_len: usize,
    pub pending_pommy: i32,

    // Turn decision state
    pub active_unit: i8,     // -1 if between turns (waiting on instant/extra/AV), else 0..3
    pub active_extra: bool,
    pub active_pearl_extra: bool,
    pub ults_declined_mask: u8, // bitmask of units declined at current decision point

    // Encounter
    pub phase: usize, // 0 = P1, 1 = P2
    pub boss_hp: f64,
    pub boss_tough: f64,
    pub stacks: u8,
    pub steam_wash: bool,
    pub broken: bool,
    pub duty_prep_used: bool,
    pub duty_prep_active: bool,
    pub adds: [Add; 4],
    pub add_count: usize,
    pub cleared: bool,
}

#[inline]
fn def_mult(ignore: f64) -> f64 {
    let a = 1000.0;
    let d = 1100.0 * (1.0 - ignore).max(0.0);
    a / (a + d)
}

#[inline]
fn punchline_mult(p: i32) -> f64 {
    let pf = p as f64;
    1.0 + 5.0 * pf / (pf + 240.0)
}

impl State {
    pub fn new(cfg: BuildConfig, seed: u64) -> Self {
        let spd = [
            cfg.panel_spd[0] + BIG_SPD,
            cfg.panel_spd[1] + BIG_SPD,
            cfg.panel_spd[2] + BIG_SPD,
            cfg.panel_spd[3] + BIG_SPD,
        ];
        let mut s_sorted = spd;
        s_sorted.sort_by(|a, b| b.partial_cmp(a).unwrap());
        let aha_spd = 80.0
            + 0.20 * s_sorted[0]
            + 0.10 * s_sorted[1]
            + 0.05 * s_sorted[2]
            + 0.025 * s_sorted[3];

        let mut s = Self {
            cfg,
            spd,
            aha_spd,
            rng: Rng::new(seed),
            gauge: [
                if cfg.sw_vonwacq { 6000.0 } else { 10000.0 },
                6000.0,
                if cfg.sp_vonwacq { 6000.0 } else { 10000.0 },
                6000.0,
            ],
            aha_gauge: 10000.0,
            boss_gauge: 10000.0,
            av: 0.0,
            sp: 5,
            thrill: 0,
            points: 0,
            punchline_total: 0,
            pommy: 0,
            energy: [0.0, 105.0, 80.0, 90.0],
            mmr: 0,
            god: 0,
            e2_bank: 0,
            e2_given: 0,
            city_ready: true,
            city_basics: 0,
            box_rate: 1.0,
            item_weights: [1.0, 1.0, 1.0],
            ruinous_sw_ready: false,
            cb_layers: [CbLayers::new(), CbLayers::new(), CbLayers::new()],
            pearl_cb: 20,
            pearl_turn_cb: 0,
            temp_cb_unit: -1,
            temp_cb_amt: 0,
            temp_pl_amt: 0,
            zone: 3,
            fortune: 3,
            diviner: false,
            converging: false,
            respen: [0; 4],
            woe: 0,
            mushy_stacks: 0,
            mushy_timer: 0,
            pearl_proc: [false; 4],
            learn: 2,
            archetype: cfg.tech_archetype,
            firewall: cfg.tech_archetype as i8,
            extras: [(0, false); 8],
            extras_len: 0,
            pending_instants: [0; 4],
            pending_instants_len: 0,
            pending_pommy: 0,
            active_unit: -1,
            active_extra: false,
            active_pearl_extra: false,
            ults_declined_mask: 0,
            phase: 0,
            boss_hp: BOSS_HP[0],
            boss_tough: BOSS_TOUGH[0],
            stacks: ANTIBAC_STACKS[0],
            steam_wash: true,
            broken: false,
            duty_prep_used: false,
            duty_prep_active: false,
            adds: [Add::empty(); 4],
            add_count: 0,
            cleared: false,
        };
        s.spawn_phase(0);
        // Opening techniques: +20 CB each, +4 PL, YG Tech (+3 PL, +30 E).
        // Funky Munch Bean (99 CB Top Loot Box) ONLY triggers if entering combat on SW999!
        for u in [SW, YG, SP] {
            s.gain_cb(u, 20, false);
        }
        s.gain_punchline(4, false);
        if cfg.tech_archetype == SW {
            s.top_loot_box(false, Some(99));
        }
        s.gain_punchline(3, false);
        s.gain_energy(YG, 30.0, 0.0);
        s.resolve_triggers();
        s
    }

    fn spawn_phase(&mut self, phase: usize) {
        self.phase = phase;
        self.boss_hp = BOSS_HP[phase];
        self.boss_tough = BOSS_TOUGH[phase];
        self.stacks = ANTIBAC_STACKS[phase];
        self.steam_wash = true;
        self.broken = false;
        self.duty_prep_used = false;
        self.duty_prep_active = false;
        self.boss_gauge = 10000.0;
        if phase == 0 {
            self.adds[0] = Add::new(Elem::Physical, 2_350_000.0);
            self.adds[1] = Add::new(Elem::Fire, 2_350_000.0);
            self.add_count = 2;
        } else {
            self.adds[0] = Add::new(Elem::Physical, 2_350_000.0);
            self.adds[1] = Add::new(Elem::Fire, 2_350_000.0);
            self.adds[2] = Add::new(Elem::Quantum, 2_050_000.0);
            self.adds[3] = Add::new(Elem::Imaginary, 2_050_000.0);
            self.add_count = 4;
        }
    }

    #[inline]
    pub fn cb(&self, u: usize) -> i32 {
        if u == PE {
            return self.pearl_cb;
        }
        let mut t = self.cb_layers[u].total();
        if self.temp_cb_unit == u as i8 {
            t += self.temp_cb_amt;
        }
        t
    }

    fn gain_cb(&mut self, u: usize, amt: i32, temp: bool) {
        if amt <= 0 {
            return;
        }
        if u == PE {
            self.pearl_cb = (self.pearl_cb + amt).min(50);
            return;
        }
        if temp {
            self.temp_cb_unit = u as i8;
            self.temp_cb_amt += amt;
        } else {
            let dur = if u == YG { 3 } else { 2 };
            self.cb_layers[u].push(amt, dur);
        }
    }

    fn push_extra(&mut self, u: usize, is_pearl: bool) {
        if self.extras_len < 8 {
            self.extras[self.extras_len] = (u as u8, is_pearl);
            self.extras_len += 1;
        }
    }

    fn pop_extra(&mut self) -> Option<(usize, bool)> {
        if self.extras_len == 0 {
            return None;
        }
        let res = self.extras[0];
        for i in 1..self.extras_len {
            self.extras[i - 1] = self.extras[i];
        }
        self.extras_len -= 1;
        Some((res.0 as usize, res.1))
    }

    fn gain_mmr(&mut self, amt: i32) {
        if amt <= 0 {
            return;
        }
        let before = self.mmr;
        self.mmr = (self.mmr + amt).min(300);
        let delta = self.mmr - before;
        if self.god > 0 && delta > 0 {
            self.e2_bank += delta;
            while self.e2_bank >= 120 * (self.e2_given + 1) {
                self.e2_given += 1;
                self.god += 1;
                self.push_extra(SW, false);
            }
        }
    }

    fn gain_punchline(&mut self, n: i32, temp: bool) {
        if n <= 0 {
            return;
        }
        self.points += n;
        self.punchline_total += n;
        self.pommy += n;
        if temp {
            self.temp_pl_amt += n;
        } else {
            self.gain_mmr(n);
        }
    }

    fn gain_energy(&mut self, u: usize, base: f64, fixed: f64) {
        if u == SW {
            return;
        }
        let cap = if u == SP { 160.0 } else { 180.0 };
        let mut err = match u {
            YG | PE => 1.0 + 0.1944 + 0.05,
            SP => 1.0 + if self.cfg.sp_vonwacq { 0.05 } else { 0.0 },
            _ => 1.0,
        };
        if u == YG && self.fortune > 0 {
            err += 0.12;
        }
        self.energy[u] = (self.energy[u] + base * err + fixed).min(cap);
    }

    fn boss_weakness_protected(&self) -> bool {
        if self.duty_prep_active {
            return true;
        }
        for i in 0..self.add_count {
            if !self.adds[i].dead && self.adds[i].ff {
                return true;
            }
        }
        false
    }

    fn boss_immune(&self, elem: Elem) -> bool {
        for i in 0..self.add_count {
            if !self.adds[i].dead && self.adds[i].ff && self.adds[i].elem == elem {
                return true;
            }
        }
        false
    }

    fn live_targets(&self) -> ([i8; 5], usize) {
        let mut out = [-1i8; 5]; // 0 = boss, 1..=4 = add index + 1
        let mut n = 0;
        if self.boss_hp > 0.0 {
            out[n] = 0;
            n += 1;
        }
        for i in 0..self.add_count {
            if !self.adds[i].dead {
                out[n] = (i + 1) as i8;
                n += 1;
            }
        }
        (out, n)
    }

    fn elation_stat(&self, u: usize) -> f64 {
        let magic = if self.cfg.as_buff == AsBuff::Magic { 0.60 } else { 0.0 };
        let div = if self.diviner && !self.cfg.yg_eagle { 0.10 } else { 0.0 };
        let yg_direct = 0.10 + 0.30 + ((self.spd[YG] - 120.0).floor().min(200.0).max(0.0)) * 0.01 + div + magic;
        if u == YG {
            return yg_direct * if self.zone > 0 { 1.20 } else { 1.0 };
        }
        let zone_share = if self.zone > 0 { 0.20 * yg_direct } else { 0.0 };
        let own = match u {
            SW => {
                let punk = if self.cfg.sw_vonwacq { 0.0 } else { 0.08 };
                let spd_el = if self.spd[SW] >= 160.0 {
                    0.50 + ((self.spd[SW] - 160.0).floor().min(100.0)) * 0.02
                } else {
                    0.0
                };
                0.10 + punk + spd_el
            }
            SP => {
                let atk = 2055.0 + BIG_ATK;
                0.28 + 0.20 + (((atk - 2000.0) / 100.0).floor() * 0.05).min(0.80).max(0.0)
            }
            _ => 0.30, // Pearl DEF 1771 < 2400 -> 0.10 trace + 0.20 Mushy
        };
        own + div + magic + zone_share
    }

    fn crit_stats(&self, u: usize) -> (f64, f64) {
        let (base_cr, base_cd) = match u {
            SW => (0.661, 2.195),
            YG => (0.710, 0.798),
            SP => (0.805, 1.641),
            _ => (0.108, 0.558),
        };
        let mut cr = base_cr + if self.fortune > 0 { 0.10 } else { 0.0 };
        let mut cd = base_cd + BIG_CD + if self.fortune > 0 { 0.30 } else { 0.0 };
        cd += (0.08 * self.points as f64).min(0.80);
        if self.converging && !self.cfg.sp_vonwacq {
            cd += 0.12;
        }
        if u == SW {
            if !self.cfg.sw_vonwacq {
                cd += 0.32;
            }
            let need = ((1.0_f64 - cr) / 0.004 - 1e-9).ceil().max(0.0) as i32;
            let used = self.mmr.min(need);
            cr = (cr + 0.004 * used as f64).min(1.0);
            cd += 0.008 * (self.mmr - used) as f64;
        } else if u == YG {
            if !self.cfg.yg_eagle {
                cr += if self.cfg.panel_spd[YG] >= 160.0 { 0.18 } else if self.cfg.panel_spd[YG] >= 120.0 { 0.10 } else { 0.0 };
            }
            cd += 0.60;
        } else if u == SP && self.cfg.sp_eagle {
            cd -= 0.16;
        }
        (cr.min(1.0), cd)
    }

    fn roll_crit(&mut self, u: usize) -> f64 {
        let (cr, cd) = self.crit_stats(u);
        if cr >= 1.0 || self.rng.f64() < cr { 1.0 + cd } else { 1.0 }
    }

    #[allow(clippy::too_many_arguments)]
    fn deal_hit(
        &mut self,
        unit: usize,
        target: i8,
        coef: f64,
        is_elation: bool,
        elem: Elem,
        pts_override: Option<i32>,
        original: f64,
        merry: f64,
        is_skill: bool,
        is_ult: bool,
        stat_unit: usize,
        tough_dmg: f64,
    ) -> f64 {
        let (res, dr, mut vuln, tough_mult) = if target == 0 {
            if self.boss_hp <= 0.0 || self.boss_immune(elem) {
                return 0.0;
            }
            let r = match elem {
                Elem::Physical | Elem::Fire | Elem::Quantum | Elem::Imaginary => 0.0,
                Elem::Ice => 0.60,
            };
            let sg = if self.broken { 0.0 } else { 0.50 };
            let ab = ANTIBAC_DR[self.phase] * (self.stacks as f64);
            let dr = 1.0 - (1.0 - sg) * (1.0 - ab);
            let v = (if self.woe > 0 { 0.16 } else { 0.0 })
                + (if self.god > 0 { 0.20 } else { 0.0 })
                + (if self.broken { 1.00 } else { 0.0 });
            let tm = if self.broken || (self.phase == 1 && !self.steam_wash) { 1.0 } else { 0.9 };
            (r, dr, v, tm)
        } else {
            let a = self.adds[(target - 1) as usize];
            if a.dead || (a.ff && a.elem == elem) {
                return 0.0;
            }
            let r = (if a.elem == elem { 0.80 } else { 0.0 })
                - (if a.disheartened && a.elem == elem { 0.60 } else { 0.0 });
            let dr = if a.ff { 0.75 } else { 0.0 };
            let v = (if self.woe > 0 { 0.16 } else { 0.0 })
                + (if self.god > 0 { 0.20 } else { 0.0 })
                + (if a.disheartened { 0.30 } else { 0.0 });
            (r, dr, v, 0.9)
        };

        let res_pen = if self.respen[stat_unit] > 0 { 0.20 } else { 0.0 };
        let crit_m = self.roll_crit(stat_unit);

        let dmg = if is_elation {
            vuln += 0.15 + if self.mushy_timer > 0 { 0.10 * (self.mushy_stacks as f64) } else { 0.0 };
            let mut ign = 0.20; // YG E1
            if stat_unit == SW || (stat_unit == SP && !self.cfg.sp_eagle) {
                ign += 0.10 + ((self.punchline_total / 5).min(10) as f64) * 0.01;
            }
            if stat_unit == SW {
                ign += 0.20;
            }
            let pts = pts_override.unwrap_or_else(|| self.cb(stat_unit));
            let el = self.elation_stat(stat_unit);
            E80 * coef
                * original
                * crit_m
                * (1.0 + el)
                * punchline_mult(pts)
                * (1.0 + merry)
                * def_mult(ign)
                * (1.0 - (res - res_pen))
                * (1.0 + vuln)
                * (1.0 - dr)
                * tough_mult
        } else {
            if is_skill {
                vuln += 0.25;
            }
            let boost = if self.cfg.as_buff == AsBuff::Banana && (is_skill || is_ult) { 0.50 } else { 0.0 };
            let base = match stat_unit {
                SW => 1500.0 + BIG_ATK,
                YG => 1800.0 + BIG_ATK,
                SP => 2055.0 + BIG_ATK,
                _ => 1531.0 + BIG_DEF,
            };
            base * coef
                * original
                * crit_m
                * (1.0 + boost)
                * def_mult(0.0)
                * (1.0 - (res - res_pen))
                * (1.0 + vuln)
                * (1.0 - dr)
                * tough_mult
        };

        let boss_weak = matches!(elem, Elem::Physical | Elem::Fire | Elem::Quantum | Elem::Imaginary);
        self.apply_dmg(target, dmg, if target == 0 && boss_weak { tough_dmg } else { 0.0 }, false);
        let _ = unit;
        dmg
    }

    fn apply_dmg(&mut self, target: i8, dmg: f64, tough_dmg: f64, bypass_wp: bool) {
        if target == 0 {
            if self.boss_hp <= 0.0 {
                return;
            }
            self.boss_hp = (self.boss_hp - dmg).max(0.0);
            if tough_dmg > 0.0 && !self.broken && (bypass_wp || !self.boss_weakness_protected()) {
                self.boss_tough = (self.boss_tough - tough_dmg).max(0.0);
                if self.boss_tough <= 1e-6 {
                    self.break_boss();
                }
            }
            if self.phase == 1
                && !self.steam_wash
                && !self.broken
                && !self.duty_prep_used
                && self.boss_hp > 0.0
                && self.boss_hp <= 0.50 * BOSS_HP[1]
            {
                self.duty_prep_used = true;
                self.duty_prep_active = true;
            }
        } else {
            let idx = (target - 1) as usize;
            if self.adds[idx].dead {
                return;
            }
            self.adds[idx].hp = (self.adds[idx].hp - dmg).max(0.0);
            if self.adds[idx].hp <= 0.0 {
                self.adds[idx].dead = true;
                self.adds[idx].ff = false;
                self.converging = true;
                self.pending_pommy += 1;
            }
        }
    }

    fn break_boss(&mut self) {
        self.broken = true;
        self.duty_prep_active = false;
        self.boss_gauge = 150.0 * BOSS_SPD;
        self.energy[YG] = 180.0;
        self.energy[SP] = 160.0;
        self.energy[PE] = 180.0;
        if self.mmr < 60 {
            self.mmr = 60;
        }
        self.ruinous_sw_ready = true;
    }

    fn tally_adds(&mut self, targets: &[i8], elation_atk: bool) {
        let inc = if elation_atk { 2 } else { 1 };
        for &t in targets {
            if t > 0 {
                let a = &mut self.adds[(t - 1) as usize];
                if !a.dead && a.ff {
                    a.tally += inc;
                    if a.tally >= 16 {
                        a.ff = false;
                        a.disheartened = true;
                        a.hp = (a.hp - 0.30 * a.max_hp).max(1.0);
                    }
                }
            }
        }
    }

    fn post_attack_procs(&mut self, unit: usize, targets: &[i8], spent_sp: bool) {
        if self.pearl_proc[unit] && !targets.is_empty() {
            self.pearl_proc[unit] = false;
            let pts = self.cb(unit);
            if pts > 0 {
                for &t in targets {
                    self.deal_hit(unit, t, 0.40, true, UNIT_ELEM[unit], Some(pts), 1.0, 0.0, false, false, unit, 0.0);
                }
            }
        }
        let yg_cb = self.cb(YG);
        if yg_cb > 0 && !targets.is_empty() {
            let n_boon = if spent_sp { 2 } else { 1 };
            let su = if self.elation_stat(unit) >= self.elation_stat(YG) { unit } else { YG };
            for _ in 0..n_boon {
                let mut live = [0i8; 5];
                let mut ln = 0;
                for &t in targets {
                    let ok = if t == 0 { self.boss_hp > 0.0 } else { !self.adds[(t - 1) as usize].dead };
                    if ok {
                        live[ln] = t;
                        ln += 1;
                    }
                }
                if ln == 0 {
                    break;
                }
                let tgt = live[self.rng.range(ln)];
                self.deal_hit(unit, tgt, 0.20, true, UNIT_ELEM[unit], Some(yg_cb), 1.0, 0.0, false, false, su, 0.0);
            }
        }
    }

    fn resolve_triggers(&mut self) {
        while (self.pommy >= 80 || self.pending_pommy > 0) && self.boss_hp > 0.0 {
            if self.pending_pommy > 0 {
                self.pending_pommy -= 1;
            } else {
                self.pommy -= 80;
            }
            self.apply_dmg(0, POMMY_TRUE[self.phase], 100.0, true);
            if self.stacks > 0 {
                self.stacks -= 1;
                if self.stacks == 0 {
                    let exit_dmg = (0.10 * BOSS_HP[self.phase]).floor();
                    self.apply_dmg(0, exit_dmg, 0.0, false);
                    self.steam_wash = false;
                }
            }
        }
        if self.boss_hp <= 0.0 {
            if self.phase == 0 {
                self.spawn_phase(1);
            } else {
                self.cleared = true;
            }
        }
    }

    fn top_loot_box(&mut self, embedded: bool, fixed_cb: Option<i32>) {
        let (live, ln) = self.live_targets();
        if ln == 0 {
            return;
        }
        let mut w = self.item_weights;
        w[1] *= if self.sp <= 1 { 10.0 } else if self.sp >= 5 { 0.001 } else if self.sp >= 4 { 0.1 } else { 1.0 };
        w[2] *= if self.mmr < 60 { 10.0 } else if self.mmr >= 300 { 0.001 } else if self.mmr >= 120 { 0.1 } else { 1.0 };
        let r = self.rng.f64() * (w[0] + w[1] + w[2]);
        let item = if r < w[0] { 0 } else if r < w[0] + w[1] { 1 } else { 2 };
        self.item_weights = [1.0, 1.0, 1.0];
        self.item_weights[item] = 0.01 * w[item];

        let orig = 1.0 + if embedded { 0.15 * ((self.mmr / 60).min(2) as f64) } else { 0.0 };
        let pts = fixed_cb.unwrap_or_else(|| self.cb(SW));
        let coef = 0.90 / (ln as f64);
        let mut total = 0.0;
        for i in 0..ln {
            total += self.deal_hit(SW, live[i], coef, true, Elem::Imaginary, Some(pts), orig, 0.0, false, false, SW, if embedded { 0.0 } else { 10.0 });
        }
        if item == 0 && total > 0.0 {
            let (l2, ln2) = self.live_targets();
            if ln2 > 0 {
                let mut hi = l2[0];
                let mut hi_hp = if hi == 0 { self.boss_hp } else { self.adds[(hi - 1) as usize].hp };
                for i in 1..ln2 {
                    let t = l2[i];
                    let hp = if t == 0 { self.boss_hp } else { self.adds[(t - 1) as usize].hp };
                    if hp > hi_hp {
                        hi = t;
                        hi_hp = hp;
                    }
                }
                self.apply_dmg(hi, 0.20 * total, 0.0, false);
            }
        } else if item == 1 {
            self.sp = (self.sp + 2).min(5);
        } else {
            self.gain_punchline(3, false);
        }
        if !embedded {
            self.tally_adds(&live[..ln], true);
            self.post_attack_procs(SW, &live[..ln], false);
        }
    }

    fn sp_trigger_box(&mut self) {
        if self.god > 0 && self.cb(SW) > 0 && (self.box_rate >= 1.0 || self.rng.f64() < self.box_rate) {
            self.box_rate *= 0.2;
            self.top_loot_box(false, None);
            self.resolve_triggers();
        }
    }

    fn sw_eba(&mut self) {
        let pts = self.cb(SW);
        let is_el = pts > 0;
        let mut orig = 1.0 + 0.15 * ((self.mmr / 60).min(2) as f64);
        for n_bounces in [33usize, 33, 34] {
            let (live, ln) = self.live_targets();
            if ln == 0 {
                break;
            }
            if ln == 1 {
                let t = live[0];
                let td = if t == 0 { 10.0 } else { 0.0 };
                self.deal_hit(SW, t, 0.024 * (n_bounces as f64), is_el, Elem::Imaginary, Some(pts), orig, 0.0, false, false, SW, td);
            } else {
                let mut counts = [0usize; 5];
                for _ in 0..n_bounces {
                    counts[self.rng.range(ln)] += 1;
                }
                for i in 0..ln {
                    if counts[i] > 0 {
                        let t = live[i];
                        let td = if t == 0 { 10.0 * (counts[i] as f64) / (n_bounces as f64) } else { 0.0 };
                        self.deal_hit(SW, t, 0.024 * (counts[i] as f64), is_el, Elem::Imaginary, Some(pts), orig, 0.0, false, false, SW, td);
                    }
                }
            }
            self.top_loot_box(true, None);
            orig = 1.0 + 0.15 * ((self.mmr / 60).min(2) as f64);
            self.resolve_triggers();
            if self.cleared {
                return;
            }
        }
        let (live, ln) = self.live_targets();
        if ln > 0 {
            let coef = 1.0 / (ln as f64);
            for i in 0..ln {
                self.deal_hit(SW, live[i], coef, is_el, Elem::Imaginary, Some(pts), orig, 0.0, false, false, SW, 0.0);
            }
            self.tally_adds(&live[..ln], is_el);
            self.post_attack_procs(SW, &live[..ln], false);
            self.resolve_triggers();
        }
        self.god -= 1;
        if !self.city_ready {
            self.city_basics += 1;
            if self.city_basics >= 3 {
                self.city_ready = true;
                self.city_basics = 0;
            }
        }
        if self.god <= 0 {
            self.god = 0;
            self.mmr = (0.20 * self.mmr as f64) as i32;
            self.e2_bank = 0;
            self.e2_given = 0;
        }
    }

    fn do_instant(&mut self, fixed: i32) {
        let n = if fixed > 0 { fixed } else { self.points };
        if fixed == 0 {
            self.points = 0;
            self.aha_gauge = 10000.0;
        }
        self.pearl_proc = [true; 4];
        self.mushy_stacks = self.mushy_stacks.max(1);
        self.mushy_timer = 2;
        self.gain_energy(PE, 5.0, 0.0);

        self.diviner = true;
        self.woe = 3;
        let (live, ln) = self.live_targets();
        if ln > 0 {
            for i in 0..ln {
                self.deal_hit(YG, live[i], 1.00, true, Elem::Physical, Some(n), 1.0, 0.0, false, false, YG, 15.0);
            }
            for _ in 0..5 {
                let (lv, lvn) = self.live_targets();
                if lvn == 0 {
                    break;
                }
                let t = lv[self.rng.range(lvn)];
                self.deal_hit(YG, t, 0.20, true, Elem::Physical, Some(n), 1.0, 0.0, false, false, YG, 5.0);
            }
            self.tally_adds(&live[..ln], true);
            self.post_attack_procs(YG, &live[..ln], false);
        }
        self.sp = (self.sp + 1).min(5);
        self.gain_energy(YG, 5.0, 0.0);
        self.resolve_triggers();
        if self.cleared {
            return;
        }

        self.mushy_stacks = 2;
        self.mushy_timer = 2;
        let (live, ln) = self.live_targets();
        if ln > 0 {
            for i in 0..ln {
                self.deal_hit(SP, live[i], 0.50, true, Elem::Fire, Some(n), 1.0, 0.0, false, false, SP, 10.0);
            }
            for _ in 0..20 {
                let (lv, lvn) = self.live_targets();
                if lvn == 0 {
                    break;
                }
                let t = lv[self.rng.range(lvn)];
                self.deal_hit(SP, t, 0.25, true, Elem::Fire, Some(n), 1.0, 0.0, false, false, SP, 1.5);
            }
            self.tally_adds(&live[..ln], true);
            self.post_attack_procs(SP, &live[..ln], false);
        }
        self.thrill += 2;
        self.gain_energy(SP, 5.0, 0.0);
        self.resolve_triggers();
        if self.cleared {
            return;
        }

        let mut merry = 0.0;
        if self.cfg.as_buff == AsBuff::Empire {
            self.gain_punchline(10, false);
            merry = 0.20;
        }
        if self.god > 0 {
            let (live, ln) = self.live_targets();
            for _ in 0..6 {
                let (lv, lvn) = self.live_targets();
                if lvn == 0 {
                    break;
                }
                let t = lv[self.rng.range(lvn)];
                self.deal_hit(SW, t, 0.90, true, Elem::Imaginary, Some(n), 1.0, merry, false, false, SW, 5.0);
            }
            if ln > 0 {
                self.tally_adds(&live[..ln], true);
                self.post_attack_procs(SW, &live[..ln], false);
            }
            self.box_rate = 1.0;
        } else {
            self.gain_mmr(15);
        }
        self.gain_mmr((if n >= 20 { 20 } else { 0 }) + (if n >= 40 { 20 } else { 0 }));
        for u in 0..4 {
            self.gain_cb(u, n, false);
        }
        if fixed == 0 {
            self.gain_punchline(4, false);
        }
        self.resolve_triggers();
    }

    pub fn can_ult(&self, u: usize) -> bool {
        if (self.ults_declined_mask & (1 << u)) != 0 {
            return false;
        }
        match u {
            SW => self.god == 0 && (self.mmr >= 60 || self.ruinous_sw_ready),
            YG => self.energy[YG] >= 180.0 - 1e-6,
            SP => self.energy[SP] >= 160.0 - 1e-6,
            _ => self.energy[PE] >= 180.0 - 1e-6,
        }
    }

    fn cast_ult(&mut self, u: usize, target: usize) {
        self.ults_declined_mask = 0;
        let ban = if self.cfg.as_buff == AsBuff::Banana { 10 } else { 0 };
        match u {
            SW => {
                self.ruinous_sw_ready = false;
                self.god = 3;
                self.box_rate = 1.0;
                if self.respen[SW] > 0 {
                    self.respen[SW] += 1;
                }
                self.cb_layers[SW].extend_all();
                self.e2_bank = self.mmr;
                self.e2_given = 0;
                self.gain_mmr(20);
                if self.city_ready {
                    self.city_ready = false;
                    self.gain_punchline(20, false);
                }
                if ban > 0 {
                    self.gain_punchline(ban, false);
                }
                self.gauge[SW] = 0.0;
                if self.firewall == SW as i8 {
                    self.gain_energy(PE, 0.0, 90.0);
                    self.firewall = -1;
                }
            }
            YG => {
                self.fortune = 3;
                self.energy[YG] = 0.0;
                self.gain_energy(YG, 5.0, 0.0);
                self.respen = [3; 4];
                self.gain_punchline(5 + ban, false);
                if self.firewall == YG as i8 {
                    self.gain_energy(PE, 0.0, 90.0);
                    self.firewall = -1;
                }
                if self.cfg.yg_eagle {
                    self.gauge[YG] = (self.gauge[YG] - 2500.0).max(0.0);
                }
                if self.pending_instants_len < 4 {
                    self.pending_instants[self.pending_instants_len] = 40;
                    self.pending_instants_len += 1;
                }
            }
            SP => {
                self.energy[SP] = 0.0;
                self.gain_energy(SP, 5.0, 0.0);
                self.gain_punchline(10 + ban, false);
                self.thrill += 4;
                if self.cfg.sp_eagle {
                    self.gauge[SP] = (self.gauge[SP] - 2500.0).max(0.0);
                }
                if self.firewall == SP as i8 {
                    self.gain_energy(PE, 0.0, 90.0);
                    self.firewall = -1;
                }
                let (live, ln) = self.live_targets();
                if ln > 0 {
                    let atk_coef = 0.60 * self.elation_stat(SP) + 0.50;
                    let pts = self.cb(SP);
                    for i in 0..ln {
                        self.deal_hit(SP, live[i], atk_coef, false, Elem::Fire, None, 1.0, 0.0, false, true, SP, 20.0);
                        if pts > 0 {
                            self.deal_hit(SP, live[i], 0.48, true, Elem::Fire, Some(pts), 1.0, 0.0, false, false, SP, 0.0);
                        }
                    }
                    self.tally_adds(&live[..ln], pts > 0);
                    self.post_attack_procs(SP, &live[..ln], false);
                }
            }
            _ => {
                self.energy[PE] = 0.0;
                self.gain_energy(PE, 5.0, 0.0);
                self.gain_cb(PE, 20, false);
                self.archetype = target;
                self.firewall = target as i8;
                self.learn = 3;
                self.gauge[PE] = (self.gauge[PE] - 2500.0).max(0.0);
                if ban > 0 {
                    self.gain_punchline(ban, false);
                }
                self.push_extra(target, true);
            }
        }
        self.resolve_triggers();
    }

    fn start_turn(&mut self, u: usize, extra: bool, is_pearl_extra: bool) {
        if !extra {
            if u == YG && self.zone > 0 {
                self.zone -= 1;
            }
            if u == PE {
                self.pearl_turn_cb = 0;
            }
            self.gauge[u] = 10000.0;
        }
        if self.pearl_turn_cb < 50 {
            self.gain_cb(PE, 5, false);
            self.pearl_turn_cb += 5;
        }
        if extra && is_pearl_extra {
            self.gain_cb(u, 30, true);
            self.gain_punchline(60, true);
            self.resolve_triggers();
        }
    }

    fn end_turn(&mut self, u: usize, extra: bool) {
        if extra {
            if self.temp_cb_unit == u as i8 {
                self.temp_cb_unit = -1;
                self.temp_cb_amt = 0;
                self.points = (self.points - self.temp_pl_amt).max(0);
                self.temp_pl_amt = 0;
            }
            return;
        }
        if u != PE {
            self.cb_layers[u].tick();
        }
        if self.respen[u] > 0 {
            self.respen[u] -= 1;
        }
        if u == YG && self.fortune > 0 {
            self.fortune -= 1;
        }
    }

    /// Advance automatic events (pending Instants, Boss/Add turns, AV) until a player decision is required.
    pub fn settle(&mut self, max_av: f64) {
        loop {
            if self.cleared || self.av >= max_av {
                return;
            }
            if self.pending_instants_len > 0 {
                let pl = self.pending_instants[0];
                for i in 1..self.pending_instants_len {
                    self.pending_instants[i - 1] = self.pending_instants[i];
                }
                self.pending_instants_len -= 1;
                self.do_instant(pl);
                self.ults_declined_mask = 0;
                continue;
            }
            // If any undeclined Ult is available, pause for player decision (cast or Wait)
            if self.can_ult(SW) || self.can_ult(YG) || self.can_ult(SP) || self.can_ult(PE) {
                return;
            }
            // If an active unit turn is already open, pause for turn action
            if self.active_unit >= 0 {
                return;
            }
            // Otherwise pop extra turn if queued
            if let Some((u, is_pearl)) = self.pop_extra() {
                self.active_unit = u as i8;
                self.active_extra = true;
                self.active_pearl_extra = is_pearl;
                self.ults_declined_mask = 0;
                self.start_turn(u, true, is_pearl);
                return;
            }
            // Advance AV to next scheduled event
            let mut best_dt = f64::INFINITY;
            let mut kind = 0u8; // 0=ally, 1=aha, 2=boss, 3=add
            let mut eid = 0usize;
            for u in 0..4 {
                let dt = self.gauge[u] / self.spd[u];
                if dt < best_dt {
                    best_dt = dt;
                    kind = 0;
                    eid = u;
                }
            }
            let dt_aha = self.aha_gauge / self.aha_spd;
            if dt_aha < best_dt {
                best_dt = dt_aha;
                kind = 1;
            }
            let dt_boss = self.boss_gauge / BOSS_SPD;
            if dt_boss < best_dt {
                best_dt = dt_boss;
                kind = 2;
            }
            for i in 0..self.add_count {
                if !self.adds[i].dead {
                    let dt = self.adds[i].gauge / self.adds[i].spd;
                    if dt < best_dt {
                        best_dt = dt;
                        kind = 3;
                        eid = i;
                    }
                }
            }
            if self.av + best_dt > max_av {
                self.av = max_av;
                return;
            }
            self.av += best_dt;
            for u in 0..4 {
                self.gauge[u] = (self.gauge[u] - best_dt * self.spd[u]).max(0.0);
            }
            self.aha_gauge = (self.aha_gauge - best_dt * self.aha_spd).max(0.0);
            self.boss_gauge = (self.boss_gauge - best_dt * BOSS_SPD).max(0.0);
            for i in 0..self.add_count {
                if !self.adds[i].dead {
                    self.adds[i].gauge = (self.adds[i].gauge - best_dt * self.adds[i].spd).max(0.0);
                }
            }
            self.ults_declined_mask = 0;
            match kind {
                0 => {
                    self.active_unit = eid as i8;
                    self.active_extra = false;
                    self.active_pearl_extra = false;
                    self.start_turn(eid, false, false);
                    return;
                }
                1 => {
                    self.do_instant(0);
                }
                2 => {
                    self.boss_gauge = 10000.0;
                    if self.broken {
                        self.broken = false;
                        self.boss_tough = BOSS_TOUGH[self.phase];
                    }
                    self.duty_prep_active = false;
                    if self.woe > 0 {
                        self.woe -= 1;
                    }
                    if self.mushy_timer > 0 {
                        self.mushy_timer -= 1;
                        if self.mushy_timer == 0 {
                            self.mushy_stacks = 0;
                        }
                    }
                    for u in [YG, SP, PE] {
                        self.gain_energy(u, 10.0, 0.0);
                    }
                    if self.phase == 1 {
                        self.gain_punchline(2, false);
                    }
                    self.resolve_triggers();
                }
                _ => {
                    self.adds[eid].gauge = 10000.0;
                    let tgt = [YG, SP, PE][self.rng.range(3)];
                    self.gain_energy(tgt, 10.0, 0.0);
                }
            }
        }
    }

    pub fn legal_actions(&self) -> Vec<Action> {
        let mut out = Vec::with_capacity(8);
        let mut any_ult = false;
        if self.can_ult(SW) {
            out.push(Action::Ult(SW, SW));
            any_ult = true;
        }
        if self.can_ult(YG) {
            out.push(Action::Ult(YG, YG));
            any_ult = true;
        }
        if self.can_ult(SP) {
            out.push(Action::Ult(SP, SP));
            any_ult = true;
        }
        if self.can_ult(PE) {
            out.push(Action::Ult(PE, SW));
            out.push(Action::Ult(PE, SP));
            out.push(Action::Ult(PE, YG));
            any_ult = true;
        }
        if any_ult {
            out.push(Action::Wait);
            return out;
        }
        if self.active_unit < 0 {
            return out;
        }
        match self.active_unit as usize {
            SW => {
                if self.god > 0 {
                    out.push(Action::Eba);
                } else {
                    if self.sp > 0 {
                        out.push(Action::Skill);
                    }
                    out.push(Action::Basic);
                }
            }
            YG => {
                if self.sp > 0 {
                    out.push(Action::Skill);
                }
                out.push(Action::Basic);
            }
            SP => {
                if self.thrill > 0 || self.sp > 0 {
                    out.push(Action::SparxieFarm(20));
                }
                out.push(Action::SparxieFarm(0));
            }
            _ => {
                if self.learn > 0 {
                    out.push(Action::Eba);
                } else {
                    if self.sp > 0 {
                        out.push(Action::Skill);
                    }
                    out.push(Action::Basic);
                }
            }
        }
        out
    }

    pub fn step(&mut self, act: Action) {
        match act {
            Action::Ult(u, t) => {
                self.cast_ult(u, t);
            }
            Action::Wait => {
                // Decline all currently available Ults at this decision point
                for u in 0..4 {
                    if self.can_ult(u) {
                        self.ults_declined_mask |= 1 << u;
                    }
                }
            }
            _ => {
                let u = self.active_unit as usize;
                let extra = self.active_extra;
                self.active_unit = -1;
                self.active_extra = false;
                self.active_pearl_extra = false;
                self.ults_declined_mask = 0;

                let (live, ln) = self.live_targets();
                if ln > 0 {
                    match (u, act) {
                        (SW, Action::Eba) => self.sw_eba(),
                        (SW, Action::Skill) => {
                            self.sp -= 1;
                            self.gain_punchline(5, false);
                            let pts = self.cb(SW);
                            for i in 0..ln {
                                self.deal_hit(SW, live[i], 1.60, false, Elem::Imaginary, None, 1.0, 0.0, true, false, SW, 10.0);
                                if pts > 0 {
                                    self.deal_hit(SW, live[i], 0.40, true, Elem::Imaginary, Some(pts), 1.0, 0.0, false, false, SW, 0.0);
                                }
                            }
                            self.tally_adds(&live[..ln], pts > 0);
                            self.post_attack_procs(SW, &live[..ln], true);
                            self.resolve_triggers();
                        }
                        (SW, Action::Basic) => {
                            self.sp = (self.sp + 1).min(5);
                            if !self.city_ready {
                                self.city_basics += 1;
                                if self.city_basics >= 3 {
                                    self.city_ready = true;
                                    self.city_basics = 0;
                                }
                            }
                            let pts = self.cb(SW);
                            self.deal_hit(SW, live[0], 1.00, false, Elem::Imaginary, None, 1.0, 0.0, false, false, SW, 10.0);
                            if pts > 0 {
                                self.deal_hit(SW, live[0], 0.40, true, Elem::Imaginary, Some(pts), 1.0, 0.0, false, false, SW, 0.0);
                            }
                            self.tally_adds(&live[..1], pts > 0);
                            self.post_attack_procs(SW, &live[..1], false);
                            self.resolve_triggers();
                        }
                        (YG, Action::Skill) => {
                            self.sp -= 1;
                            self.zone = 3;
                            self.gain_energy(YG, 30.0, 0.0);
                            self.gain_punchline(3, false);
                            self.sp_trigger_box();
                            self.resolve_triggers();
                        }
                        (YG, Action::Basic) => {
                            self.sp = (self.sp + 1).min(5);
                            self.gain_energy(YG, 30.0, 0.0);
                            self.gain_punchline(3, false);
                            let bn = ln.min(3);
                            self.deal_hit(YG, live[0], 0.90, false, Elem::Physical, None, 1.0, 0.0, false, false, YG, 10.0);
                            for i in 1..bn {
                                self.deal_hit(YG, live[i], 0.30, false, Elem::Physical, None, 1.0, 0.0, false, false, YG, 0.0);
                            }
                            self.tally_adds(&live[..bn], false);
                            self.post_attack_procs(YG, &live[..bn], false);
                            self.resolve_triggers();
                        }
                        (SP, Action::SparxieFarm(max_c)) => {
                            let mut clicks = 0u8;
                            while clicks < max_c && (self.thrill > 0 || self.sp > 0) {
                                if self.thrill > 0 {
                                    self.thrill -= 1;
                                } else {
                                    self.sp -= 1;
                                }
                                clicks += 1;
                                if self.rng.f64() < 0.5 {
                                    self.gain_punchline(2, false);
                                    self.sp = (self.sp + 2).min(5);
                                } else {
                                    self.gain_punchline(1, false);
                                }
                                self.sp_trigger_box();
                                if self.cleared {
                                    break;
                                }
                            }
                            if !self.cleared {
                                let (lv, lvn) = self.live_targets();
                                if lvn > 0 {
                                    let bn = lvn.min(3);
                                    let pts = self.cb(SP);
                                    self.deal_hit(SP, lv[0], 1.0 + 0.20 * (clicks as f64), false, Elem::Fire, None, 1.0, 0.0, false, false, SP, 20.0);
                                    if pts > 0 {
                                        self.deal_hit(SP, lv[0], 0.40, true, Elem::Fire, Some(pts), 1.0, 0.0, false, false, SP, 0.0);
                                    }
                                    for i in 1..bn {
                                        self.deal_hit(SP, lv[i], 0.50 + 0.10 * (clicks as f64), false, Elem::Fire, None, 1.0, 0.0, false, false, SP, 0.0);
                                        if pts > 0 {
                                            self.deal_hit(SP, lv[i], 0.20, true, Elem::Fire, Some(pts), 1.0, 0.0, false, false, SP, 0.0);
                                        }
                                    }
                                    if pts > 0 && clicks > 0 {
                                        for _ in 0..clicks {
                                            let rt = lv[self.rng.range(bn)];
                                            self.deal_hit(SP, rt, 0.20, true, Elem::Fire, Some(pts), 1.0, 0.0, false, false, SP, 0.0);
                                        }
                                    }
                                    self.tally_adds(&lv[..bn], pts > 0);
                                    self.post_attack_procs(SP, &lv[..bn], clicks > 0);
                                }
                                self.gain_energy(SP, if clicks > 0 { 30.0 } else { 20.0 }, 0.0);
                                if clicks == 0 {
                                    self.sp = (self.sp + 1).min(5);
                                }
                                self.resolve_triggers();
                            }
                        }
                        (PE, Action::Eba) => {
                            self.learn -= 1;
                            self.sp = (self.sp + 1).min(5);
                            self.gain_energy(PE, 30.0, 0.0);
                            let pts_pe = self.cb(PE);
                            let pts_ar = self.cb(self.archetype);
                            for i in 0..ln {
                                self.deal_hit(PE, live[i], 1.00, false, Elem::Ice, None, 1.0, 0.0, false, false, PE, 0.0);
                                if pts_pe > 0 {
                                    self.deal_hit(PE, live[i], 0.15, true, Elem::Ice, Some(pts_pe), 1.0, 0.0, false, false, PE, 0.0);
                                }
                                if pts_ar > 0 {
                                    self.deal_hit(PE, live[i], 0.60, true, Elem::Ice, Some(pts_ar), 1.0, 0.0, false, false, self.archetype, 0.0);
                                }
                            }
                            self.tally_adds(&live[..ln], true);
                            self.post_attack_procs(PE, &live[..ln], false);
                            self.resolve_triggers();
                        }
                        (PE, Action::Skill) => {
                            self.sp -= 1;
                            self.gain_energy(PE, 30.0, 0.0);
                            self.gain_cb(PE, 15, false);
                            self.sp_trigger_box();
                            self.resolve_triggers();
                        }
                        (PE, Action::Basic) => {
                            self.sp = (self.sp + 1).min(5);
                            self.gain_energy(PE, 20.0, 0.0);
                            self.deal_hit(PE, live[0], 0.90, false, Elem::Ice, None, 1.0, 0.0, false, false, PE, 0.0);
                            self.tally_adds(&live[..1], false);
                            self.post_attack_procs(PE, &live[..1], false);
                            self.resolve_triggers();
                        }
                        _ => {}
                    }
                }
                self.end_turn(u, extra);
            }
        }
    }
}
