//! Cold-start non-GenAI Bilevel Search:
//! - Inner loop: Diverse Beam Search over raw `legal_actions(state)` (zero hardcoded rotation tricks).
//! - Outer loop: Discrete build/set/buff enumeration + Pattern Search over realistic 4D speed box.

use std::collections::HashSet;
use crate::sim::{Action, AsBuff, BuildConfig, State, BOSS_HP, PE, SP, SW, YG};

#[derive(Clone)]
struct Node {
    s: State,
    path: Vec<Action>,
}

fn heuristic(s: &State, av_penalty: f64) -> f64 {
    if s.cleared {
        return 1000.0 - av_penalty * s.av;
    }
    let rem_hp_m = if s.phase == 0 {
        (s.boss_hp + BOSS_HP[1]) * 1e-6
    } else {
        s.boss_hp * 1e-6
    };
    let mut add_ff_rem = 0.0;
    let mut add_alive = 0.0;
    for i in 0..s.add_count {
        if !s.adds[i].dead {
            add_alive += 1.0;
            if s.adds[i].ff {
                add_ff_rem += (16 - s.adds[i].tally.min(16)) as f64;
            }
        }
    }
    let progress = -(rem_hp_m + av_penalty * s.av)
        - 0.012 * s.boss_tough
        - 1.8 * (s.stacks as f64)
        - 0.12 * add_ff_rem
        - 0.8 * add_alive
        + (if s.broken { 4.0 } else { 0.0 });

    let economy = 0.015 * (s.pommy as f64)
        + 0.010 * (s.energy[YG] + s.energy[SP] + s.energy[PE])
        + 0.012 * (s.mmr as f64)
        + 0.010 * (s.points.min(200) as f64)
        + 1.6 * (s.extras_len as f64)
        + 1.8 * (s.pending_instants_len as f64)
        + 0.7 * (s.god as f64);

    progress + economy
}

fn diversity_key(s: &State) -> (usize, i32, u8, i32, usize, i8, u8, u8, bool) {
    (
        s.phase,
        (s.av / 6.0) as i32,
        s.stacks,
        s.god,
        s.extras_len,
        s.active_unit,
        (s.energy[PE] / 60.0) as u8,
        (s.energy[YG] / 60.0) as u8,
        s.broken,
    )
}

/// Cold-start diverse beam search on a single planning seed.
/// Returns (best_remaining_av, winning_action_path).
pub fn beam_search(cfg: BuildConfig, seed: u64, width: usize, max_av: f64) -> Option<(f64, Vec<Action>)> {
    let mut root = State::new(cfg, seed);
    root.settle(max_av);
    let mut frontier = vec![Node { s: root, path: Vec::new() }];
    let mut best_clear: Option<(f64, Vec<Action>)> = None;

    for _depth in 0..140 {
        if frontier.is_empty() {
            break;
        }
        let mut next: Vec<Node> = Vec::with_capacity(frontier.len() * 4);
        let av_cap = best_clear
            .as_ref()
            .map(|(rem, _)| (2000.0 - rem).min(max_av))
            .unwrap_or(max_av);

        for node in frontier {
            if node.s.cleared {
                let rem = 2000.0 - node.s.av;
                if best_clear.as_ref().map_or(true, |(b, _)| rem > *b) {
                    best_clear = Some((rem, node.path));
                }
                continue;
            }
            if node.s.av >= av_cap {
                continue;
            }
            let acts = node.s.legal_actions();
            for act in acts {
                let mut child = node.s;
                child.step(act);
                child.settle(av_cap);
                let mut path = node.path.clone();
                path.push(act);
                if child.cleared {
                    let rem = 2000.0 - child.av;
                    if best_clear.as_ref().map_or(true, |(b, _)| rem > *b) {
                        best_clear = Some((rem, path));
                    }
                } else if child.av < av_cap {
                    next.push(Node { s: child, path });
                }
            }
        }
        // Trim frontier with diversity buckets + top scores
        next.sort_by(|a, b| heuristic(&b.s, 0.28).partial_cmp(&heuristic(&a.s, 0.28)).unwrap());
        let mut selected = Vec::with_capacity(width);
        let mut overflow = Vec::new();
        let mut seen = HashSet::new();
        let div_cap = (width * 4) / 5;
        for n in next {
            let k = diversity_key(&n.s);
            if selected.len() < div_cap && seen.insert(k) {
                selected.push(n);
            } else {
                overflow.push(n);
            }
        }
        for n in overflow {
            if selected.len() >= width {
                break;
            }
            selected.push(n);
        }
        frontier = selected;
    }
    best_clear
}

