# Usage: python3 probe_03c_censor_selection.py <candidate_root>   (read-only, synthetic, in-memory)
import sys; sys.path.insert(0, sys.argv[1])
from datetime import timedelta
from pathlib import Path
from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, load_config as ls
from xauusd.research.synthetic import INITIAL_EQUITY
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config
from xauusd.research.phase03c.walk_forward import run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
SHA="a"*40; c=load_config(); cfg=ls(); ex=ExecutionConfig(INITIAL_EQUITY,**c["execution"])
man=CandidateManifest.freeze([Candidate.freeze(f"{s}-M{t}",s,t,cfg,ex,source_sha=SHA) for s in EXPERIMENTS for t in TIMEFRAMES],source_sha=SHA)
fold=list(folds(c))[0]
def run(open_tail):
    inp={tf: scenario_inputs(fold.train_start,tf) + scenario_inputs(fold.train_start+timedelta(weeks=8),tf,complete=not open_tail) for tf in TIMEFRAMES}
    r=run_fold(fold,inp,source="synthetic",manifest=man)
    return {a["candidate_id"]:(a["status"],a["score"],a["closed_trade_count"],a["terminal_open_positions"]) for a in r["training"]}, r["winner"]
for flag in (False,True):
    rows,w=run(flag); print("open_tail",flag,"winner",w)
    for k,v in sorted(rows.items()): print("  ",k,v)
print("--- flip probe")
for flag in (False,True):
    inp={tf: scenario_inputs(fold.train_start,tf) + scenario_inputs(fold.train_start+timedelta(weeks=8),tf,scenario="london_only",complete=not flag) for tf in TIMEFRAMES}
    r=run_fold(fold,inp,source="synthetic",manifest=man)
    print("open_tail",flag,"winner",r["winner"],[(a["candidate_id"],a["status"],a["score"],a["closed_trade_count"]) for a in r["training"] if a["candidate_id"].startswith(("S04","S01-M15"))])
