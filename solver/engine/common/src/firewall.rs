//! Silver Wolf LV.999's account passive. A successful control triggers the
//! response after that action resolves. It never removes the original control.
//! Start each new wave with a fresh state. Extra turns do not tick the shield.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Firewall {
    ready: bool,
    pending: bool,
    protected: [bool; 4],
}

impl Firewall {
    pub fn new(enabled: bool) -> Self {
        Self {
            ready: enabled,
            ..Self::default()
        }
    }

    pub fn protected(&self, slot: usize) -> bool {
        self.protected.get(slot).copied().unwrap_or(false)
    }

    pub fn controlled(&mut self) {
        if self.ready {
            self.ready = false;
            self.pending = true;
        }
    }

    pub fn finish_action(&mut self) -> bool {
        if !std::mem::take(&mut self.pending) {
            return false;
        }
        self.protected.fill(true);
        true
    }

    /// Record the activation on the attack that caused it. Moving this note
    /// into the next event suggests that the shield triggered a turn later.
    pub fn finish_recorded(&mut self, event: Option<&mut serde_json::Value>) {
        if !self.finish_action() {
            return;
        }
        if let Some(e) = event {
            let note = "Firewall activates after this action";
            if let Some(notes) = e["stage_notes"].as_array_mut() {
                notes.push(note.into());
            } else {
                e["stage_notes"] = serde_json::json!([note]);
            }
        }
    }

    pub fn end_turn(&mut self, slot: usize, extra: bool) {
        if !extra {
            if let Some(flag) = self.protected.get_mut(slot) {
                *flag = false;
            }
        }
    }
}

#[test]
fn protection_is_scoped_to_the_wave_action_and_normal_turn() {
    let mut disabled = Firewall::default();
    disabled.controlled();
    assert!(!disabled.finish_action());
    let mut state = Firewall::new(true);
    state.controlled();
    assert!(!state.protected(1));
    let untouched = state;
    assert!(state.finish_action());
    assert!(!untouched.protected(0));
    assert!((0..4).all(|i| state.protected(i)));
    assert!(!state.protected(4));
    state.end_turn(1, true);
    assert!(state.protected(1));
    state.end_turn(1, false);
    state.controlled();
    assert!(!state.finish_action());
    assert!(!state.protected(1));
    assert!(state.protected(0));
    state = Firewall::new(true);
    assert!(!state.protected(0));
    state.controlled();
    assert!(state.finish_action());
}