/// Replay a discovered action path across `seeds` worlds (gracefully falling back to greedy legal action if a branch differs).
/// Returns the >=10% clear-rate Remaining AV threshold and clear fraction at that threshold.
pub fn verify_path_mc(cfg: BuildConfig, path: &[Action], seeds: u64, max_av: f64) -> (f64, f64, f64) {
    let mut rems = Vec::with_capacity(seeds as usize);
    for seed in 1..=seeds {
        let mut s = State::new(cfg, seed);
        s.settle(max_av);
        let mut idx = 0usize;
        let mut steps = 0usize;
        while !s.cleared && s.av < max_av && steps < 250 {
            steps += 1;
            let legal = s.legal_actions();
            if legal.is_empty() {
                break;
            }
            let act = if idx < path.len() && legal.contains(&path[idx]) {
                let a = path[idx];
                idx += 1;
                a
            } else {
                // Local fallback: pick first non-Wait action
                *legal.iter().find(|a| !matches!(a, Action::Wait)).unwrap_or(&legal[0])
            };
            s.step(act);
            s.settle(max_av);
        }
        rems.push(if s.cleared { 2000.0 - s.av } else { -1.0 });
    }
    rems.sort_by(|a, b| b.partial_cmp(a).unwrap());
    let k10 = ((0.10 * seeds as f64).ceil() as usize).max(1);
    let av10 = rems[k10 - 1];
    let rate10 = rems.iter().filter(|&&x| x >= av10 - 1e-6).count() as f64 / (seeds as f64);
    let med = rems[seeds as usize / 2];
    (av10, rate10, med)
}

/// Outer bilevel optimizer over realistic speed bounds + discrete sets/buffs.
pub fn bilevel_optimize() {
    let buffs = [AsBuff::Banana, AsBuff::Empire, AsBuff::Magic];
    let set_combos = [
        (false, false, false, "Mag+Cnv | Div"),
        (true, true, false, "Eag+Von | Div"),
        (false, true, true, "Mag+Von | Eag"),
        (true, true, true, "Eag+Von | Eag"),
    ];
    let techs = [SW, YG];

    println!("=== RUST COLD-START BILEVEL SEARCH (NO HARDCODED POLICIES) ===");
    let mut best_global = (-1.0f64, BuildConfig {
        panel_spd: [181.0, 201.0, 140.0, 178.0],
        as_buff: AsBuff::Banana,
        tech_archetype: YG,
        sp_eagle: true,
        sp_vonwacq: true,
        yg_eagle: false,
        sw_vonwacq: false,
    }, Vec::new());

    for &buff in &buffs {
        for &(sp_e, sp_v, yg_e, label) in &set_combos {
            let yg_cap = if yg_e { 195.0 } else { 201.0 };
            let bounds = [(155.0, 190.0), (155.0, yg_cap), (132.0, 165.0), (150.0, 180.0)];
            for &tech in &techs {
                let starts = [
                    [181.0, yg_cap, 140.0, 178.0],
                    [181.0, 177.0, 160.0, 178.0],
                    [186.0, 179.0, 165.0, 180.0],
                ];
                let mut cur_spd = starts[0];
                let mut cur_score = -1.0f64;
                let mut cur_path = Vec::new();
                for st in starts {
                    let cfg = BuildConfig { panel_spd: st, as_buff: buff, tech_archetype: tech, sp_eagle: sp_e, sp_vonwacq: sp_v, yg_eagle: yg_e, sw_vonwacq: false };
                    if let Some((_, path)) = beam_search(cfg, 5, 48, 190.0) {
                        let (av10, _, _) = verify_path_mc(cfg, &path, 30, 190.0);
                        if av10 > cur_score {
                            cur_score = av10;
                            cur_spd = st;
                            cur_path = path;
                        }
                    }
                }
                // Pattern search over realistic speeds
                for step in [6.0, 2.0, 1.0] {
                    let mut improved = true;
                    while improved {
                        improved = false;
                        for i in 0..4 {
                            for d in [step, -step] {
                                let nv = (cur_spd[i] + d).round();
                                if nv < bounds[i].0 || nv > bounds[i].1 {
                                    continue;
                                }
                                let mut cand = cur_spd;
                                cand[i] = nv;
                                let cfg = BuildConfig { panel_spd: cand, as_buff: buff, tech_archetype: tech, sp_eagle: sp_e, sp_vonwacq: sp_v, yg_eagle: yg_e, sw_vonwacq: false };
                                if let Some((_, path)) = beam_search(cfg, 5, 48, 190.0) {
                                    let (av10, _, _) = verify_path_mc(cfg, &path, 30, 190.0);
                                    if av10 > cur_score + 0.05 {
                                        cur_score = av10;
                                        cur_spd = cand;
                                        cur_path = path;
                                        improved = true;
                                    }
                                }
                            }
                        }
                    }
                }
                let cfg = BuildConfig { panel_spd: cur_spd, as_buff: buff, tech_archetype: tech, sp_eagle: sp_e, sp_vonwacq: sp_v, yg_eagle: yg_e, sw_vonwacq: false };
                let (av10, rate, med) = verify_path_mc(cfg, &cur_path, 200, 190.0);
                println!(
                    "[{:?} | {} | tech={}] SPD={:?} => >=10% AV={:.1} (rate={:.1}%, med={:.1})",
                    buff, label, tech, cur_spd, av10, rate * 100.0, med
                );
                if av10 > best_global.0 {
                    best_global = (av10, cfg, cur_path);
                }
            }
        }
    }
    println!("\nBEST GLOBAL: >=10% AV={:.1}, cfg={:?}, steps={}", best_global.0, best_global.1, best_global.2.len());
}
