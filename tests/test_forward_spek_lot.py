"""Validasi jurnal terhadap spek lot broker (TRADING_PLAN §3.2), sprint 13 Des. Sintetis."""

from datetime import datetime
import json
from pathlib import Path

import pytest

from xauusd import forward
from xauusd.forward import JurnalError

ROOT = Path(__file__).resolve().parents[1]
GOLD = json.loads((ROOT / "configs/smallcap_profiles/xm_standard_gold.export_20261211.json").read_text())
SPEK = {k: GOLD[k] for k in ("min_lot", "lot_step", "max_lot")}


def _trade(lot, baris=2):
    return forward.Trade(baris=baris, waktu=datetime(2026, 1, 6, 15, baris), sesi="london", strategi="trend",
                         arah=1, bias_h4="bullish", bias_h1="bullish", entry=2000, sl=1994, tp=2009,
                         lot=lot, risiko_usd=lot * 600 + 1, hasil_r=0.5, checklist=True)


@pytest.mark.parametrize("lot, pesan", [
    (0.01, None), (0.011, None), (0.5, None), (50, None),
    (0.009, "< lot minimum"), (0.001, "< lot minimum"), (50.001, "> lot maksimum"),
    (0.0105, "bukan kelipatan"), (0.01 + 1e-7, "bukan kelipatan"),
])
def test_lot_against_gold_spec(lot, pesan):
    (t,) = forward.audit([_trade(lot)], tahap="demo", spek_lot=SPEK)
    lot_flags = [a for a in t.pelanggaran if a.startswith("§3.2")]
    if pesan is None:
        assert lot_flags == []
    else:
        assert any(pesan in a for a in lot_flags), lot_flags


def test_without_spec_no_lot_rule_is_applied():
    (t,) = forward.audit([_trade(0.001)], tahap="demo")
    assert not any(a.startswith("§3.2") for a in t.pelanggaran)


@pytest.mark.parametrize("bad", [
    {}, {"min_lot": 0.01, "lot_step": 0.001}, {"min_lot": None, "lot_step": 0.001, "max_lot": 50},
    {"min_lot": 0.0105, "lot_step": 0.001, "max_lot": 50}, {"min_lot": 0.01, "lot_step": 0, "max_lot": 50},
    {"min_lot": 0.01, "lot_step": 0.001, "max_lot": 0.005},
])
def test_invalid_spec_fails_closed(bad):
    with pytest.raises(JurnalError, match="spek lot"):
        forward.audit([_trade(0.01)], tahap="demo", spek_lot=bad)
