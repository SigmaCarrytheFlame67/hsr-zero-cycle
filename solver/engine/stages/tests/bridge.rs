//! Public surface tests with a deliberately plain four-slot callback host.
//! No Himeko-specific techniques, queues, resources or saved inputs.
use hsr_common::PyRng;
use hsr_stages::{
    encounter_for_party, stage_for_party, BoardOutcome, Element, HitPacket, HitResult, IncomingHit,
    PartyHost, PartyView, StageBoard,
};

#[derive(Clone)]
struct Party {
    rng: PyRng,
    state: PartyView,
    hits: Vec<IncomingHit>,
    gains: Vec<(usize, f64)>,
    notes: Vec<String>,
    advances: Vec<(usize, f64)>,
    ticks: Vec<(usize, usize, f64)>,
    effect_res: f64,
}
impl PartyHost for Party {
    fn rng(&mut self) -> &mut PyRng {
        &mut self.rng
    }
    fn view(&self) -> PartyView {
        self.state
    }
    fn receive(&mut self, hit: IncomingHit) {
        self.hits.push(hit);
        self.state.hp[hit.slot] -= hit.raw;
        self.state.energy[hit.slot] += hit.energy;
    }
    fn gain_energy(&mut self, slot: usize, base: f64, fixed: f64, bonus: f64) {
        let change = base * (1. + bonus) + fixed;
        self.gains.push((slot, change));
        self.state.energy[slot] += change;
    }
    fn advance_ally(&mut self, slot: usize, gauge: f64) {
        self.advances.push((slot, gauge))
    }
    fn effect_res(&self, _: usize) -> f64 {
        self.effect_res
    }
    fn break_tick(&mut self, actor: usize, target: usize, _: f64, hp: f64, _: f64) {
        self.ticks.push((actor, target, hp))
    }
    fn set_hp(&mut self, slot: usize, hp: f64) {
        self.state.hp[slot] = hp
    }
    fn set_energy(&mut self, slot: usize, en: f64) {
        self.state.energy[slot] = en
    }
    fn points(&mut self, change: i32) {
        self.state.points += change
    }
    fn stage_note(&mut self, message: &str) {
        self.notes.push(message.to_owned())
    }
}
fn new_game() -> (StageBoard, Party) {
    game("yabuli", None)
}
fn game(slug: &str, nemesis: Option<usize>) -> (StageBoard, Party) {
    let mut board = StageBoard::new(stage_for_party(slug, nemesis).unwrap(), 15.);
    let mut party = Party {
        rng: PyRng::new(41),
        state: PartyView {
            hp: [100_000.; 4],
            max_hp: [100_000.; 4],
            energy: [0.; 4],
            max_energy: [240.; 4],
            base_atk: [1300.; 4],
            aggro: [100.; 4],
            names: ["Eva", "Yao", "Aha", "Pearl"],
            points: 0,
        },
        hits: vec![],
        gains: vec![],
        notes: vec![],
        advances: vec![],
        ticks: vec![],
        effect_res: 0.,
    };
    board.start(&mut party);
    (board, party)
}
fn close(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-5, "{a} differs from {b}")
}
fn packet(target: usize, damage: f64) -> HitPacket<'static> {
    HitPacket {
        actor: 1,
        target,
        damage,
        element: Element::Physical,
        tag: "test",
        elation: false,
        toughness: 0.,
        ignore_weakness: false,
        break_effect: 0.5,
        break_mitigation: 1.,
    }
}
fn attack(board: &mut StageBoard, party: &mut Party, hit: HitPacket<'_>) -> HitResult {
    board.with_host(party, |t| {
        t.before_hit(hit.target, hit.actor, hit.tag);
        let result = t.hit(hit);
        t.after_attack(hit.actor, &[hit.target], hit.tag);
        t.settle_kills();
        result
    })
}
fn next(board: &mut StageBoard, party: &mut Party) -> Option<usize> {
    let e = board.next_event().unwrap();
    board.advance(e.dt);
    board.with_host(party, |t| t.resolve(e));
    assert!(board.stop().is_empty());
    e.enemy
}
fn to_boss(board: &mut StageBoard, party: &mut Party) {
    for i in 0..2 {
        assert!(attack(board, party, packet(i, 1e8)).killed)
    }
    assert_eq!(party.gains, vec![(1, 15.), (1, 15.)]);
    let event = board.with_host(party, |t| t.finish());
    assert_eq!(event, BoardOutcome::NewWave);
    assert_eq!(board.wave(), 2);
    assert_eq!(board.av(), 0.);
    assert_eq!(board.live_targets(), vec![0]);
    assert_eq!(board.next_event().unwrap().dt, 0.);
    board.with_host(party, |t| t.resolve_due_clocks());
    assert_eq!(board.live_targets(), vec![1, 0, 2]);
}

