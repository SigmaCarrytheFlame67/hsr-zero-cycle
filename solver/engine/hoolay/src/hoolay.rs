//! 30126121, group 1036 floor 12 first side.
//! Enemy and event constants mirror solver/moc_data.py, revision 957e082a.
use super::*;
use services::IMPRISON;

pub struct Hoolay;
const REBEL: EnemyDef = EnemyDef {
    id: 5013010,
    name: "Rebel",
    hp: 4085146.3185,
    atk: 625.5117,
    spd: 174.24,
    toughness: 120.,
    initial_ratio: 0.25,
    weak: &[Physical, Fire, Wind],
    res: [0., 0., 0.2, 0.2, 0., 0.2, 0.2],
    elite: true,
    kill_energy: 15.,
    ..EnemyDef::BASE
};
const SHADOW: EnemyDef = EnemyDef {
    id: 800304016,
    name: "Shadow",
    hp: 3404288.59875,
    atk: 625.5117,
    spd: 227.04,
    toughness: 100.,
    weak: &[Fire, Lightning, Wind],
    res: [0.2, 0., 0.2, 0., 0., 0.2, 0.2],
    elite: true,
    kill_energy: 15.,
    ..EnemyDef::BASE
};
const BOSS: EnemyDef = EnemyDef {
    id: 2034010,
    name: "Hoolay",
    hp: 6241195.764375,
    atk: 625.5117,
    spd: 264.,
    toughness: 240.,
    confine_res: 0.75,
    weak: &[Physical, Fire, Wind],
    res: [0., 0., 0.2, 0.2, 0., 0.2, 0.2],
    kill_energy: 20.,
    phases: 2,
    ..EnemyDef::BASE
};
pub(crate) const SABLE: EnemyDef = EnemyDef {
    id: 203201003,
    name: "Sableclaw",
    hp: 453905.14650000003,
    atk: 417.00800850390004,
    spd: 158.4,
    toughness: 30.,
    effect_res: 0.2,
    weak: &[Fire, Imaginary],
    res: [0.2, 0., 0.2, 0.2, 0.2, 0.2, 0.],
    ..EnemyDef::BASE
};
pub(crate) const ECLIPSE: EnemyDef = EnemyDef {
    id: 203202004,
    name: "Eclipse",
    weak: &[Physical, Wind],
    res: [0., 0.2, 0.2, 0.2, 0., 0.2, 0.2],
    ..SABLE
};
const WOLVES: usize = 0;
const RAGE: usize = 1;
const EVENT_SPD: f64 = 105.;

