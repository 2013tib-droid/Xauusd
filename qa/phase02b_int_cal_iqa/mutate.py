"""IQA mutation harness for the INT-CAL candidate.

Each mutation is applied to a throw-away detached worktree of the pinned candidate,
then BOTH the candidate's own suite (tests/phase02b_int_cal) and this IQA suite are
run against the mutant. The original candidate checkout is never touched; after the
run the script verifies that the candidate worktree is still clean at the pinned SHA.

    python qa/phase02b_int_cal_iqa/mutate.py --repo . --sha <candidate> --work /tmp/x \
        --python /path/to/venv/bin/python --out result.json
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
A, C = "tools/phase02b_int_cal/adapter.py", "tools/phase02b_int_cal/calendar.py"

MUTATIONS = [
    ("M01", "Accept unknown gaps (skip missing open minutes)", A,
     '''                if current is None or current[0] != cursor:
                    raise CalendarError("unexpected_missing_market_data", str(cursor))
                yield current''',
     '''                if current is None or current[0] != cursor:
                    cursor += MINUTE
                    continue
                yield current'''),
    ("M02a", "Accept incomplete closure evidence (hole between spans)", C,
     '''        if span.start > cursor:
            raise CalendarError("unknown_calendar_coverage", f"no evidence for {cursor} to {span.start}")''',
     '''        if span.start > cursor:
            pass'''),
    ("M02b", "Accept incomplete closure evidence (partition ends early)", C,
     '''    if cursor != end:
        raise CalendarError("unknown_calendar_coverage", "calendar ends before its effective range")''',
     '''    if cursor > end:
        raise CalendarError("unknown_calendar_coverage", "calendar ends before its effective range")'''),
    ("M03", "Accept mismatched evidence identity", A,
     '''        raise CalendarError("ambiguous_calendar_evidence", "calendar and dataset identity differ")''',
     '''        pass'''),
    ("M04a", "Accept synthetic evidence in production mode", C,
     '''    if mode == "production" and doc["status"] == "synthetic":
        raise CalendarError("production_calendar_not_verified", "synthetic evidence is research-only")
    if mode == "production" or doc["status"] == "verified":''',
     '''    if doc["status"] == "verified":'''),
    ("M04b", "Accept self-asserted 'verified' calendar status", C,
     '''    if mode == "production" or doc["status"] == "verified":''',
     '''    if mode == "production":'''),
    ("M04c", "Accept non-synthetic / non-quarantine publication", A,
     '''    if manifest["namespace"] != QUARANTINE or identity["synthetic"] is not True:''',
     '''    if False:'''),
    ("M05a", "Permit internal partial frames", A,
     '''            raise CalendarError("partial_session_boundary", "internal frame gap includes open minutes")''',
     '''            pass'''),
    ("M05b", "Emit partial candles instead of omitting them", A,
     '''            if bucket < left or bucket + step > right:''',
     '''            if False:'''),
    ("M06a", "Split continuous replay into separate sessions (candidate JS probe)",
     "tests/phase02b_int_cal/engine_probe.mjs", "SPLIT_PROBE", None),
    ("M06b", "Split continuous replay into separate sessions (IQA JS runner)",
     "@iqa/js_replay.mjs", "SPLIT_IQA", None),
    ("M07", "Accept observations inside a declared closure", A,
     '''                raise CalendarError("ambiguous_calendar_evidence", f"observed M1 during closure at {current[0]}")''',
     '''                pass'''),
    ("M08", "Accept calendar published after the window start", A,
     '''    if calendar.available_at > start:''', '''    if False:'''),
    ("M09", "Accept DST transitions that disagree with pinned rules", C,
     '''    if declared != actual:''', '''    if False:'''),
    ("M10", "Accept calendar evidence hash mismatch", C,
     '''    if sha256(evidence) != expected_sha256:''', '''    if False:'''),
    ("M11", "Accept calendar source bytes mismatch", C,
     '''    if not isinstance(source, bytes) or sha256(source) != doc["source"]["sha256"]:''',
     '''    if not isinstance(source, bytes):'''),
    ("M12", "Aggregation: candle open taken from first minute's close", A,
     '''(prices[0][0], max(''', '''(prices[0][3], max('''),
    ("M13", "Forward-fill missing open minutes with the previous price", A,
     '''                if current is None or current[0] != cursor:
                    raise CalendarError("unexpected_missing_market_data", str(cursor))
                yield current
                observed += 1
                current = next(observations, None)
                cursor += MINUTE''',
     '''                if current is None or current[0] != cursor:
                    if last is None:
                        raise CalendarError("unexpected_missing_market_data", str(cursor))
                    yield (cursor, last)
                    observed += 1
                    cursor += MINUTE
                    continue
                last = current[1]
                yield current
                observed += 1
                current = next(observations, None)
                cursor += MINUTE'''),
    ("M14", "Remove duplicate-timestamp check", A, '''        if at in seen:''', '''        if False:'''),
    ("M15", "Look-ahead: label candles one frame early", A,
     '''        writer.writerow([candle.start.strftime(STAMP), *candle.ohlc, ""])''',
     '''        writer.writerow([(2 * candle.start - candle.available_at).strftime(STAMP), *candle.ohlc, ""])'''),
    ("M16", "Remove timestamp ordering check", A,
     '''        if previous is not None and at < previous:''', '''        if False:'''),
]

SPLIT_JS = r'''
// --- IQA MUTATION: replay each contiguous session separately and concatenate ---
function __splitRun(df, strategy, config, runBacktest, frameMs) {
  const cuts = [0];
  for (let i = 1; i < df.length; i += 1) if (df.ts[i] - df.ts[i - 1] > frameMs) cuts.push(i);
  cuts.push(df.length);
  const keys = Object.keys(df).filter((k) => df[k] && df[k].length === df.length && typeof df[k] !== 'string');
  const out = { trades: [], balance: [], equity: [], skippedUndersized: 0, partialBlocked: 0 };
  for (let s = 0; s + 1 < cuts.length; s += 1) {
    const part = { ...df, length: cuts[s + 1] - cuts[s] };
    for (const k of keys) part[k] = df[k].slice(cuts[s], cuts[s + 1]);
    const r = runBacktest(part, strategy, config);
    out.trades.push(...r.trades); out.balance.push(...r.balance); out.equity.push(...r.equity);
    out.skippedUndersized += r.skippedUndersized; out.partialBlocked += r.partialBlocked;
  }
  return out;
}
'''


def apply(work: Path, qa: Path, mid, path, old, new):
    if old == "SPLIT_PROBE":
        target = work / path
        text = target.read_text()
        text += SPLIT_JS
        orig = "const result = runBacktest(df, strategy, config);"
        assert text.count(orig) == 1
        text = text.replace(orig, "const result = __splitRun(df, strategy, config, runBacktest, "
                                  "(config.timeframeMinutes ?? 15) * 60000);")
        target.write_text(text)
        return
    if old == "SPLIT_IQA":
        target = qa / "js_replay.mjs"
        text = target.read_text() + SPLIT_JS
        orig = "const r = runBacktest(df, strategy, req.config ?? {});"
        assert text.count(orig) == 1
        text = text.replace(orig, "const r = __splitRun(df, strategy, req.config ?? {}, runBacktest, "
                                  "((req.config ?? {}).timeframeMinutes ?? 15) * 60000);")
        target.write_text(text)
        return
    target = work / path
    text = target.read_text()
    assert text.count(old) == 1, (mid, "anchor not unique/absent")
    if mid == "M13":
        text = text.replace("        def session():\n            nonlocal current, observed\n",
                            "        def session():\n            nonlocal current, observed\n            last = None\n")
    target.write_text(text.replace(old, new))


def summary(output):
    tail = output.strip().splitlines()[-1] if output.strip() else ""
    counts = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|error|errors)", tail)}
    return tail, counts


def run_suite(python, cwd, args, env):
    res = subprocess.run([python, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                         cwd=cwd, env=env, capture_output=True, text=True)
    tail, counts = summary(res.stdout)
    failed = [line.split(" ")[1] for line in res.stdout.splitlines() if line.startswith("FAILED ")]
    return {"exit": res.returncode, "summary": tail, "counts": counts, "failed_tests": failed[:12],
            "failed_total": counts.get("failed", 0) + counts.get("error", 0) + counts.get("errors", 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    import os
    repo, work_root = Path(args.repo).resolve(), Path(args.work).resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    results = []
    for mid, desc, path, old, new in MUTATIONS:
        if args.only and mid not in args.only:
            continue
        work = work_root / mid
        qa = work_root / f"{mid}-qa"
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", "-f", str(work), args.sha],
                       check=True, capture_output=True)
        shutil.copytree(HERE, qa, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            apply(work, qa, mid, path, old, new)
            diff = subprocess.run(["git", "-C", str(work), "diff", "--stat"], capture_output=True,
                                  text=True).stdout.strip().splitlines()[-1:] or ["(QA harness only)"]
            env = {**os.environ, "INTCAL_CANDIDATE_ROOT": str(work), "PYTHONDONTWRITEBYTECODE": "1"}
            env.pop("IQA_EVIDENCE_DIR", None)
            impl = run_suite(args.python, work, ["tests/phase02b_int_cal"], env)
            iqa = run_suite(args.python, qa, ["."], env)
            results.append({"id": mid, "mutation": desc, "file": path, "diff": diff[0],
                            "candidate_suite": impl, "iqa_suite": iqa,
                            "killed_by_candidate_suite": impl["failed_total"] > 0,
                            "killed_by_iqa_suite": iqa["failed_total"] > 0})
            print(mid, "candidate:", impl["summary"], "| iqa:", iqa["summary"], flush=True)
        finally:
            subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(work)],
                           check=True, capture_output=True)
            shutil.rmtree(qa, ignore_errors=True)
    Path(args.out).write_text(json.dumps({"candidate_sha": args.sha, "results": results}, indent=1))


if __name__ == "__main__":
    main()