#[test]
fn external_entry_has_no_default_techniques_or_neutral_aha() {
    let (mut board, mut party) = new_game();
    assert_eq!(board.level(), 95);
    assert_eq!(board.pl_per_ult(), 5);
    assert_eq!(board.basic_bonus(), 0.);
    assert_eq!((board.wave(), board.phase()), (1, 1));
    for enemy in board.enemies() {
        assert_eq!(enemy.hp, enemy.data.hp);
        assert_eq!(enemy.gauge, enemy.data.initial_ratio * 10_000.);
    }
    assert!(party.hits.is_empty() && party.gains.is_empty());
    assert_eq!(party.rng, PyRng::new(41));
    let mut h = packet(0, 100.);
    h.toughness = 20.;
    attack(&mut board, &mut party, h);
    h.target = 1;
    attack(&mut board, &mut party, h);
    assert_eq!(board.enemies()[0].toughness, 160.);
    assert_eq!(board.enemies()[1].toughness, 140.);
    board.advance(150.);
    assert_eq!(board.stop(), "Cycle expired");
    assert!(matches!(
        board.with_host(&mut party, |t| t.finish()),
        BoardOutcome::Stopped(_)
    ));
}

#[test]
fn host_rng_incoming_hits_and_clones_are_isolated() {
    let (mut board, mut party) = new_game();
    let mut alternate = board.clone();
    let mut alt_party = party.clone();
    let mut expected = party.rng.clone();
    let first = expected.randbelow(4);
    assert_eq!(next(&mut board, &mut party), Some(1));
    close(board.av(), 5000. / 158.4);
    assert_eq!(party.rng, expected);
    assert_eq!(party.hits.len(), 4);
    assert_eq!(party.hits[0].slot, first);
    assert_eq!(party.hits[0].energy, 5.);
    assert_eq!(party.hits[0].defense_constant, 1150.);
    close(party.hits[0].raw, 3. * 625.5117);
    assert_eq!(
        party.hits[1..].iter().map(|h| h.slot).collect::<Vec<_>>(),
        vec![1, 2, 3]
    );
    assert_eq!(board.enemies().len(), 5);
    assert_eq!(alternate.enemies().len(), 2);
    assert!(alt_party.hits.is_empty());
    alt_party.state.aggro = [0., 0., 0., 100.];
    next(&mut alternate, &mut alt_party);
    assert_eq!(alt_party.hits[0].slot, 3);
    assert!(alt_party.notes.iter().any(|s| s.contains("Pearl")));
    assert!(alt_party.notes.iter().all(|s| !s.contains("Welt")));
    assert_eq!(party.rng, expected);
}

