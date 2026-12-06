"""Measure the concrete impact of NEW-06, NEW-07 and NEW-08 probes on the checkout in the CWD.

Run from the root of a checkout (R2 baseline or R3 candidate):

    python -m scripts.winprep_r3_iqa.reproduce

Prints one JSON line per probe. Synthetic fixtures and a mocked provider only. For each probe
it records whether the exporter refused, how many provider requests reached the forged or
redirected window, whether a forged receipt entered the retained ledger, whether replay
yielded fabricated rows and whether staging bytes left the private folder.
"""
import collections
import json
import shutil
import sys
import tempfile
from pathlib import Path

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources
from scripts.winprep_r3_iqa import test_independent_r3 as t


class Recorder(t.Provider):
    pass


def attempt(callable_):
    try:
        return callable_(), None
    except ValueError as error:
        return None, str(error)


def ledger_windows(root):
    return [row[1] for row in t.ledger(root)[0]]


def new06(base):
    plan = t.plan_for(3, coverage=(0, 1, 2))
    root = base / "new06"
    root.mkdir()
    t.run(root, plan, t.Provider(plan))
    key = t.keys(plan)[1]
    committed = mt.read_json(mt.checkpoint(root, key))
    forged = {**committed, "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN",
              "attempts": committed["attempts"] + [t.EMPTY_READ]}
    for field in ("file", "sha256", "bytes", "returned_rows"):
        forged.pop(field, None)
    t.write_json(mt.checkpoint(root, key).with_suffix(".pending"), forged)
    before = len(ledger_windows(root))
    provider = Recorder(plan)
    _, error = attempt(lambda: t.run(root, plan, provider, resume=True))
    return {"probe": "NEW-06 forged pending appended to a FINAL window", "refused": error,
            "requests_for_final_window": provider.calls.count(key),
            "ledger_generations_added": len(ledger_windows(root)) - before,
            "final_status": mt.read_json(mt.checkpoint(root, key))["status"]}


def interrupted(base, name):
    plan = t.plan_for(4)
    root = base / name
    root.mkdir()
    t.run(root, plan, t.Provider(plan, {0: ["drift"], 1: ["disconnect"]}))
    return root, plan


def new08_empty(base):
    root, plan = interrupted(base, "new08-empty")
    key, entry = t.forge(root, plan, 2, [t.EMPTY_READ, t.EMPTY_READ])
    t.write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    provider = Recorder(plan)
    _, error = attempt(lambda: t.run(root, plan, provider, resume=True))
    forged_in_ledger = any(json.loads(row[2])["attempts"][:2] == [t.EMPTY_READ, t.EMPTY_READ]
                           for row in t.ledger(root)[0] if row[1] == key)
    return {"probe": "NEW-08 forged two empty reads for a never-requested window", "refused": error,
            "requests_for_forged_window": provider.calls.count(key),
            "requests_for_neighbour_window": provider.calls.count(t.keys(plan)[3]),
            "forged_generation_in_ledger": forged_in_ledger}


def new08_rows(base):
    root, plan = interrupted(base, "new08-rows")
    key, entry = t.forge(root, plan, 2, [])
    lo = t.window(plan, 2)[2]
    rows = t.rows_for(lo, 4242)
    stage = mt.raw_path(root, key).with_suffix(".csv.part")
    response = mt.save_rows(rows, "m1", lo, t.window(plan, 2)[3], stage, t.CLOCK)
    # The forged first read needs its own published snapshot, as a genuine first read would have.
    shutil.copyfile(stage, root / "raw" / f"{key}.{response['sha256']}.csv")
    read = {"read_status": "HISTORY_UNKNOWN", "status": "HISTORY_UNKNOWN", "history_sync": "UNKNOWN",
            **{k: response[k] for k in ("sha256", "bytes", "returned_rows")}}
    entry.update({k: response[k] for k in response if k != "status"})
    entry.update(status="STABLE_COVERAGE_UNKNOWN", history_sync="VERIFIED_STABLE",
                 file=f"{key}.{response['sha256']}.csv",
                 attempts=[read, {**read, "status": "STABLE_COVERAGE_UNKNOWN", "history_sync": "VERIFIED_STABLE"}])
    t.write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    # Resume once more with a disconnecting provider so the forged window is not overwritten by a re-read.
    provider = Recorder(plan, default="disconnect")
    _, error = attempt(lambda: t.run(root, plan, provider, resume=True))
    replayed, replay_error = attempt(lambda: list(mt5_sources(root, "m1", collections.defaultdict(int))))
    fabricated = any(Path(item[0]).name.startswith(key) and "4242" in Path(item[0]).read_text()
                     for item in replayed or ())
    return {"probe": "NEW-08 fabricated rows claimed VERIFIED_STABLE for a never-requested window",
            "refused": error, "forged_window_requests": provider.calls.count(key),
            "replay_error": replay_error, "replay_yields_fabricated_rows": fabricated}


def new08_out_of_order(base):
    root, plan = interrupted(base, "new08-order")
    key, entry = t.forge(root, plan, 3, [t.EMPTY_READ])
    t.write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    _, error = attempt(lambda: t.run(root, plan, t.Provider(plan, default="disconnect"), resume=True))
    return {"probe": "NEW-08 out-of-order first-attempt pending (window 3 while window 2 is uncommitted)",
            "refused": error, "out_of_order_window_in_ledger": key in ledger_windows(root)}


class Emulated:
    """Junction semantics on POSIX: is_symlink() False, resolution follows the link."""

    def __init__(self, link):
        self.link = link
        self.original = Path.is_symlink

    def __enter__(self):
        link, original = self.link, self.original
        Path.is_symlink = lambda p: False if p == link else original(p)
        if hasattr(Path, "is_junction"):
            self.junction = Path.is_junction
            Path.is_junction = lambda p: True if p == link else self.junction(p)
        return self

    def __exit__(self, *exc):
        Path.is_symlink = self.original
        if hasattr(self, "junction"):
            Path.is_junction = self.junction


def new07(base, relative):
    plan = t.plan_for(2)
    root = base / ("new07-" + relative.replace("/", "-"))
    root.mkdir()
    t.run(root, plan, t.Provider(plan, {0: ["disconnect"]}))
    outside = base / ("outside-" + relative.replace("/", "-"))
    outside.mkdir()
    link = root / relative / "interrupted"
    staged = root / relative / "iqa.part"
    staged.write_bytes(b"uncommitted staging")
    link.symlink_to(outside, target_is_directory=True)
    with Emulated(link):
        _, error = attempt(lambda: t.run(root, plan, t.Provider(plan), resume=True))
    escaped = [p.name for p in outside.iterdir()]
    link.unlink()
    return {"probe": f"NEW-07 emulated junction at {relative}/interrupted (Linux emulation)", "refused": error,
            "staging_bytes_outside_private_folder": any(n.startswith("iqa.part") for n in escaped),
            "staging_left_in_place": staged.exists()}


def main():
    t.mt.time.sleep = lambda _s: None
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()
        probes = [new06, new08_empty, new08_rows, new08_out_of_order,
                  lambda b: new07(b, "raw"), lambda b: new07(b, "checkpoints")]
        for probe in probes:
            try:
                print(json.dumps(probe(base), sort_keys=True))
            except Exception as error:  # report, do not hide
                print(json.dumps({"probe": getattr(probe, "__name__", "probe"), "harness_error": repr(error)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
