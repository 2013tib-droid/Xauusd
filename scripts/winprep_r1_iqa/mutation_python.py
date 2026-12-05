"""Targeted mutation run for the R1 re-audit.

Usage: python mutation_python.py SCRATCH_CANDIDATE_WORKTREE PYTHON
Run only in a disposable worktree of the candidate: each mutant is written, tested and reverted.
"""
import subprocess, sys, pathlib
ROOT = pathlib.Path(sys.argv[1]); PY = sys.argv[2]
DEV = ["scripts/winprep_iqa/test_adversarial.py", "scripts/windows/test_winprep.py",
       "scripts/test_phase_02b_hdr2.py", "scripts/test_phase_02b_hdr2_r1.py"]
MINE = ["scripts/winprep_r1_iqa/test_independent_r1.py"]
M = [
 ("M01","IQA-01","scripts/mt5_history_export.py","            capture_authorized(request)\n","            pass\n"),
 ("M02","IQA-01","scripts/mt5_history_export.py","        permitted = (start, end) == (TARGET_START, TARGET_END)\n","        permitted = True\n"),
 ("M03","IQA-01","scripts/mt5_history_export.py","if not stage or APPROVALS.get(stage) != approval or stage not in APPROVALS:","if not stage or stage not in APPROVALS:"),
 ("M04","IQA-01","scripts/mt5_history_export.py","            authorize_history(args.stage, args.approval, args.start, args.end)\n","            pass\n"),
 ("M05","IQA-01","scripts/windows/winprep.py","    if approval != mt5.APPROVALS[args.stage] or (args.stage == \"Full\" and getattr(args, \"approve_history\", None)):","    if approval is None:"),
 ("M06","IQA-02","scripts/windows/winprep.py","        if config.exists() and mt5.read_json(config) != settings:","        if False:"),
 ("M07","IQA-02","scripts/windows/winprep.py","                if path.is_symlink() or path.read_bytes() != expected:","                if path.is_symlink():"),
 ("M08","IQA-02","scripts/windows/winprep.py","        if mt5.read_json(operation / \"desktop-plan.json\") != config:","        if False:"),
 ("M09","IQA-02","scripts/windows/winprep.py","                or request[\"approval_sha256\"] != mt5.sha256(approval_file)):","                or False):"),
 ("M10","IQA-03","scripts/windows/winprep.py","            elif target.exists() and any(item.suffix in {\".csv\", \".receipt\", \".sealed\"} for item in target.iterdir()):","            elif False:"),
 ("M11","IQA-04","scripts/mt5_history_export.py","    for attempt in entry[\"attempts\"]:\n        if \"sha256\" in attempt:\n            verify_snapshot(root, key, attempt[\"sha256\"], attempt[\"bytes\"])\n","" ),
 ("M12","IQA-04","scripts/mt5_history_export.py","            if gap:\n                raise ValueError(\"Snapshot chain is missing an earlier checkpoint\")\n","            pass\n"),
 ("M13","IQA-04","scripts/mt5_history_export.py"," or set((root / \"raw\").glob(\"*.csv\")) != chain:",":"),
 ("M14","IQA-04","scripts/mt5_history_export.py","    if set((root / \"checkpoints\").glob(\"*.chain\")) != anchors or any(","    if False and any("),
 ("M15","IQA-04","scripts/validate_broker_history.py","    verify_chain(root, plan)\n","" ),
 ("M16","IQA-05","scripts/mt5_history_export.py","    recover_attempts(root, plan)\n","" ),
 ("M17","IQA-05","scripts/mt5_history_export.py","        os.replace(path, archive / f\"{path.name}.{uuid4()}.incomplete\")","        path.unlink()"),
 ("M18","IQA-05","scripts/mt5_history_export.py","        if not intent.exists():\n            atomic_json(intent, plan)\n","" ),
 ("M19","IQA-06","scripts/hdr2_evidence.py","    data = json.loads(path.read_text(encoding=\"utf-8\"), object_pairs_hook=unique_object)","    data = json.loads(path.read_text(encoding=\"utf-8\"))"),
 ("M20","IQA-06","scripts/hdr2_evidence.py","        if artifact.is_symlink() or not artifact.is_file() or name.casefold() in mapped:","        if not artifact.exists():"),
 ("M21","IQA-06","scripts/mt5_history_export.py","    return json.loads(path.read_text(encoding=\"utf-8\"), object_pairs_hook=unique_object)","    return json.loads(path.read_text(encoding=\"utf-8\"))"),
]
def run(files):
    r = subprocess.run([PY,"-m","pytest","-q","-x","-p","no:cacheprovider",*files],cwd=ROOT,capture_output=True,text=True)
    return "KILLED" if r.returncode else "survived"
print("baseline dev", run(DEV), "mine", run(MINE))
for mid, finding, rel, old, new in M:
    path = ROOT/rel; src = path.read_text()
    if src.count(old) != 1:
        print(mid, finding, "PATTERN-NOT-UNIQUE", src.count(old)); continue
    path.write_text(src.replace(old,new))
    try:
        print(f"{mid} {finding} {rel.split('/')[-1]:28s} dev={run(DEV):8s} independent={run(MINE)}")
    finally:
        path.write_text(src)