#[test]
fn barrier_separates_player_elation_from_ordinary_attacks_and_pays_kill_energy() {
    let (mut board, mut party) = new_game();
    board.advance(12.);
    to_boss(&mut board, &mut party);
    let hp = board.enemy_hp();
    close(hp, 5_106_432.898125);
    attack(&mut board, &mut party, packet(0, hp * 0.31));
    close(board.barrier(), hp * 0.65);
    close(board.enemies()[1].gauge, 9200.);
    assert!(board.enemies()[0].locked);
    let mut hit = packet(0, 100.);
    hit.element = Element::Ice;
    hit.toughness = 60.;
    let ordinary = attack(&mut board, &mut party, hit);
    close(ordinary.barrier_loss, 25.);
    hit.elation = true;
    let elation = attack(&mut board, &mut party, hit);
    close(elation.barrier_loss, 100.);
    hit.elation = false;
    hit.tag = "true";
    let recorded_elsewhere = attack(&mut board, &mut party, hit);
    close(recorded_elsewhere.barrier_loss, 100.);
    hit.elation = true;
    hit.tag = "test";
    close(board.enemy_hp(), hp * 0.69);
    close(board.enemies()[0].toughness, 360.);
    hit.target = 1;
    hit.actor = 2;
    hit.damage = 1e8;
    assert!(attack(&mut board, &mut party, hit).killed);
    close(board.barrier(), hp * (0.65 - 0.02) - 225.);
    assert_eq!(party.gains.last(), Some(&(2, 10.)));
    hit.target = 0;
    let shatter = attack(&mut board, &mut party, hit);
    assert!(!shatter.killed);
    close(shatter.hp_loss, hp * 0.35);
    close(board.enemy_hp(), hp * 0.34);
    assert!(board.enemies()[0].broken() && !board.enemies()[0].locked);
    board.advance(1.);
    attack(&mut board, &mut party, hit);
    let event = board.with_host(&mut party, |t| t.finish());
    assert_eq!(event, BoardOutcome::NewPhase);
    assert_eq!(board.av(), 1.);
    assert_eq!(board.phase(), 2);
    close(board.enemy_hp(), 2. * hp);
    assert_eq!(party.gains.len(), 3);
    board.cap_hp(0, 1.8 * hp);
    close(board.enemy_hp(), 1.8 * hp);
    close(board.enemies()[0].data.hp, 2. * hp);
    attack(&mut board, &mut party, hit);
    close(board.enemy_hp(), 0.6 * hp);
    close(board.barrier(), 1.3 * hp);
    attack(&mut board, &mut party, hit);
    close(board.enemy_hp(), 1.);
    attack(&mut board, &mut party, hit);
    assert_eq!(party.gains.last(), Some(&(2, 20.)));
    assert_eq!(
        board.with_host(&mut party, |t| t.finish()),
        BoardOutcome::Victory
    );
    assert_eq!(board.remaining(), 0.);
}

#[test]
fn physical_break_delays_and_bleeds_before_recovery() {
    let (mut board, mut party) = new_game();
    let mut h = packet(1, 1.);
    h.toughness = 160.;
    let result = attack(&mut board, &mut party, h);
    assert!(result.broke);
    close(result.break_damage, 3767.5535 * 2. * 4.5 * 1.5);
    close(board.enemies()[1].gauge, 7500.);
    let hp = board.enemies()[1].hp;
    assert_eq!(next(&mut board, &mut party), Some(1));
    close(hp - board.enemies()[1].hp, result.break_damage);
    assert_eq!(party.ticks.len(), 1);
    close(party.ticks[0].2, result.break_damage);
    assert_eq!((party.ticks[0].0, party.ticks[0].1), (1, 1));
    assert_eq!(board.enemies()[1].toughness, 160.);
}

#[test]
fn quantum_entanglement_stacks_once_per_attack_and_is_resisted_by_yabuli() {
    let (mut board, mut party) = new_game();
    let mut h = packet(1, 1.);
    h.toughness = 160.;
    h.element = Element::Quantum;
    assert!(attack(&mut board, &mut party, h).broke);
    close(board.enemies()[1].gauge, 10500.);
    for _ in 0..6 {
        attack(&mut board, &mut party, h);
    }
    let hp = board.enemies()[1].hp;
    assert_eq!(next(&mut board, &mut party), Some(1));
    close(hp - board.enemies()[1].hp, 0.6 * 5. * 3767.5535 * 1.5 * 4.5);

    let (mut board, mut party) = new_game();
    to_boss(&mut board, &mut party);
    let before = board.enemies()[0].gauge;
    h.target = 0;
    h.toughness = 360.;
    assert!(attack(&mut board, &mut party, h).broke);
    close(board.enemies()[0].gauge, before + 2500.);
    assert_eq!(party.rng, PyRng::new(41));
}

