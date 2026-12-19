"""RNG Hit Filter: pinned seeds, the search top-up that restarts itself, Stop, and the per-hit-order cache.

1. A small SW999 search; its final clears go into a replay store.
2. Pin hit #1 on SW999 and hit #2 on Sparxie and ask for more clears than the search found, so the
   pinned search has to run (Stop is pressed 12 s in; whatever finished stays cached).
3. Run it again: it resumes from the cache and reaches the target.
4. Run it a third time: everything comes from cache (no messages, ~0 s).
5. A replayed timeline really has the pinned hits.

Run:  python test_rng_filter.py
"""
import threading
import time

import roster
import universal_sim as U

if __name__ == "__main__":
    p = roster.presets()[0]
    st: dict = {}
    t = time.time()
    U.run_bilevel_job({"units": p["units"], "as_buff": "banana", "speed_mode": "fixed", "beam_width": 16,
                       "verify_seeds": 20, "top_k": 5, "max_av": 220.0}, replay_store=st)
    base = len(st["pool"])
    print(f"search {time.time() - t:.1f}s: {base} clears")
    f = [0, 2, None, None]
    need = base * 2
    stop, msgs = threading.Event(), []
    threading.Timer(12.0, stop.set).start()
    t = time.time()
    res = U.verify_forced_hits(st, f, 20, need=need, progress=msgs.append, should_stop=stop.is_set)
    print(f"run 1: {time.time() - t:.1f}s, stopped={res['stopped']}")
    for m in msgs:
        print("   ", m)
    msgs.clear()
    res = U.verify_forced_hits(st, f, 20, need=need, progress=msgs.append)
    n = sum(1 for m in res["stats"] if m["best"] > 0)
    assert n >= need or res["exhausted"], (n, need)
    print(f"run 2: {n}/{need} clear on the pinned order ({len(res['new'])} found by the pinned search)")
    msgs.clear()
    t = time.time()
    U.verify_forced_hits(st, f, 20, need=need, progress=msgs.append)
    assert not msgs, msgs
    print(f"run 3: all from cache in {time.time() - t:.2f}s")
    hits = [ln for ln in U.replay_rotation(st, 0, 3, f) if " hits " in ln][:2]
    assert "hits Silver Wolf" in hits[0] and "hits Sparxie" in hits[1], hits
    print("replay has the pinned hits:", [h.split("] ", 1)[1][:45] for h in hits])
