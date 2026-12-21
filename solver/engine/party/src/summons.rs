//! Non-targetable units with their own action gauges. A summon competes
//! with natural turns, never with already queued Ultimates or follow-ups.
//! The same gauge data drives the AS and Floor 12 schedulers.
use super::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct SummonId {
    pub owner: usize,
    pub name: &'static str,
}
#[derive(Clone)]
pub(crate) struct Summon {
    pub id: SummonId,
    pub spd: f64,
    pub gauge: f64,
}
impl State {
    pub(crate) fn summon(&mut self, id: SummonId, spd: f64) {
        if let Some(x) = self.summons.iter_mut().find(|x| x.id == id) {
            // Refreshing or redirecting a summon preserves its elapsed time.
            x.spd = spd;
        } else {
            self.summons.push(Summon {
                id,
                spd,
                gauge: 10000.,
            });
        }
    }
    pub(crate) fn dismiss(&mut self, id: SummonId) {
        self.summons.retain(|x| x.id != id);
    }
    pub(crate) fn advance_summon(&mut self, id: SummonId, fraction: f64) {
        if let Some(x) = self.summons.iter_mut().find(|x| x.id == id) {
            x.gauge = (x.gauge - 10000. * fraction).max(0.);
        }
    }
    pub(crate) fn elapse_summons(&mut self, dt: f64) {
        for x in &mut self.summons {
            x.gauge = (x.gauge - dt * x.spd).max(0.);
        }
    }
    pub(crate) fn summon_turn(&mut self, id: SummonId) {
        let Some(x) = self.summons.iter_mut().find(|x| x.id == id) else {
            return;
        };
        x.gauge = 10000.;
        self.emit(Event::SummonTurn(id));
        self.role(id.owner).summon_turn(self, id.owner, id.name);
        if self.events.is_some() {
            self.window = format!("After {} acts", id.name);
        }
    }
}
