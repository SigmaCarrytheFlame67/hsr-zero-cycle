"""Bridge the web UI to the shipped solver inside one Pyodide worker."""
import json
import time

import js
from pyodide.ffi import run_sync
import universal_sim as sim

sim.WORKERS = 1  # Use the existing in-process search and verification paths.
stores = {}


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def emit(data):
    js.sendEvent(encode(data))


def probe():
    # JS Promise Integration is optional. Stop can always terminate a worker.
    try:
        run_sync(js.snooze(0))
        return True
    except (RuntimeError, TypeError, SystemError):
        return False


class Flag:
    def __init__(self, value):
        self.value = value
        self.last = 0

    def is_set(self):
        if js.hasSharedFlags:
            return js.getSignal() == self.value
        if not js.canSuspend:
            return False
        now = time.monotonic()
        if now - self.last > 0.075:
            self.last = now
            run_sync(js.snooze(0))
        return js.getSignal() == self.value


def sleep(seconds):
    if js.hasSharedFlags:
        js.rest(int(1000 * seconds))
    elif js.canSuspend:
        run_sync(js.snooze(int(1000 * seconds)))


def dispatch(kind, job_id, body):
    data = json.loads(body)
    cancel, pause = Flag(1), Flag(2)
    old_sleep = time.sleep
    time.sleep = sleep
    try:
        if kind == "relics":
            return encode(sim.build_summary(sim.units_from_payload(data)))
        if kind == "moc":
            from moc_web import render
            return encode({"page": render(data["query"])})
        if kind == "run":
            stores.clear()
            stores[job_id] = state = {}
            result = sim.run_bilevel_job(data, progress_cb=emit, cancel_event=cancel,
                                         pause_event=pause, replay_store=state)
            if not result.get("cleared"):
                emit({"type": "done", "result": result})
            return None
        state = stores.get(data["job_id"])
        if not state or "pool" not in state:
            raise ValueError("The replay is no longer in this tab. Run the search again.")
        if kind == "replay":
            return encode({"steps": sim.replay_rotation(state, int(data["pool_idx"]),
                          int(data["seed"]), data.get("forced"))})
        if kind == "filter":
            started = time.monotonic()
            elapsed = lambda: round(time.monotonic() - started, 1)
            forced = data.get("forced") or []
            result = sim.verify_forced_hits(
                state, forced, int(state.get("verify_seeds", 100)), need=int(data.get("need", 0)),
                progress=lambda m: emit(dict(type="tick", msg=m, elapsed=elapsed())),
                should_stop=cancel.is_set)
            new = [sim.rotation_info(state, n, 1, forced) for n in result["new"]]
            emit(dict(type="filter_done", stats=result["stats"], new_rotations=new,
                      stopped=result["stopped"], exhausted=result.get("exhausted", False),
                      elapsed=elapsed()))
            return None
        raise ValueError("Unknown operation")
    finally:
        time.sleep = old_sleep
