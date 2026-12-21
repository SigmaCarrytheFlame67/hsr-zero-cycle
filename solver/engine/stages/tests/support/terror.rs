//! Exercise the same stage-to-player boundary in each host's unit tests.
//! Force enemy clocks forward in a fixture instead of baking debuffs or
//! a winning plan into the engine. The board runs Hoolay's actual script.
use hsr_common::PyRng;
use hsr_stages::{
    stage_for_party, BoardOutcome, Element, HitPacket, IncomingHit, PartyHost, PartyView,
    StageBoard,
};

struct Setup {
    rng: PyRng,
    slot: usize,
    marked: bool,
}

impl PartyHost for Setup {
    fn rng(&mut self) -> &mut PyRng {
        &mut self.rng
    }
    fn view(&self) -> PartyView {
        let mut aggro = [0.; 4];
        aggro[self.slot] = 100.;
        PartyView {
            hp: [1e6; 4],
            max_hp: [1e6; 4],
            energy: [0.; 4],
            max_energy: [100.; 4],
            base_atk: [1000.; 4],
            aggro,
            names: ["A", "B", "C", "D"],
            points: 0,
        }
    }
    fn stage_note(&mut self, msg: &str) {
        if msg.starts_with("Terror Grip on ") {
            assert!(msg.starts_with(&format!("Terror Grip on {}.", self.view().names[self.slot])));
            self.marked = true;
        }
    }
    fn receive(&mut self, _: IncomingHit) {}
    fn gain_energy(&mut self, _: usize, _: f64, _: f64, _: f64) {}
    fn advance_ally(&mut self, _: usize, _: f64) {}
    fn set_hp(&mut self, _: usize, _: f64) {}
    fn set_energy(&mut self, _: usize, _: f64) {}
    fn points(&mut self, _: i32) {}
}

pub fn marked(slot: usize) -> Box<StageBoard> {
    let mut host = Setup {
        rng: PyRng::new(41),
        slot,
        marked: false,
    };
    let mut board = StageBoard::new(stage_for_party("hoolay", None).unwrap(), 15.);
    board.start(&mut host);
    board.with_host(&mut host, |t| {
        for target in 0..2 {
            t.before_hit(target, 0, "skill");
            assert!(
                t.hit(HitPacket {
                    actor: 0,
                    target,
                    damage: 1e9,
                    element: Element::Physical,
                    tag: "skill",
                    elation: false,
                    toughness: 0.,
                    ignore_weakness: false,
                    break_effect: 0.,
                    break_mitigation: 1.
                })
                .killed
            );
        }
        t.after_attack(0, &[0, 1], "skill");
        assert_eq!(t.finish(), BoardOutcome::NewWave);
        t.resolve_due_clocks();
    });
    // Three pairs enter Moon Rage. The next pair and one wolf reach 8 Irate.
    for enemy in [0, 0, 0, 0, 1] {
        board.delay(enemy, -1.);
        let ev = board.next_event().unwrap();
        assert_eq!(ev.enemy, Some(enemy));
        assert_eq!(ev.dt, 0.);
        board.with_host(&mut host, |t| t.resolve(ev));
        assert!(board.stop().is_empty());
    }
    assert!(host.marked);
    // Remove incidental Bleed. The marker survives ordinary dispels.
    board.with_host(&mut host, |t| {
        t.cleanse(slot);
        t.on_player_turn_start(slot, false);
        t.on_player_turn_end(slot, false);
    });
    assert!(board.can_act(slot));
    Box::new(board)
}