fn discard_opening(board: &mut StageBoard, party: &mut Party) {
    for i in 0..2 {
        assert!(attack(board, party, packet(i, 1e8)).killed);
    }
    let event = board.with_host(party, |t| t.finish());
    assert_eq!(event, BoardOutcome::NewWave);
    board.with_host(party, |t| t.resolve_due_clocks());
}

#[test]
fn external_nodes_advertise_consistent_hp_and_strict_nemesis_options() {
    for (slug, id) in [
        ("hoolay", 30126121),
        ("yabuli", 30126122),
        ("swarm-nightmare", 30127121),
        ("lance-of-fury", 30127122),
    ] {
        let summary = encounter_for_party(slug);
        let (board, _) = game(slug, None);
        assert_eq!(summary["stage_id"], id);
        assert_eq!(summary["floor"], 12);
        assert!(summary["title"].is_string());
        close(
            summary["initial_remaining"].as_f64().unwrap(),
            board.remaining(),
        );
        close(summary["opening_hp"].as_f64().unwrap(), board.enemy_hp());
        assert_eq!(
            stage_for_party(slug, Some(2)).is_ok(),
            slug == "swarm-nightmare"
        );
    }
    assert!(stage_for_party("swarm-nightmare", Some(4)).is_err());
    assert!(stage_for_party("wrong", None).is_err());
    assert!(encounter_for_party("wrong").is_null());
}

#[test]
fn hoolay_host_handles_rebel_shadow_and_initial_wolf_clock() {
    let (mut b, mut p) = game("hoolay", None);
    // An attack-specific veneer must not leak onto Elation or True DMG.
    for (tag, scale) in [("skill", 0.9), ("elation", 1.), ("true", 1.)] {
        b.with_host(&mut p, |t| t.before_hit(1, 0, tag));
        close(b.enemies()[1].damage_scale, scale);
        b.with_host(&mut p, |t| {
            t.hit(HitPacket {
                actor: 0,
                tag,
                ..packet(1, 10.)
            })
        });
        close(b.enemies()[1].damage_scale, 1.);
    }
    assert_eq!(next(&mut b, &mut p), Some(0));
    close(b.av(), 2500. / 174.24);
    b.with_host(&mut p, |t| t.on_aha());
    close(b.enemies()[0].vulnerability, 0.4);
    assert_eq!(p.state.points, 10);
    // A roll below 0.2 * 1.36 applies Imprisonment. One above it must not.
    for should_hit in [true, false] {
        let seed = (0..256)
            .find(|&seed| {
                let mut r = PyRng::new(seed);
                r.randbelow(4);
                (r.random() < 0.272) == should_hit
            })
            .unwrap();
        let mut b = b.clone();
        let mut p = p.clone();
        p.rng = PyRng::new(seed);
        assert_eq!(next(&mut b, &mut p), Some(1));
        close(b.av(), 10_000. / 227.04);
        let slot = p.hits.last().unwrap().slot;
        assert_eq!(b.can_act(slot), !should_hit);
        if should_hit {
            close(b.ally_speed_ratio(slot), -0.1);
            assert_eq!(p.advances, vec![(slot, -5000.)]);
            let mut dispelled = b.clone();
            assert!(dispelled.with_host(&mut p, |t| t.cleanse(slot)));
            assert!(dispelled.can_act(slot));
        }
        b.with_host(&mut p, |t| t.on_aha());
        assert!(b.can_act(slot));
        assert_eq!(p.state.points, 10);
    }
    discard_opening(&mut b, &mut p);
    assert_eq!(b.enemies().len(), 2);
    assert_eq!(b.next_event().unwrap().enemy, Some(1));
    close(b.next_event().unwrap().dt, 1500. / 158.4);
}

