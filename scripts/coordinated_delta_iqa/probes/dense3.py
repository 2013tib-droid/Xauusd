import sys, os, json
sys.path.insert(0, os.environ["ROOT"])
from dataclasses import replace
from datetime import timedelta, datetime
from xauusd.research.config import load_config as strategy_config
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config
from xauusd.research.phase03c.walk_forward import run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
F=tuple(folds(load_config())); W=timedelta(weeks=1); SHA="5"*40; f=F[0]
def man(*s): return CandidateManifest.freeze([Candidate.freeze(f"{n}-M5",n,5,strategy_config(),ExecutionConfig(10_000),source_sha=SHA) for n in s],source_sha=SHA)
def rows(rec): return [r for x in rec for r in scenario_inputs(x.anchor,5,scenario=x.name,resolution=x.resolution,complete=x.complete)]
def ev(rec,m): return run_fold(f,{5:rows(rec)},source="synthetic",manifest=m,dataset=rec,news=NewsFixture.for_fold(f))
names=["bullish_reclaim","bollinger_reentry"]*20+["bullish_reclaim"]*10
train=tuple(Scenario(f.train_start+i*W,name=n) for i,n in enumerate(names))
# test scenario placed so that it straddles the warmup window and the scoring start
test=(Scenario(f.test_start-timedelta(days=9)), Scenario(f.test_start+2*W))
m=man("S05","S02","S01")
a=ev(train+test,m)
b=ev((replace(train[0],name="bearish_reclaim"),)+train[1:]+test,m)
t=a["test"]; init=t["account_initialization"]
out=dict(winner_a=a["winner"],winner_b=b["winner"],
 s01_trace_changed=[x["trace_hash"] for x in a["training"] if x["candidate_id"]=="S01-M5"]!=[x["trace_hash"] for x in b["training"] if x["candidate_id"]=="S01-M5"],
 test_identical=a["test"]==b["test"], warmup_candles=t["warmup_candles"], init=init, first_entry_trade_id=t["first_entry"] and t["first_entry"]["trade_id"],
 first_entry_observed=t["first_entry"] and t["first_entry"]["observed_at"], scoring_start=t["scoring_start"], test_closed=t["closed_trade_count"])
print(json.dumps(out,default=str,indent=1))
