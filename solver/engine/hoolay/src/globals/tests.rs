use super::*;

fn battle() -> Battle<'static> {
    let mut b = Battle::fresh(
        &Hoolay,
        Config {
            globals: Options {
                aha: Some(106),
                sw: true,
                castorice: true,
                shared_shadow: false,
            },
            ..Default::default()
        },
        1,
        false,
    );
    b.account_wave();
    b.spawn(Hoolay.wave(1)[0]);
    b
}

#[test]
fn option_types_precedence_and_archives() {
    let options = |req: Value| Options::read(&req, true, "search");
    assert!(!options(json!({})).unwrap().active());
    assert_eq!(options(json!({"global_aha":true})).unwrap().aha, Some(94));
    let req = json!({"units":[{"global_castorice":true, "global_sw":true,"global_aha":true,"global_aha_base_spd":112},{},{},{}],"global_sw":false});
    let parsed = options(req).unwrap();
    assert!(parsed.castorice && !parsed.sw && parsed.aha == Some(112));
    for v in [
        json!({"global_aha_base_spd":80}),
        json!({"global_aha_base_spd":105}),
        json!({"global_aha":1}),
        json!({"global_sw":"false"}),
        json!({"global_castorice":null}),
        json!({"shared_shadow":1}),
    ] {
        assert!(options(v).is_err());
    }
    let shared = json!({"shared_shadow":true});
    assert!(Options::read(&shared, false, "search").is_err());
    assert!(Options::read(&shared, true, "saved").is_err());
    assert!(Options::read(&shared, true, "showcase").is_err());
}

#[test]
fn neutral_aha_needs_punchline_and_uses_account_base_speed() {
    for spd in [80, 94, 106, 108, 110, 112, 114] {
        let mut b = battle();
        b.config.globals.aha = (spd != 80).then_some(spd);
        b.wave = 2;
        b.enemies[0].gauge = 1e8;
        b.gauge.fill(1e8);
        b.gauge[H] = 10. * b.spd[H];
        b.step(WAIT);
        assert_eq!(b.av, 10.);
        assert_eq!(b.instant_gauge, 10000.);
        b.active = None;
        b.gauge[H] = 1e8;
        b.points = 5;
        b.step(WAIT);
        assert!((b.av - 10. - 10000. / f64::from(spd)).abs() < 1e-9);
        assert_eq!(b.instants.len(), 1);
        assert_eq!(b.points, 0);
    }
}

#[test]
fn firewall_first_control_then_one_normal_turn_per_ally_each_wave() {
    let mut b = battle();
    let fresh = b.account.signature();
    b.controlled(MEM);
    b.account_boundary();
    assert_eq!(b.account.signature(), fresh);
    b.controlled(H);
    assert!(!b.cc_immune(H));
    b.account_boundary();
    assert!(ALL.into_iter().all(|i| b.cc_immune(i)));
    assert!(!b.cc_immune(MEM));
    b.end_turn(H, true);
    assert!(b.cc_immune(H));
    for i in ALL {
        b.end_turn(i, false);
    }
    assert_ne!(b.account.signature(), fresh);
    b.controlled(H);
    b.account_boundary();
    assert!(!b.cc_immune(H));
    b.start_wave(2);
    assert_eq!(b.account.signature(), fresh);
    b.controlled(T);
    b.account_boundary();
    b.next_bar();
    assert!(b.cc_immune(T));
}

#[test]
fn one_lethal_action_per_battle_rescues_multiple_avatars_but_never_mem() {
    let mut b = battle();
    b.mem.present = true;
    b.mem.fraction = 1.;
    b.receive_single(MEM, 1e8, 0.);
    assert!(!b.mem.present);
    b.account_boundary();
    assert!(b.account.ready);
    for i in [H, T] {
        b.receive_single(i, 1e8, 0.);
    }
    b.account_boundary();
    assert_eq!(b.ally_hp[H], 1.);
    assert_eq!(b.ally_hp[T], 1.);
    b.start_wave(2);
    assert_eq!(b.account.cocoon[H], 2);
    b.ally_hp[H] = 2.;
    b.account_boundary();
    assert_eq!(b.account.cocoon[H], 0);
    b.receive_single(T, 1e8, 0.);
    b.receive_single(W, 1e8, 0.);
    assert_eq!(b.ally_hp[T], 0.);
    assert_eq!(b.ally_hp[W], 0.);
}

#[test]
fn mooncocoon_only_counts_normal_turns() {
    let mut b = battle();
    b.receive_single(H, 1e8, 0.);
    b.account_boundary();
    b.begin(H, true);
    assert_eq!(b.account.cocoon[H], 2);
    b.begin(H, false);
    assert_eq!(b.account.cocoon[H], 1);
    assert_eq!(b.ally_hp[H], 1.);
    b.begin(H, false);
    assert_eq!(b.ally_hp[H], 0.);
    assert!(b.stop.contains("Mooncocoon"));
}

#[test]
fn explicitly_disabled_globals_leave_archived_routes_untouched() {
    for route in [1, 16, 28, 181, 186] {
        let original = json!({"op":"saved","route":route,"verify":8});
        let disabled = json!({"op":"saved","route":route,"verify":8,"global_aha":false,"global_aha_base_spd":114,"global_sw":false,"global_castorice":false,"shared_shadow":false});
        assert_eq!(dispatch(&original).unwrap(), dispatch(&disabled).unwrap());
    }
}