impl Stage for Hoolay {
    fn id(&self) -> u32 {
        30126121
    }
    fn wave(&self, wave: u8) -> &'static [EnemyDef] {
        match wave {
            1 => &[REBEL, SHADOW],
            _ => &[BOSS],
        }
    }
    fn wave_start(&self, b: &mut Battle) {
        b.reset_moon();
        if b.wave == 2 {
            b.event_clocks[WOLVES] = Some((0., EVENT_SPD));
        }
    }
    fn phase_start(&self, b: &mut Battle) {
        b.reset_moon();
    }
    fn clock_event(&self, b: &mut Battle, event: usize) {
        match event {
            WOLVES => b.spawn_wolves(),
            RAGE => b.end_moon(),
            _ => unreachable!(),
        }
    }
    fn on_break(&self, b: &mut Battle, i: usize, _: usize, _: Element) {
        b.remove_rage(i);
    }
    fn rage_spd(&self, b: &Battle, i: usize) -> f64 {
        if !b.enemies[i].enraged {
            0.
        } else if b.enemies[i].data.id != BOSS.id {
            0.3
        } else if b.phase == 1 {
            0.4
        } else {
            0.8
        }
    }
    fn enemy_turn(&self, b: &mut Battle, i: usize) {
        let id = b.enemies[i].data.id;
        let flag = b.enemies[i].flag;
        if id == REBEL.id {
            b.rocking_rebel(i);
        } else if id == SHADOW.id {
            let (next, key, target, ratio, energy) = match flag {
                0 => (1, "Skill01", Target::SelfOnly, 0., 0.),
                1 | 2 => (3, "Skill02", Target::Single, 3., 10.),
                3 => (4, "Skill03", Target::Single, 5., 15.),
                4 => (5, "Skill05", Target::SelfOnly, 0., 0.),
                6 => (1, "Skill03", Target::Single, 5., 15.),
                _ => {
                    b.interrupt(&format!("Unmodeled AI branch {id}/{flag}"));
                    return;
                }
            };
            b.enemies[i].flag = next;
            b.strike(i, key, target, ratio, energy);
        } else if id == BOSS.id {
            for j in 0..2 {
                let flag = b.enemies[i].flag;
                let (next, key, target, ratio, energy) = match flag {
                    1 | 3 | 7 | 9 => (flag + 1, "Skill01", Target::Single, 2., 10.),
                    2 | 6 | 8 => (flag + 1, "Skill02", Target::Blast(1.5), 1.8, 15.),
                    4 | 10 => (
                        if flag == 4 { 1 } else { 5 },
                        "Skill03",
                        Target::All,
                        2.,
                        15.,
                    ),
                    5 => {
                        // Skill04 delays allies and wolves, then deals friendly
                        // fire to the pack without kill credit or ally Energy.
                        for a in ALL {
                            b.adv_gauge(a, -2000.);
                        }
                        if b.mem.present {
                            b.adv_gauge(MEM, -2000.);
                        }
                        let base = b.defense_constant();
                        for wolf in b.enemies.iter_mut().skip(1).filter(|t| !t.dead()) {
                            wolf.gauge += 3000.;
                            let damage = BOSS.atk * 1000. * base / (base + wolf.data.defense)
                                * (1. - wolf.data.res[Lightning as usize])
                                * wolf.stance_factor();
                            wolf.hp = (wolf.hp - damage).max(0.);
                        }
                        (6, "Skill04", Target::All, 0.5, 0.)
                    }
                    11 | 12 => (
                        if flag == 11 { 1 } else { 5 },
                        "Skill01",
                        Target::Single,
                        2.,
                        10.,
                    ),
                    _ => {
                        b.interrupt(&format!("Unmodeled AI branch {id}/{flag}"));
                        return;
                    }
                };
                b.enemies[i].flag = next;
                b.strike(i, key, target, ratio, energy);
                b.rage_reaction(j == 0);
                if !b.stop.is_empty() {
                    break;
                }
            }
        } else {
            if id == SABLE.id {
                if b.enemies[i].enraged {
                    b.interrupt("Unmodeled Sableclaw Bleed");
                    return;
                }
                b.strike(i, "Skill01", Target::Blast(1.8), 1.8, 10.);
            } else {
                b.strike(i, "Skill01", Target::Single, 2.8, 10.);
            }
            b.rage_reaction(false);
        }
    }
    fn after_strike(&self, b: &mut Battle, i: usize, key: &str) {
        if b.wave != 2 {
            return;
        }
        let t = &mut b.enemies[i];
        if t.enraged && t.data.id == ECLIPSE.id {
            t.hp = (t.hp + 0.4 * t.data.hp).min(t.data.hp);
        }
        if b.event_clocks[RAGE].is_none() {
            b.bloodlust += 1;
        } else if key == "Skill05" {
            b.irate = 0;
        } else if b.enemies[0].enraged {
            b.irate = (b.irate + 1 + u8::from(i == 0)).min(8);
        }
    }
    fn after_attack(&self, b: &mut Battle, _actor: usize, _targets: &[usize], _tag: &str) {
        if b.irate == 0 || b.irate == 8 {
            return;
        }
        let boss = &mut b.enemies[0];
        if boss.dead() || !boss.enraged {
            return;
        }
        b.irate -= 1;
        if b.irate > 0 {
            return;
        }
        b.irate = 4;
        boss.gauge += 2500.;
        boss.toughness = (boss.toughness - 60.).max(0.);
        if boss.broken() {
            boss.gauge += 2500.;
            b.remove_rage(0);
        }
    }
}
impl Battle<'_> {
    pub fn rocking_rebel(&mut self, i: usize) {
        if self.enemies[i].turns > 1 {
            self.interrupt("Rebel's next marked sequence is outside the model");
            return;
        }
        let party = self.party();
        if party.len() < 2 {
            self.interrupt("Team defeated");
            return;
        }
        self.strike(
            i,
            "Skill01",
            Target::FixedBlast(party[party.len() - 2], 2.8),
            2.8,
            10.,
        );
        self.strike(i, "Skill03", Target::SelfOnly, 0., 0.);
    }
    fn spawn_wolves(&mut self) {
        let mut born = vec![];
        for delay in [0.15, 0.33].into_iter().take(self.phase as usize) {
            if self.enemies.iter().filter(|t| !t.dead()).count() >= 5 {
                break;
            }
            let rolled = self.random_stream().choice(&[SABLE.id, ECLIPSE.id]);
            let id = self
                .config
                .pins
                .wolves
                .get(self.wolves.len())
                .copied()
                .unwrap_or(rolled);
            self.wolves.push(id);
            let wolf = if id == SABLE.id { SABLE } else { ECLIPSE };
            let i = self.spawn(wolf);
            self.enemies[i].gauge = 10000. * delay;
            if self.record || self.is_external() {
                born.push(wolf.name);
            }
        }
        if self.record || self.is_external() {
            self.note(format!("Summon {}", born.join(", ")));
        }
    }
    fn reset_moon(&mut self) {
        self.bloodlust = 0;
        self.irate = 0;
        self.event_clocks[RAGE] = None;
        for t in &mut self.enemies {
            t.enraged = false;
        }
    }
    fn start_moon(&mut self) {
        self.bloodlust = 0;
        let boss = &self.enemies[0];
        if boss.broken() || boss.debuffs[IMPRISON] != 0 {
            self.interrupt("Unmodeled Moon Rage during control or Weakness Break");
            return;
        }
        self.moon_entries += 1;
        self.event_clocks[RAGE] = Some((10000., EVENT_SPD));
        self.event_clocks[WOLVES] = Some((10000.1, EVENT_SPD));
        for t in &mut self.enemies {
            if !t.dead() {
                t.enraged = true;
            }
        }
        self.enemies[0].gauge = 0.;
        self.enemies[0].flag = if self.phase == 2 { 5 } else { 1 };
        self.irate = 3;
        self.note("Moon Rage · 3 Irate");
    }
    fn end_moon(&mut self) {
        self.event_clocks[RAGE] = None;
        self.irate = 0;
        for t in &mut self.enemies {
            if t.dead() {
                continue;
            }
            if t.data.id == BOSS.id && t.enraged {
                t.flag = 1;
            }
            t.enraged = false;
        }
        self.note("Moon Rage ends");
    }
    fn remove_rage(&mut self, i: usize) {
        let t = &mut self.enemies[i];
        t.enraged = false;
        if t.data.id == BOSS.id {
            self.irate = 0;
            t.flag = 1;
        }
    }
    fn rage_reaction(&mut self, mid_pair: bool) {
        if self.wave != 2 || !self.stop.is_empty() {
            return;
        }
        if self.bloodlust == 6 {
            if mid_pair {
                self.interrupt("Unmodeled Moon Rage between Hoolay actions");
            } else {
                self.start_moon();
            }
        } else if self.irate == 8 {
            if mid_pair || self.enemies[0].debuffs[IMPRISON] != 0 {
                self.interrupt("Unmodeled Irate interrupt");
                return;
            }
            self.strike(0, "Skill05", Target::Single, 5., 15.);
            if self.stop.is_empty() {
                self.interrupt("Unmodeled Fear after Hoolay Skill05");
            }
        }
    }
}
