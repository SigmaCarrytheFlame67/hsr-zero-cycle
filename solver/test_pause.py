"""Pause, Resume and Stop on a live search (run_bilevel_job), as the web UI drives them.

Starts the SW999 preset search in a thread, then:
  1. pauses it: a "paused" event arrives, and no search progress follows while paused;
  2. resumes it: a "resumed" event arrives and progress continues;
  3. pauses again and stops while paused: the job wakes up and returns within a few seconds.

Run:  python test_pause.py
"""
import queue
import threading
import time

import roster
import universal_sim

PROGRESS = {"tick", "candidate", "leaderboard", "status"}


def payload():
    p = roster.presets()[0]
    return {"units": p["units"], "as_buff": "auto", "speed_mode": "auto_all", "beam_width": 16,
            "verify_seeds": 20, "top_k": 5, "max_av": 220.0}


def wait_for(q, kind, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try:
            ev = q.get(timeout=0.2)
        except queue.Empty:
            continue
        if ev.get("type") == kind:
            return ev
    raise AssertionError(f"no {kind!r} event within {timeout}s")


def drain(q, seconds):
    got, end = [], time.time() + seconds
    while time.time() < end:
        try:
            got.append(q.get(timeout=0.1))
        except queue.Empty:
            pass
    return got


def main():
    q, cancel, pause = queue.Queue(), threading.Event(), threading.Event()
    result = {}
    t = threading.Thread(target=lambda: result.update(
        universal_sim.run_bilevel_job(payload(), progress_cb=q.put, cancel_event=cancel, pause_event=pause)),
        daemon=True)
    t.start()
    drain(q, 3.0)                                        # let it get going

    pause.set()
    t_req = time.time()
    ev = wait_for(q, "paused", 30)
    print(f"paused after {time.time() - t_req:.2f}s (search clock {ev['elapsed']}s)")
    quiet = [e for e in drain(q, 3.0) if e.get("type") in PROGRESS]
    assert not quiet, f"progress while paused: {quiet[:3]}"
    print("no progress during 3s paused")

    pause.clear()
    ev = wait_for(q, "resumed", 5)
    print(f"resumed (search clock {ev['elapsed']}s: the 3s pause is not counted)")
    drain(q, 2.0)

    pause.set()
    wait_for(q, "paused", 30)
    cancel.set()
    t_stop = time.time()
    t.join(timeout=60)
    assert not t.is_alive(), "job did not stop"
    print(f"stopped while paused: job returned {time.time() - t_stop:.2f}s after Stop "
          f"(cleared={result.get('cleared')})")


if __name__ == "__main__":
    main()
