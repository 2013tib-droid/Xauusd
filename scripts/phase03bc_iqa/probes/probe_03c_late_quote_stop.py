# Usage: python3 probe_03c_late_quote_stop.py <candidate_root>   (read-only, synthetic, in-memory)
import sys; sys.path.insert(0, sys.argv[1])
from datetime import datetime, timedelta, timezone
from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.phase03c.execution import Replay, OpenTrade
from xauusd.research.risk import NewsStatus, RiskGate
U=timezone.utc; cfg=load_config(); M=timedelta(minutes=1)
for res in ("M1","tick"):
    r=Replay(cfg,15,"S01",initial_equity=10000.0,news=lambda t:NewsStatus.CLEAR,resolution=res)
    T0=datetime(2024,3,5,10,0,tzinfo=U)
    # open a position directly via the gate (same as _quote does)
    q0=Quote(T0,2000.0,2000.2); r.clock=(T0,2,T0,0); r.opening=q0; r.valuation=(2000.0,2000.2)
    plan,_=RiskGate(cfg,lambda t:NewsStatus.CLEAR).plan(T0,2000.0,2000.2,1,2.0,10000.0,0,market_fill=True)
    class S: strategy_id="S01"; timeframe="M15"; regime="TRENDING"; direction="LONG"; session_end=None
    r.position=OpenTrade(S,q0,plan,1,T0)
    if res=="M1":
        r.feed_minute(Candle(T0,T0+M,T0+M,OHLC(2000,2000.5,1999.8,2000.3),OHLC(2000.2,2000.7,2000,2000.5)))
        r.feed(Quote(T0+M,2000.3,2000.5,available_at=T0+M+timedelta(seconds=1)))  # late
        r.feed_minute(Candle(T0+M,T0+2*M,T0+2*M,OHLC(2000.3,2003.1,1990.0,2003.0),OHLC(2000.5,2003.3,1990.2,2003.2)))
        r.feed(Quote(T0+2*M,2003.0,2003.2))
    else:
        r.feed(Quote(T0+timedelta(seconds=30),1990.0,1990.2,available_at=T0+timedelta(seconds=31))) # late tick showing breach
        r.feed(Quote(T0+timedelta(seconds=95),2003.0,2003.2))
    ex=[e for e in r.events if e["event"]=="EXIT"]
    print(res, [ (e["reason"],e["price"],e.get("fallback")) for e in ex], "net", r.trades[-1]["net"] if r.trades else None, "planned loss", plan.planned_loss_usd)
