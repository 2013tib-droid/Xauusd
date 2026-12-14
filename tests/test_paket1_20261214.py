"""PAKET-1-20261214. Jam buatan, unit sintetis dan ekspor DEMO."""
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from test_q3_independent import execute, opportunity
from xauusd.realtime.market_data import sdk_worker as sdk
from xauusd.smallcap.kelayakan import evaluate_profile, load_profile


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-01 READY lewat deadline")
def test_late_ready(monkeypatch):
    now = [1]
    monkeypatch.setattr(sdk, "_clock_ns", lambda: now[0])

    def receive(limit):
        now[0] += int(sdk.STARTUP_TIMEOUT * 1e9) + 1
        return sdk.mp.reduction.ForkingPickler.dumps((sdk.READY_TOKEN, "ready", 9))

    pipe = SimpleNamespace(poll=lambda timeout: True, recv_bytes=receive)
    worker = sdk.SDKWorker(Event(), None)
    result = worker._await_ready(pipe, SimpleNamespace(pid=9))
    assert result == "SDK_STARTUP_TIMEOUT"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-02 fase saat deadline")
def test_parent_resumes_after_child_finishes(monkeypatch):
    now = [1]
    worker = sdk.SDKWorker(Event(), None)
    worker.process = object()
    worker.progress = [0] * 4

    def delayed_parent():
        # Mulai pada 1 ms, selesai 160 ms, induk baru aktif di 170 ms.
        worker.progress[:] = (worker.token, 1_000_000, 160_000_000, 161_000_000)
        now[0] = 170_000_000

    monkeypatch.setattr(sdk, "_clock_ns", lambda: now[0])
    monkeypatch.setattr(sdk, "Thread", lambda **kw: SimpleNamespace(start=delayed_parent))
    monkeypatch.setattr(worker, "close", lambda **kw: None)
    with pytest.raises(sdk.AdapterError, match="SDK_TIMEOUT"):
        worker.request("connect", timeout=0.15)
    assert worker.timeout_phases == {"execution": 1}


@pytest.mark.parametrize("policy", ["fixed", "adaptive"])
@pytest.mark.parametrize("equity,lot", [(99.99999999999999, 0), (100, .01),
                                        (109.99999999999999, .01), (110, .011)])
def test_grid_and_compounding(policy, equity, lot):
    # Par lot USD 200 = 100 × (1.75 + .05 + .10) + 10.
    row = opportunity(1.75, -.7)
    result = execute([row, row], .02, policy, equity)
    assert result["lots"][0].tolist() == [lot, .01 if equity > 100 else 0]


def test_gold_export_and_verdict():
    root = Path(__file__).resolve().parents[1]
    evidence = json.loads((root / "reports/owner_evidence_20261211/mt5/mt5_symbol_spec.json")
                          .read_text(encoding="utf-8"))
    name, raw = load_profile(root / "configs/smallcap_profiles/xm_standard_gold.export_20261211.json")
    symbol = evidence["symbol"]
    assert symbol["name"] == raw["_symbol"] == "GOLD"
    assert symbol["trade_tick_size"] * raw["contract_size"] == symbol["trade_tick_value"] == 1
    assert symbol["volume_step"] == raw["lot_step"] == .001
    assert symbol["volume_min"] == raw["min_lot"] == .01
    assert raw["stop_out_level"] == evidence["account_rules"]["margin_so_so"] == 20
    result = evaluate_profile(name, raw, 100, [12, 21], .30, 3718.1)
    assert result["qualified"] is False and result["cost_basis"] == "BATAS_BAWAH"
    assert result["verdict_counts"]["TOLAK_MIN_LOT"] == len(result["rows"]) == 12
    first = evaluate_profile(name, raw, 2460, [12], .30, 3718.1)["rows"][0]
    assert first["verdict"] == "BERSYARAT"
    assert set(first["pending"]) == {"commission_per_lot_side", "slippage"}
    assert round(first["margin"]["usd"], 2) == round(evidence["margin_for_min_lot"]["buy"], 2) == 3.72
