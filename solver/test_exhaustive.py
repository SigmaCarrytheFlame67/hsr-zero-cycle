"""Exhaustive mode checks.

1. Single-core and parallel searches agree, with and without a head start from the beam.
2. A proven route replays to exactly its proven remaining AV on that seed.
3. Out of time -> INCOMPLETE, with an upper limit no lower than the best found.
4. Stop during a proof -> INCOMPLETE ("stopped") within a few seconds.
5. The proof step of a full job lists proven routes first.

Run:  python test_exhaustive.py      (about a minute)
"""
import threading
import time

import exhaustive as E
import roster
import universal_sim as U

if __name__ == "__main__":
    units = [U.UnitSpec.from_ui(i, r, max_subs=40) for i, r in enumerate(roster.presets()[1]["units"])]
    kw = dict(as_buff="banana", max_av=220.0)
    for seed in (1, 4):
        beam = U.beam_search_top_k(units, seed=seed, width=32, top_k=10, **kw)
        a = E.exhaustive_search(units, seed=seed, time_limit=120, incumbent=beam[-1], **kw)
        b = E.exhaustive_parallel(units, seed=seed, time_limit=120, incumbent=beam[-1], **kw)
        c = E.exhaustive_parallel(units, seed=seed, time_limit=120, **kw)
        assert a["status"] == b["status"] == c["status"] == "PROVEN", (a["status"], b["status"], c["status"])
        assert a["best_rem"] == b["best_rem"] == c["best_rem"], (a["best_rem"], b["best_rem"], c["best_rem"])
        assert a["best_rem"] >= round(beam[0][0], 1), "a proof can't be worse than the beam"
        end = U.replay_timeline(units, b["path"], seed=seed, **kw)[-1]
        assert f"Remaining AV {b['best_rem']:.1f}" in end, end
        print(f"1-2. seed {seed}: PROVEN {a['best_rem']} by all three (beam best {beam[0][0]:.1f}); replay matches")

    sw = [U.UnitSpec.from_ui(i, r, max_subs=40) for i, r in enumerate(roster.presets()[0]["units"])]
    r = E.exhaustive_parallel(sw, as_buff="banana", seed=1, max_av=220.0, time_limit=4)
    assert r["status"] == "INCOMPLETE" and "time limit" in r["why"], r
    assert r["best_rem"] is None or r["upper_limit"] is None or r["upper_limit"] >= r["best_rem"], r
    print(f"3. out of time: INCOMPLETE, best {r['best_rem']}, nothing unexplored can beat {r['upper_limit']}")

    ev = threading.Event()
    threading.Timer(2.0, ev.set).start()
    t = time.time()
    r = E.exhaustive_parallel(sw, as_buff="banana", seed=2, max_av=220.0, time_limit=600, should_stop=ev.is_set)
    took = time.time() - t
    assert r["status"] == "INCOMPLETE" and "stopped" in r["why"] and took < 15, (r["status"], r["why"], took)
    print(f"4. Stop after 2s: INCOMPLETE (stopped), returned at {took:.1f}s")

    res = U.run_bilevel_job({"units": roster.presets()[1]["units"], "as_buff": "banana", "speed_mode": "fixed",
                             "beam_width": 32, "verify_seeds": 30, "top_k": 10, "max_av": 220.0,
                             "search_mode": "exhaustive", "proof_seeds": 2, "proof_time": 60})
    first = res["rotations"][: len([p for p in res["proofs"] if p["best_rem"] is not None])]
    assert all(r["proof"] for r in first) and len(res["proofs"]) == 2, res["proofs"]
    print("5. job:", [f"seed {p['seed']} {p['status']} {p['best_rem']}" for p in res["proofs"]], "-> listed first")
