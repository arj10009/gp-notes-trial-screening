"""Run Exp 1 (run.py) for every PriMock57 consult, 2 consults at a time.

    python3 exp1/run_all.py                 # all 57 (consult 1 comes straight from the cache)
    python3 exp1/run_all.py day2_consultation03 day2_consultation04

Finished model calls are cached in results/raw/, so re-running after a failure or a usage limit only makes the calls
that are still missing. Stops early if 3 consults in a row fail (for example when the Max plan's usage limit is hit).
"""
import concurrent.futures as cf
import os
import sys
import threading
import time
import traceback

import run

PARALLEL = 2
STOP_AFTER = 3


def all_consults():
    return sorted(f[:-4] for f in os.listdir(os.path.join(run.DATA, "dialogues")) if f.endswith(".txt"))


def main(consults):
    lock, stop = threading.Lock(), threading.Event()
    state = {"done": [], "failed": [], "in_a_row": 0}
    t0 = time.time()

    def one(cid):
        if stop.is_set():
            return
        try:
            run.run(cid)
            with lock:
                state["done"].append(cid)
                state["in_a_row"] = 0
                print(f"### {len(state['done'])}/{len(consults)} consults done ({cid}), "
                      f"{(time.time() - t0) / 60:.1f} min", flush=True)
        except Exception as e:  # noqa: BLE001
            with lock:
                state["failed"].append(cid)
                state["in_a_row"] += 1
                print(f"### FAILED {cid}: {e}\n{traceback.format_exc(limit=2)}", flush=True)
                if state["in_a_row"] >= STOP_AFTER:
                    print(f"### stopping: {STOP_AFTER} consults in a row failed", flush=True)
                    stop.set()

    with cf.ThreadPoolExecutor(PARALLEL) as ex:
        list(ex.map(one, consults))

    skipped = [c for c in consults if c not in state["done"] and c not in state["failed"]]
    print(f"### finished in {(time.time() - t0) / 60:.1f} min: {len(state['done'])} done, "
          f"{len(state['failed'])} failed {state['failed']}, {len(skipped)} not started", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or all_consults())
