import sys, os, time, json
sys.path.insert(0, os.environ["ROOT"])
from dataclasses import replace
from datetime import timedelta
from xauusd.research.config import load_config as strategy_config
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config
from xauusd.research.phase03c.walk_forward import run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
F=tuple(folds(load_config())); W=timedelta(weeks=1); SHA="2"*40
def man(*s, tf=5): return CandidateManifest.freeze([Candidate.freeze(f"{n}-M{tf}",n,tf,strategy_config(),ExecutionConfig(10_000),source_sha=SHA) for n in s],source_sha=SHA)
def ev(f, rec, m, tf=5):
    rows=[r for x in rec for r in scenario_inputs(x.anchor,tf,scenario=x.name,resolution=x.resolution,complete=x.complete)]
    return run_fold(f,{tf:rows},source="synthetic",manifest=m,dataset=rec,news=NewsFixture.for_fold(f))
def summ(res): return dict(winner=res["winner"], reason=res["selection_reason"], tr=[(a["candidate_id"],a["closed_trade_count"],a["score"] and round(a["score"],4),a["selection_status"],a["censored_open_trade_count"]) for a in res["training"]], test=res["test"] and (res["test"]["candidate_id"],res["test"]["closed_trade_count"],res["test"]["score"],res["test"]["trace_hash"][:12]))
f=F[int(os.environ.get("FOLD","0"))]
names=os.environ.get("MIX","bullish_reclaim").split(",")
n=int(os.environ.get("N","30"))
train=tuple(Scenario(f.train_start+i*W, name=names[i%len(names)]) for i in range(n))
test=(Scenario(f.test_start+2*W),)
t=time.time()
cands=os.environ.get("C","S01,S05").split(",")
r=ev(f,train+test,man(*cands)); print(json.dumps(summ(r))); print("secs",round(time.time()-t,1))
