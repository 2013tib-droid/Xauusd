# Usage: python3 probe_03b_late_quote_stop.py <candidate_root>   (read-only, synthetic, in-memory)
# Probe F1: 03B legacy replay, late open quote + candle with known SL breach
import sys; sys.path.insert(0, sys.argv[1])
from datetime import datetime, timedelta, timezone
from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus
from dataclasses import replace
U=timezone.utc
cfg=load_config()
ex=Execution(cfg,15,10000.0,lambda t:NewsStatus.CLEAR)
T0=datetime(2024,3,5,10,0,tzinfo=U); st=timedelta(minutes=15)
class Sig: pass
s=Sig(); s.entry_at=T0; s.timestamp=T0; s.direction="LONG"; s.session_end=None
s.feature_snapshot={"atr":2.0}; s.strategy_id="S01"; s.source_strategy_id="S01"; s.config_hash="x"
ex.on_quote(Quote(T0,2000.0,2000.2),s)
p=ex.positions[0]; print("entry ref",p.plan.reference_price,"sl",p.plan.sl,"tp",p.plan.tp)
def c(o,h,l,cl,t): return Candle(t,t+st,t+st,OHLC(o,h,l,cl),OHLC(o+.2,h+.2,l+.2,cl+.2))
ex.on_candle(c(2000,2001,1999.5,2000.5,T0))
# next open quote arrives LATE (observed 1s after)
q=Quote(T0+st,2000.5,2000.7,available_at=T0+st+timedelta(seconds=1)); ex.on_quote(q,None)
# candle [T0+st, T0+2st) shows bid low 1990 (< SL) then recovers to 2003
ex.on_candle(c(2000.5,2003.5,1990.0,2003.0,T0+st))
ex.on_quote(Quote(T0+2*st,2003.0,2003.2),None)
print(ex.events[-1]); print("balance",ex.balance, "SL-loss would be", 10000-p.plan.planned_loss_usd)
