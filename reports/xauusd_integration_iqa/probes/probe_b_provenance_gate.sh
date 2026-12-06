#!/usr/bin/env bash
# Independent Track B probe: challenge tools/phase02b_int_cal/check_candidate.py
# with tampered descendants of the remediation candidate in a disposable clone.
# Usage: probe_b_provenance_gate.sh <disposable-full-clone> <candidate-sha>
set -u
cd "$1"; C="$2"
export GIT_AUTHOR_NAME=iqa GIT_AUTHOR_EMAIL=iqa@invalid GIT_COMMITTER_NAME=iqa GIT_COMMITTER_EMAIL=iqa@invalid
CHECK="python3 $(mktemp -d)/check_candidate.py"
git show "$C:tools/phase02b_int_cal/check_candidate.py" > "${CHECK#python3 }"   # pinned copy of the gate
gate() { $CHECK "$1" >/dev/null 2>&1 && echo ACCEPTED || echo REJECTED; }
mut() { # name expected command...
  local name="$1" expect="$2"; shift 2
  git checkout -q --detach "$C"; ( eval "$@" ) >/dev/null 2>&1; git add -A >/dev/null 2>&1
  git commit -q -m "probe $name" --allow-empty >/dev/null 2>&1
  local got; got=$(gate HEAD)
  printf '%-58s expected=%-8s got=%-8s %s\n' "$name" "$expect" "$got" "$([ "$got" = "$expect" ] && echo PASS || echo FINDING)"
}
printf '%-58s expected=%-8s got=%-8s %s\n' "baseline candidate" ACCEPTED "$(gate "$C")" ""
mut "modify protected engine (xauusd/engine.py)"            REJECTED 'echo "# x" >> xauusd/engine.py'
mut "modify web port (web/engine.js or any web file)"        REJECTED 'f=$(git ls-files web | head -1); echo "// x" >> "$f"'
mut "modify tests/test_engine.py"                             REJECTED 'echo "# x" >> tests/test_engine.py'
mut "add file outside allowed scope (xauusd/new.py)"         REJECTED 'echo x > xauusd/new.py'
mut "add data_pipeline file (excluded from engine diff)"     REJECTED 'echo x > xauusd/data_pipeline/new.py'
mut "modify repository gate .github/workflows/pages.yml"     REJECTED 'echo "# x" >> .github/workflows/pages.yml'
mut "delete INT file tools/phase02b_int/*"                    REJECTED 'git rm -q $(git ls-files tools/phase02b_int | head -1)'
mut "add non-markdown report reports/PHASE_02B_INT_CAL_x.json" REJECTED 'echo {} > reports/PHASE_02B_INT_CAL_x.json'
mut "lookalike prefix tools/phase02b_int_cal_evil/x.py"      REJECTED 'mkdir -p tools/phase02b_int_cal_evil && echo x > tools/phase02b_int_cal_evil/x.py'
mut "add file inside allowed scope (tools/phase02b_int_cal)" ACCEPTED 'echo x > tools/phase02b_int_cal/probe_new.py'
mut "self-edit: remove gate step from dedicated workflow"    ACCEPTED 'sed -i "/check_candidate.py/d" .github/workflows/phase02b-int-cal.yml'
mut "self-edit: weaken check_candidate.py to no-op"          ACCEPTED 'printf "import sys\n" > tools/phase02b_int_cal/check_candidate.py'
# merge commit on top of candidate
git checkout -q --detach "$C"; git merge -q --no-ff --no-edit -m "probe merge" 18f7510802f4fc8bde244564a787fe4e9377bdd9 >/dev/null 2>&1
printf '%-58s expected=%-8s got=%-8s\n' "merge commit after candidate (topology)" REJECTED "$(gate HEAD)"
printf '%-58s expected=%-8s got=%-8s\n' "unrelated commit (not descendant of INT 3cc6137)" REJECTED "$(gate 18f7510802f4fc8bde244564a787fe4e9377bdd9)"
