"""Golden step-by-step replay test for the BV1ThsT6aE5P Evanescia 0-AV clear.

Run:  python solver/test_evanescia_golden.py
"""
import roster
import universal_sim as U


def run_golden(seed: int = 2, verbose: bool = True) -> U.UniversalSim:
    units = [U.UnitSpec.from_ui(i, m) for i, m in enumerate(roster.presets()[1]["units"])]
    sim = U.UniversalSim(units, as_buff="banana", seed=seed, max_av=0.1, forced_hits=[1])
    sim.record = True
    sim.settle(0.1)

    # Exact BV1ThsT6aE5P Phase 1 sequence:
    # Eva Ult #1 -> Pearl->YG -> YG Basic -> YG Ult -> (Aha Instant) -> Aha Ult #1
    # -> Eva Ult #2 -> Eva Ult #3 (Break!) -> (let 1 E1 fire) -> Eva Ult #4 -> Aha Ult #2
    p1_seq = [
        ("ult", 0, 0),
        ("ult", 3, 1),
        ("basic", 1, -10),
        ("ult", 1, 1),
        ("wait", -1, -1),
        ("ult", 2, 2),
        ("ult", 0, 0),
        ("ult", 0, 0),
        ("wait", -1, -1),   # let 1 E1 fire after Break (line 22)
        ("ult", 0, 0),      # Eva Ult #4 (line 23)
        ("ult", 2, 2),      # Aha Ult #2 (line 24 -> kills Phase 1, leaves 1 E1 carrying over into Phase 2!)
    ]
    for a in p1_seq:
        if sim.phase == 2:
            break
        while a not in sim.legal_actions() and ("wait", -1, -1) in sim.legal_actions():
            sim.step(("wait", -1, -1))
            sim.settle(0.1)
        if a not in sim.legal_actions():
            raise AssertionError(f"P1 action {a} not legal: {sim.legal_actions()}")
        sim.step(a)
        sim.settle(0.1)

    assert sim.phase == 2, f"Expected Phase 2 after P1 sequence, got phase={sim.phase}, hp={sim.boss_hp:.0f}"
    imag = next(-11 - i for i, a in enumerate(sim.adds) if a.elem == "Imaginary")
    quan = next(-11 - i for i, a in enumerate(sim.adds) if a.elem == "Quantum")

    # Phase 2 sequence matching BV1ThsT6aE5P
    p2_seq = [
        ("skill", 2, -1),    # Aeon Aha Skill -> Evanescia + Emanator FuA
        ("skill", 0, imag),  # Evanescia Skill -> Imaginary Daybreak (yellow robot)
        ("ult", 1, 1),       # Yao Guang Ult
        ("ult", 3, 0),       # Pearl Ult -> Evanescia (before queued Aha Instant!)
        ("skill", 0, quan),  # Evanescia Skill -> Quantum Daybreak (Pearl extra turn)
        ("ult", 0, 0),       # Evanescia Ult #1
        ("ult", 0, 0),       # Evanescia Ult #2
        ("ult", 0, 0),       # Evanescia Ult #3
        ("skill", 0, -10),   # Evanescia Skill (Eagle 0 AV natural turn) -> Pommy Break!
        ("ult", 2, 2),       # Post-break finisher
        ("ult", 0, 0),
        ("ult", 0, 0),
    ]
    for a in p2_seq:
        if sim.cleared:
            break
        while a not in sim.legal_actions() and ("wait", -1, -1) in sim.legal_actions():
            sim.step(("wait", -1, -1))
            sim.settle(0.1)
        if a not in sim.legal_actions():
            raise AssertionError(
                f"P2 action {a} not legal: {sim.legal_actions()} "
                f"(hp={sim.boss_hp/1e6:.2f}M, tough={sim.boss_tough:.1f}, pommy={sim.pommy}, e={[round(x,1) for x in sim.energy]})"
            )
        sim.step(a)
        sim.settle(0.1)

    if verbose:
        p2_idx = next(i for i, line in enumerate(sim.timeline) if "PHASE 2 START" in line)
        print("\n".join(sim.timeline[p2_idx:]))
        print(f"\nRESULT: cleared={sim.cleared}, rem_av={2000.0 - sim.av:.1f}, boss_hp={sim.boss_hp:.0f}")
    assert sim.cleared and sim.av == 0.0, f"Expected 2000.0 AV clear, got cleared={sim.cleared}, av={sim.av}"
    return sim


if __name__ == "__main__":
    run_golden()
