//! Preset panel stats before combat. `tools/hoolay_parity.py` compares these to
//! the four relic and cone builds computed by solver/moc_builds.py.
use super::{Element, Element::*};

pub const H: usize = 0;
pub const W: usize = 1;
pub const R: usize = 2;
pub const T: usize = 3;
pub const MEM: usize = 12;
pub(crate) const ALL: [usize; 4] = [H, W, R, T];

pub(crate) fn short(i: usize) -> &'static str {
    match i {
        H => "H",
        W => "W",
        R => "R",
        T => "T",
        MEM => "Mem",
        _ => "?",
    }
}
pub(crate) fn name(i: usize) -> &'static str {
    match i {
        H => "Himeko Nova",
        W => "Welt",
        R => "Trailblazer",
        T => "Tingyun",
        MEM => "Mem",
        _ => "?",
    }
}
pub(crate) fn code(i: usize) -> i32 {
    -10 - i as i32
}
pub(crate) fn index(arg: i32) -> usize {
    (-10 - arg) as usize
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Unit {
    pub element: Element,
    pub spd: f64,
    pub base_spd: f64,
    pub cr: f64,
    pub cd: f64,
    pub atk: f64,
    pub base_atk: f64,
    pub defense: f64,
    pub hp: f64,
    pub base_hp: f64,
    pub dmg: f64,
    pub err: f64,
    pub be: f64,
    pub ehr: f64,
    pub cap: f64,
}

pub(crate) const CARD: [Unit; 4] = [
    Unit {
        element: Fire,
        spd: 104.9,
        base_spd: 98.,
        cr: 0.8980000024,
        cd: 1.5368000063999998,
        atk: 4052.8157833246705,
        base_atk: 1285.9560000000001,
        defense: 1024.0534480000001,
        hp: 2711.62204,
        base_hp: 1972.152,
        dmg: 0.08,
        err: 1.,
        be: 0.10368,
        ehr: 0.,
        cap: 150.,
    },
    Unit {
        element: Imaginary,
        spd: 176.532,
        base_spd: 102.,
        cr: 0.4064000004,
        cd: 0.8628800031999999,
        atk: 2125.6764125903333,
        base_atk: 1150.1280000000002,
        defense: 930.8363400000001,
        hp: 3639.6983355673597,
        base_hp: 2183.8320000000003,
        dmg: 0.46399999999999997,
        err: 1.194394015,
        be: 0.05184,
        ehr: 0.5262400147,
        cap: 120.,
    },
    Unit {
        element: Ice,
        spd: 159.932,
        base_spd: 103.,
        cr: 0.2974800006,
        cd: 2.344200004,
        atk: 1534.186776,
        base_atk: 1019.592,
        defense: 1352.0473390000002,
        hp: 3904.7892841122984,
        base_hp: 1894.536,
        dmg: 0.,
        err: 1.194394015,
        be: 0.,
        ehr: 0.34128002009999997,
        cap: 160.,
    },
    Unit {
        element: Lightning,
        spd: 182.852,
        base_spd: 112.,
        cr: 0.1342400004,
        cd: 1.031360004,
        atk: 2506.1952449726646,
        base_atk: 952.5600000000001,
        defense: 1027.918699,
        hp: 3069.1923179712876,
        base_hp: 1799.28,
        dmg: 0.08,
        err: 1.2443940150000001,
        be: 0.1101600004,
        ehr: 0.0820800049,
        cap: 130.,
    },
];

pub(crate) const HANDS: [Unit; 4] = [
    CARD[H],
    CARD[W],
    CARD[R],
    Unit {
        spd: 180.852,
        defense: 1109.3625789999999,
        hp: 2929.2802968946,
        ..CARD[T]
    },
];

impl super::Config {
    pub(super) fn nova_cap(&self) -> i32 {
        1 + i32::from(self.e[H] >= 2)
    }
    pub(super) fn nova_quota(&self) -> i32 {
        2 + i32::from(self.e[H] >= 1)
    }
    pub(super) fn nova_source(&self) -> i32 {
        if self.e[H] >= 6 {
            6
        } else {
            3
        }
    }
    pub(super) fn dec_cost(&self) -> i32 {
        if self.e[H] >= 1 {
            6
        } else {
            9
        }
    }
    pub(super) fn verdict_cost(&self) -> i32 {
        if self.e[H] >= 1 {
            1
        } else {
            2
        }
    }
    pub(super) fn nova_protocol(&self) -> f64 {
        if self.e[H] >= 5 {
            1.1
        } else {
            1.
        }
    }
    pub(super) fn welt_ult(&self) -> (f64, f64) {
        // The build card shows a level 9 Ultimate at E4. At E5 and E6,
        // preserve that investment and apply the two bonus levels.
        match (self.max_traces, self.e[W] >= 5) {
            (false, false) => (1.425, 0.1125),
            (false, true) => (1.56, 0.126),
            (true, false) => (1.5, 0.12),
            (true, true) => (1.62, 0.132),
        }
    }
    pub(super) fn thermae(&self) -> f64 {
        [0.10, 0.115, 0.13, 0.145, 0.16][self.s[W] - 1]
    }
    pub(super) fn basic(&self, a: usize) -> f64 {
        let rank = if a == R { 5 } else { 3 };
        if self.e[a] >= rank {
            1.1
        } else {
            1.
        }
    }
}