#[test]
fn nemesis_controls_advance_crit_eligibility_and_wind_shear_resistance() {
    let (mut b, mut p) = game("swarm-nightmare", Some(3));
    discard_opening(&mut b, &mut p);
    assert_eq!(next(&mut b, &mut p), Some(0));
    close(b.av(), 10_000. / 190.08);
    assert_eq!(p.advances[0].0, 3);
    assert_eq!(b.live_targets(), vec![3, 1, 0, 2, 4]);
    assert!(b.can_crit(1, 3));
    assert!(!b.can_crit(1, 2));
    for resisted in [false, true] {
        let (mut b, mut p) = (b.clone(), p.clone());
        p.effect_res = if resisted { 1. } else { 0. };
        for _ in 0..3 {
            if next(&mut b, &mut p) == Some(1) {
                break;
            }
        }
        assert_eq!(p.hits.last().unwrap().slot, 3);
        assert_eq!(b.with_host(&mut p, |t| t.cleanse(3)), !resisted);
        assert!(!b.with_host(&mut p, |t| t.cleanse(3)));
    }
}

#[test]
fn devour_armor_spear_ownership_and_healing_caps_use_host_slots() {
    let (mut b, mut p) = game("lance-of-fury", None);
    for _ in 0..6 {
        attack(&mut b, &mut p, packet(0, 1.));
    }
    assert_eq!(p.gains, vec![(1, 36.)]);
    assert_eq!(next(&mut b, &mut p), Some(1));
    let hurt = p.hits[0].slot;
    close(b.ally_def_ratio(hurt), -0.2);
    assert!(b.with_host(&mut p, |t| t.cleanse(hurt)));
    close(b.ally_def_ratio(hurt), 0.);
    let victim = (0..4).find(|&i| b.ally_hp_limit(i) < 1.).unwrap();
    close(b.ally_hp_limit(victim), 0.5);
    close(b.ally_atk_ratio(victim), -1000. / 1300.);
    attack(&mut b, &mut p, packet(1, 1.));
    close(b.ally_hp_limit(victim), 0.5 + 0.5 / 6.);
    discard_opening(&mut b, &mut p);
    assert_eq!(next(&mut b, &mut p), Some(0));
    close(b.av(), 10_000. / 158.4);
    assert!(b.next_event().unwrap().enemy.is_none());
    close(b.next_event().unwrap().dt, 0.);
    b.with_host(&mut p, |t| t.resolve_due_clocks());
    assert_eq!(b.live_targets(), vec![1, 2, 0, 3, 4]);
    close(b.ally_hp_limit(3), 0.5);
    b.with_host(&mut p, |t| t.before_hit(1, 3, "basic"));
    close(b.enemies()[1].vulnerability, 1.);
    let half = b.enemies()[1].hp * 0.5;
    b.with_host(&mut p, |t| {
        t.hit(HitPacket {
            actor: 3,
            tag: "basic",
            ..packet(1, half)
        })
    });
    close(b.enemies()[1].vulnerability, 0.);
    close(b.ally_hp_limit(3), 0.75);
    attack(&mut b, &mut p, packet(1, half));
    close(b.ally_hp_limit(3), 1.);
    close(b.enemy_hp(), b.enemies()[0].data.hp * 0.865);
}

#[test]
fn germs_apply_a_speed_penalty_and_a_separate_healing_limit() {
    let (mut b, mut p) = new_game();
    to_boss(&mut b, &mut p);
    attack(&mut b, &mut p, packet(0, 1.));
    assert_eq!(next(&mut b, &mut p), Some(1));
    assert_eq!(p.hits.last().unwrap().slot, 1);
    close(b.ally_speed_ratio(1), -0.10);
    close(b.ally_hp_limit(1), 0.90);
    close(p.state.hp[1], p.state.max_hp[1] * 0.9);
    assert!(!b.with_host(&mut p, |t| t.cleanse(1)));
    for _ in 0..3 {
        b.with_host(&mut p, |t| t.on_player_turn_end(1, false));
    }
    close(b.ally_speed_ratio(1), 0.);
    close(b.ally_hp_limit(1), 0.90);
}
