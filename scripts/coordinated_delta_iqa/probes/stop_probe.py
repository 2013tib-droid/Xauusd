import sys, os
sys.path.insert(0, os.environ["ROOT"])
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus, RiskGate
from xauusd.research.phase03c.execution import OpenTrade, Replay as R3
UTC=timezone.utc; CFG=load_config(); CLEAR=lambda t: NewsStatus.CLEAR
T0=datetime(2024,3,5,10,tzinfo=UTC); st=timedelta(minutes=15); m=timedelta(minutes=1)
class Sig:
    entry_at=timestamp=T0; direction="LONG"; session_end=None; feature_snapshot={"atr":2.0}
    strategy_id=source_strategy_id="S01"; regime,timeframe,config_hash="TRENDING","M15","iqa"
class SigS(Sig): direction="SHORT"
def c(t,mins,o,h,l,cl,sp=0.2): return Candle(t,t+timedelta(minutes=mins),t+timedelta(minutes=mins),OHLC(o,h,l,cl),OHLC(o+sp,h+sp,l+sp,cl+sp))
def legacy(case):
    sig = SigS() if case.startswith("short") else Sig()
    ex=Execution(CFG,15,10_000.0,CLEAR); ex.on_quote(Quote(T0,2000.0,2000.2),sig); p=ex.positions[0].plan
    ex.on_candle(c(T0,15,2000,2001,1999.5,2000.5)) if sig.direction=="LONG" else ex.on_candle(c(T0,15,2000,2000.5,1999,1999.5))
    late=lambda b,a: ex.on_quote(Quote(T0+st,b,a,available_at=T0+st+timedelta(seconds=1)),None)
    if case=="long_late":   late(2000.5,2000.7); ex.on_candle(c(T0+st,15,2000.5,2003.5,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_late_gap": late(1995.0,1995.2); ex.on_candle(c(T0+st,15,1995.0,2003.5,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_late_ambig": late(2000.5,2000.7); ex.on_candle(c(T0+st,15,2000.5,2010,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_timely_ambig": ex.on_quote(Quote(T0+st,2000.5,2000.7),None); ex.on_candle(c(T0+st,15,2000.5,2010,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_late_target_only": late(2000.5,2000.7); ex.on_candle(c(T0+st,15,2000.5,2010,2000,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_missing_quote": ex.on_candle(c(T0+st,15,2000.5,2003.5,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="long_late_mismatch": late(2000.6,2000.8); ex.on_candle(c(T0+st,15,2000.5,2003.5,1990,2003)); ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
    if case=="short_late": late(1999.5,1999.7); ex.on_candle(c(T0+st,15,1999.5,2010,1999,2001,)); ex.on_quote(Quote(T0+2*st,1997.0,1997.2),None)
    if case=="short_late_gap": late(2005.0,2005.2); ex.on_candle(c(T0+st,15,2005.0,2010,1996,1997)); ex.on_quote(Quote(T0+2*st,1997.0,1997.2),None)
    ev=[e for e in ex.events if e["event"]=="EXIT"]
    return dict(case=case, sl=p.sl, tp=p.tp, planned=round(p.planned_loss_usd,4), pnl=round(ex.balance-10_000,4), exit=[(e["reason"],e["price"],e.get("fill_basis")) for e in ev])
for k in ["long_late","short_late","long_late_gap","short_late_gap","long_late_ambig","long_timely_ambig","long_late_target_only","long_missing_quote","long_late_mismatch"]:
    print("03B",legacy(k))
def m1(case):
    side = -1 if case.startswith("short") else 1
    r=R3(CFG,15,"S01",initial_equity=10_000.0,news=CLEAR,resolution="M1")
    q0=Quote(T0,2000.0,2000.2); r.clock,r.opening,r.valuation=(T0,2,T0,0),q0,(2000.0,2000.2)
    plan,_=RiskGate(CFG,CLEAR).plan(T0,2000.0,2000.2,side,2.0,10_000.0,0,market_fill=True)
    r.position=OpenTrade(Sig() if side==1 else SigS(),q0,plan,side,T0)
    r.feed_minute(c(T0,1,2000,2000.5,1999.8,2000.3))
    late=lambda b,a: r.feed(Quote(T0+m,b,a,available_at=T0+m+timedelta(seconds=1)))
    if case=="long_late": late(2000.3,2000.5); r.feed_minute(c(T0+m,1,2000.3,2003.1,1990,2003)); r.feed(Quote(T0+2*m,2003.0,2003.2))
    if case=="long_late_gap": late(1995.0,1995.2); r.feed_minute(c(T0+m,1,1995.0,2003.1,1990,2003)); r.feed(Quote(T0+2*m,2003.0,2003.2))
    if case=="long_missing_quote": r.feed_minute(c(T0+m,1,2000.3,2003.1,1990,2003)); r.feed(Quote(T0+2*m,2003.0,2003.2))
    if case=="long_late_mismatch": late(2000.4,2000.6); r.feed_minute(c(T0+m,1,2000.3,2003.1,1990,2003)); r.feed(Quote(T0+2*m,2003.0,2003.2))
    if case=="short_late": late(2000.3,2000.5); r.feed_minute(c(T0+m,1,2000.3,2010,1997,1997.5)); r.feed(Quote(T0+2*m,1997.0,1997.2))
    if case=="short_late_gap": late(2005.0,2005.2); r.feed_minute(c(T0+m,1,2005.0,2010,1996,1997)); r.feed(Quote(T0+2*m,1997.0,1997.2))
    if case=="long_late_ambig": late(2000.3,2000.5); r.feed_minute(c(T0+m,1,2000.3,2010,1990,2003)); r.feed(Quote(T0+2*m,2003.0,2003.2))
    t=r.trades[-1] if r.trades else None
    return dict(case=case, sl=plan.sl, planned=round(plan.planned_loss_usd,4), net=t and round(t["net"],4), reason=[e.get("reason") for e in r.events if e["event"]=="EXIT"])
for k in ["long_late","short_late","long_late_gap","short_late_gap","long_late_ambig","long_missing_quote","long_late_mismatch"]:
    print("03C-M1",m1(k))
def tick(case):
    r=R3(CFG,15,"S01",initial_equity=10_000.0,news=CLEAR,resolution="tick")
    q0=Quote(T0,2000.0,2000.2); r.clock,r.opening,r.valuation=(T0,2,T0,0),q0,(2000.0,2000.2)
    plan,_=RiskGate(CFG,CLEAR).plan(T0,2000.0,2000.2,1,2.0,10_000.0,0,market_fill=True)
    r.position=OpenTrade(Sig(),q0,plan,1,T0)
    s=timedelta(seconds=10)
    r.feed(Quote(T0+s,2000.1,2000.3))
    # late tick showing a breach, then timely recovery within tick_gap
    r.feed(Quote(T0+2*s,1990.0,1990.2,available_at=T0+2*s+timedelta(seconds=1)))
    r.feed(Quote(T0+3*s,2003.0,2003.2))
    r.feed(Quote(T0+3*s+timedelta(minutes=2),2003.0,2003.2))
    t=r.trades[-1] if r.trades else None
    return dict(case=case, sl=plan.sl, planned=round(plan.planned_loss_usd,4), net=t and round(t["net"],4), reasons=[e.get("reason") for e in r.events if e["event"] in("EXIT","QUOTE_IGNORED")], open=r.position is not None)
print("03C-tick", tick("late_breach_then_recovery"))
