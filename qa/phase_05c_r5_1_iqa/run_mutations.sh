#!/usr/bin/env bash
# Mutation check: every R5.1 safeguard mutant must make the IQA suite fail.
# Usage: bash qa/phase_05c_r5_1_iqa/run_mutations.sh <python> <scratch dir outside the repo>
set -u
PY=$1; WORK=$2; REPO=$(git rev-parse --show-toplevel)
JOURNAL="no_pre_begin_check no_lock_held_check no_pre_commit_check no_post_commit_check marker_after_commit unguarded_views no_replay_check no_input_trigger deadline_strict_gt"
CAPTURE="capture_no_deadline capture_grace_anchor capture_no_ack_overrun"
survivors=0
for m in $JOURNAL $CAPTURE; do
  T=$WORK/$m; rm -rf "$T"; mkdir -p "$T/qa"
  git -C "$REPO" archive HEAD xauusd | tar -x -C "$T"
  cp -r "$REPO/qa/phase_05c_r5_1_iqa" "$T/qa/"; rm -rf "$T/qa/phase_05c_r5_1_iqa/__pycache__"
  f=tick_journal.py; case $m in capture_*) f=tick_capture.py;; esac
  "$PY" "$REPO/qa/phase_05c_r5_1_iqa/mutate.py" "$T/xauusd/realtime/market_data/$f" "$m" || { echo "$m APPLY_FAILED"; survivors=$((survivors+1)); continue; }
  out=$(cd "$T" && "$PY" -m pytest -q -p no:cacheprovider qa/phase_05c_r5_1_iqa/test_iqa_publication.py qa/phase_05c_r5_1_iqa/test_iqa_collector.py 2>&1 | tail -1)
  case $out in *failed*) echo "$m KILLED ($out)";; *) echo "$m SURVIVED ($out)"; survivors=$((survivors+1));; esac
done
echo "survivors=$survivors"
exit $survivors
