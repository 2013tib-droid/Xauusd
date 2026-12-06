# Usage: python3 probe_03c_censor_sweep.py <candidate_root> probes/probe_03c_censor_selection.py
import sys; sys.path.insert(0, sys.argv[1]); exec(open(sys.argv[2]).read().split("def run(")[0])
from xauusd.research.synthetic import SCENARIOS
for sc1 in SCENARIOS:
  for sc2 in SCENARIOS:
    out=[]
    for flag in (False,True):
        inp={tf: scenario_inputs(fold.train_start,tf,scenario=sc1) + scenario_inputs(fold.train_start+timedelta(weeks=8),tf,scenario=sc2,complete=not flag) for tf in TIMEFRAMES}
        out.append(run_fold(fold,inp,source="synthetic",manifest=man)["winner"])
    if out[0]!=out[1]: print(sc1,sc2,out)
