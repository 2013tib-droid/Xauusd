import sys, os, json
sys.path.insert(0, os.environ["ROOT"])
from datetime import timedelta
from xauusd.research.config import load_config as strategy_config, EXPERIMENTS, TIMEFRAMES
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config
from xauusd.research.phase03c.walk_forward import run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.synthetic import SCENARIOS
F=tuple(folds(load_config())); f=F[0]; SHA="3"*40
print(EXPERIMENTS, TIMEFRAMES)
for tf in TIMEFRAMES:
  m=CandidateManifest.freeze([Candidate.freeze(f"{n}-M{tf}",n,tf,strategy_config(),ExecutionConfig(10_000),source_sha=SHA) for n in EXPERIMENTS],source_sha=SHA)
  for sc in SCENARIOS:
    rec=(Scenario(f.train_start+timedelta(weeks=3),name=sc),)
    rows=[r for x in rec for r in scenario_inputs(x.anchor,tf,scenario=x.name)]
    r=run_fold(f,{tf:rows},source="synthetic",manifest=m,dataset=rec,news=NewsFixture.for_fold(f))
    print(tf, sc, [(a["candidate_id"],a["closed_trade_count"],a["score"] and round(a["score"],3)) for a in r["training"] if a["closed_trade_count"]])
