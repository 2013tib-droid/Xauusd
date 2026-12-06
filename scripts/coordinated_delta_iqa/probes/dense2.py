"""Independent dense selection fixture with distinct scores (DIQA).
Weeks of bullish_reclaim (S01,S05 win +0.96) mixed with bollinger_reentry (S02,S05 lose -0.26)."""
import sys, os, json, time
sys.path.insert(0, os.environ["ROOT"])
from dataclasses import replace
from datetime import timedelta
from xauusd.research.config import load_config as strategy_config
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config
from xauusd.research.phase03c.walk_forward import run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
F=tuple(folds(load_config())); W=timedelta(weeks=1); SHA="4"*40
def man(*s): return CandidateManifest.freeze([Candidate.freeze(f"{n}-M5",n,5,strategy_config(),ExecutionConfig(10_000),source_sha=SHA) for n in s],source_sha=SHA)
def rows(rec): return [r for x in rec for r in scenario_inputs(x.anchor,5,scenario=x.name,resolution=x.resolution,complete=x.complete)]
def ev(f, rec, m, events=None): return run_fold(f,{5:rows(rec) if events is None else events},source="synthetic",manifest=m,dataset=rec,news=NewsFixture.for_fold(f))
def summ(r): return dict(winner=r["winner"], reason=r["selection_reason"],
    training=[dict(id=a["candidate_id"],closed=a["closed_trade_count"],score=a["score"],status=a["selection_status"],censored_open=a["censored_open_trade_count"],trace=a["trace_hash"][:16]) for a in r["training"]],
    test=None if r["test"] is None else dict(id=r["test"]["candidate_id"],closed=r["test"]["closed_trade_count"],score=r["test"]["score"],trace=r["test"]["trace_hash"][:16],warmup=r["test"]["warmup_candles"]),
    pbo=r["statistics"]["pbo"], dsr={k:v["dsr"] for k,v in r["statistics"]["candidates"].items()}, ci_status={k:v["status"] for k,v in r["statistics"]["candidates"].items()})
f=F[0]
def fixture(nbull, nboll=20, tail=False):
    # interleave: bollinger weeks at odd positions until exhausted
    names=[]; b=nbull; o=nboll
    while b or o:
        if b: names.append("bullish_reclaim"); b-=1
        if o: names.append("bollinger_reentry"); o-=1
    tr=tuple(Scenario(f.train_start+i*W,name=n) for i,n in enumerate(names))
    if tail: tr += (Scenario(f.train_start+len(names)*W,name="bullish_reclaim",complete=False),)
    return tr
test=(Scenario(f.test_start+2*W),)
case=os.environ["CASE"]; t=time.time(); out={}
C=("S05","S02","S01")
if case=="floor":
    for n in (29,30,31):
        out[n]=summ(ev(f,fixture(n)+test,man(*C)))
elif case=="tail":
    out["complete30"]=summ(ev(f,fixture(30)+test,man(*C)))
    out["tail30plus1"]=summ(ev(f,fixture(30,tail=True)+test,man(*C)))
elif case=="order":
    rec=fixture(30)+test
    a=ev(f,rec,man(*C)); b=ev(f,rec,man("S01","S02","S05"),events=list(reversed(rows(rec))))
    out["identical_reordered"]= a==b
    out["a"]=summ(a)
    ch=ev(f,fixture(30)+(replace(test[0],name="bearish_reclaim"),),man(*C))
    out["test_perturbed_training_identical"]= ch["training"]==a["training"]
    out["test_perturbed_winner_same"]= ch["winner"]==a["winner"]
    out["test_trace_changed"]= ch["test"]["trace_hash"]!=a["test"]["trace_hash"]
out["secs"]=round(time.time()-t,1)
print(json.dumps(out,indent=1,default=str))
