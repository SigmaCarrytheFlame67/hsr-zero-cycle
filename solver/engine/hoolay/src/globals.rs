//! Optional off-team passives for the Himeko Nova / Welt card.
//! StageBoard hosts resolve these themselves. This state belongs only to
//! the dedicated Nova player clock and is cloned with each search branch.
use super::*;
use hsr_common::firewall::Firewall;

#[cfg(test)]
mod tests;

#[derive(Clone, Copy, Default)]
pub(super) struct Options {
    pub aha: Option<u8>,
    pub sw: bool,
    pub castorice: bool,
    pub shared_shadow: bool,
}

impl Options {
    pub fn field(key: &str) -> bool {
        matches!(
            key,
            "global_aha" | "global_aha_base_spd" | "global_sw" | "global_castorice"
        )
    }

    pub fn read(req: &Value, hoolay: bool, op: &str) -> Result<Self, String> {
        let first = &req["units"][0];
        let get = |k: &str| req.get(k).or_else(|| first.get(k));
        let flag = |k: &str| match get(k) {
            Some(raw) => raw
                .as_bool()
                .ok_or_else(|| format!("{k} must be true or false")),
            None => Ok(false),
        };
        let base = match get("global_aha_base_spd") {
            None => 94,
            Some(raw) => raw
                .as_u64()
                .filter(|n| matches!(n, 94 | 106 | 108 | 110 | 112 | 114))
                .ok_or("Off-team Aha base SPD must be 94, 106, 108, 110, 112 or 114")?
                as u8,
        };
        let shared_shadow = match req.get("shared_shadow") {
            Some(v) => v.as_bool().ok_or("shared_shadow must be true or false")?,
            None => false,
        };
        if shared_shadow && (!hoolay || matches!(op, "saved" | "showcase")) {
            return Err(
                "The shared Decaying Shadow model requires a new Hoolay plan or its replay".into(),
            );
        }
        Ok(Self {
            aha: flag("global_aha")?.then_some(base),
            sw: flag("global_sw")?,
            castorice: flag("global_castorice")?,
            shared_shadow,
        })
    }

    pub fn instant_speed(self) -> f64 {
        f64::from(self.aha.unwrap_or(80))
    }

    pub fn active(self) -> bool {
        self.aha.is_some() || self.sw || self.castorice || self.shared_shadow
    }

    pub fn notes(self, notes: &mut Vec<String>, hoolay: bool) {
        if self.shared_shadow {
            notes.push("Shared Decaying Shadow model with Fleeting Veil and Imprisonment. This card assumes zero Effect RES.".into());
        }
        if self.sw && !hoolay {
            notes.push("Silver Wolf is enabled. This stage script has no supported control application that triggers protection.".into());
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) struct Account {
    pub firewall: Firewall,
    // 2: first normal turn pending, 1: expires on next normal turn.
    pub cocoon: [u8; 4],
    ready: bool,
    group: bool,
}

impl Account {
    // Beam keys are sampled after account_boundary, with no pending triggers.
    pub fn signature(self) -> (bool, [u8; 4], bool, [bool; 4]) {
        (
            self.ready,
            self.cocoon,
            self.firewall == Firewall::new(true),
            ALL.map(|i| self.firewall.protected(i)),
        )
    }
    pub fn new(enabled: bool) -> Self {
        Self {
            ready: enabled,
            ..Self::default()
        }
    }
}

impl Battle<'_> {
    pub(super) fn account_wave(&mut self) {
        self.account.firewall = Firewall::new(self.config.globals.sw);
    }

    // Mooncocoon protects avatars, never Mem. A lethal enemy action can
    // rescue several avatars, but a later strike at 1 HP is still lethal.
    pub(super) fn account_damage(&mut self, i: usize) {
        if self.ally_hp[i] <= 0. && (self.account.ready || self.account.group) {
            self.account.ready = false;
            self.account.group = true;
            self.account.cocoon[i] = 2;
            self.ally_hp[i] = 1.;
            if self.record {
                self.note(format!("Castorice saves {} at 1 HP", name(i)));
            }
        }
    }

    pub(super) fn account_start(&mut self, i: usize) -> bool {
        if self.account.cocoon[i] == 0 {
            return true;
        }
        if self.ally_hp[i] > 1. {
            self.account.cocoon[i] = 0;
            return true;
        }
        self.account.cocoon[i] -= 1;
        if self.account.cocoon[i] > 0 {
            return true;
        }
        self.ally_hp[i] = 0.;
        let reason = format!("Mooncocoon expired on {}", name(i));
        self.interrupt(&reason);
        if self.record {
            self.note(format!("Castorice {reason}"));
        }
        false
    }

    pub(super) fn account_boundary(&mut self) {
        if self.config.globals.castorice {
            self.account.group = false;
            for i in ALL {
                if self.account.cocoon[i] != 0 && self.ally_hp[i] > 1. {
                    self.account.cocoon[i] = 0;
                    if self.record {
                        self.note(format!("Castorice lifts Mooncocoon from {}", name(i)));
                    }
                }
            }
        }
        if self.account.firewall.finish_action() && self.record {
            self.note(
                "Silver Wolf blocks subsequent control until each ally's next normal turn ends",
            );
        }
    }
}
