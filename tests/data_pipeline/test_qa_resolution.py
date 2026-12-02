"""Regression reproductions retained from Independent Delta QA."""

import json

import pandas as pd
import pytest
import yaml

from test_pipeline import START, blob, calendar_entry, make_run, settings, store
from xauusd.data import load_csv
from xauusd.data_pipeline.aggregate import aggregate
from xauusd.data_pipeline.cli import main
from xauusd.data_pipeline.export import export
from xauusd.data_pipeline.ingest import RateLimiter
from xauusd.data_pipeline.normalize import normalize
from xauusd.data_pipeline.report import summarize
from xauusd.data_pipeline.schema import MINUTE
from xauusd.data_pipeline.validate import validate
from xauusd.engine import Backtest, Config
from xauusd.indicators import ema, true_range
from xauusd.strategies.base import Strategy


def interval(kind, start, end):
    return {**calendar_entry(kind, start, end), "instrument": "XAUUSD"}


def pilot(tmp_path, end, intervals, missing=(), tolerance=0.005):
    cfg = settings()
    cfg["calendar"] = intervals
    cfg["max_missing_ratio"] = tolerance
    cfg["providers"]["dukascopy"]["full_ingestion_qualified"] = True
    raw = store(tmp_path / "data", cfg)
    # Every row is a quote within a genuine test minute. Omitted intervals stay absent.
    source = blob(tmp_path / "sample.bi5", [
        (i * 60_000, 2000100, 2000000, 1, 1)
        for i in range((end - START) // MINUTE) if i not in missing
    ])
    assert raw.run_one("2024-03-11T00", RateLimiter(1), source=source)["status"] == "imported"
    run = make_run(raw.root, cfg, end=end)
    normalize(run, run.inventory)
    validate(run)
    aggregate(run)
    return run, summarize(run)


@pytest.mark.parametrize("verdict", ["NOT VERIFIED", "REJECTED", "PARTIALLY ACCEPTED"])
def test_accepted_gate_rejects_any_nonaccepted_verdict(tmp_path, verdict):
    middle, end = START + 5 * MINUTE, START + 10 * MINUTE
    run, report = pilot(tmp_path, end, [interval("active", START, middle)])
    assert report["acceptance_verdict"] == "NOT VERIFIED"
    # PARTIALLY ACCEPTED is an inbound policy case reserved for future reports.
    report["acceptance_verdict"] = verdict
    with pytest.raises(ValueError, match="requires dataset verdict ACCEPTED"):
        export(run, 5, report)
    assert not (run.base("exports") / "M5.csv").exists()


@pytest.mark.parametrize("frame", [5, 15])
def test_accepted_export_blocks_missing_active_frame_under_m1_tolerance(tmp_path, frame):
    # One absent M1 makes a higher-timeframe candle incomplete. The report still
    # accepts 1/60 under a fixture-specific tolerance, so the export needs its own gate.
    end = START + 60 * MINUTE
    run, report = pilot(tmp_path, end, [interval("active", START, end)], missing={frame}, tolerance=0.02)
    assert report["acceptance_verdict"] == "ACCEPTED" and report["missing_m1"] == 1
    with pytest.raises(ValueError, match="unexpected_missing"):
        export(run, frame, report)
    assert not (run.base("exports") / f"M{frame}.csv").exists()


@pytest.mark.parametrize("foreign_identity", [
    {"feed_id": "XM-Demo"}, {"feed_id": "OtherBroker-Live"}, {"instrument": "XAGUSD"},
])
def test_mt5_cannot_inherit_foreign_market_closure(tmp_path, capsys, foreign_identity):
    start, end = START.replace(day=1), START.replace(month=4, day=1)
    cfg = settings()
    cfg["providers"]["mt5"]["feed_id"] = "XM-Live"
    cfg["calendar"] = [dict(interval("public_holiday", start, end), provider="mt5",
                            feed_id="XM-Live") | foreign_identity]
    cfg_path = tmp_path / "calendar.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))
    status = main(["ingest", "--provider", "mt5", "--offline", "--start", start.isoformat(),
                   "--end", end.isoformat(), "--config", str(cfg_path), "--data-root", str(tmp_path / "data")])
    observed = json.loads(capsys.readouterr().out)["partitions"][0]["status"]
    assert observed == "unknown_missing_data"
    assert status == 1


@pytest.mark.parametrize("frame", [5, 15])
def test_phase_02a_gap_effects_are_reproducible(tmp_path, frame):
    prices = [(100, 101, 99, 100), (100, 101, 99, 100), (100, 101, 97, 101),
              (100, 101, 99, 100), (100, 101, 99, 100), (100, 105, 99, 100)]
    index = pd.date_range("2026-03-02 07:00", periods=len(prices), freq=f"{frame}min", tz="UTC")
    full = pd.DataFrame(prices, index=index, columns=["open", "high", "low", "close"]).assign(volume=1)
    gap, reordered_gap = full.drop(full.index[2]), [0, 1, 4, 2, 3]
    path = tmp_path / "gap.csv"
    gap.iloc[reordered_gap].to_csv(path, index_label="Datetime")
    loaded = load_csv(path, "UTC")
    assert loaded.index.equals(gap.index)  # Loader sorts rows but the interval stays absent.
    assert loaded.index[2] - loaded.index[1] == 2 * frame * MINUTE
    assert true_range(full).loc[full.index[2]] == 4
    assert not ema(loaded.close, 2).loc[full.index[3]] == ema(full.close, 2).loc[full.index[3]]

    def trade(df, time_stop, signal=0):
        class FixedSignal(Strategy):
            def generate(self, df):
                result = self.empty_signals(df)
                result.iloc[signal] = [1, 98, 104, float("nan")]
                return result

        config = Config(initial_equity=50_000, spread=0, commission_per_lot=0,
                        partial_at_r=None, breakeven_at_r=None, trail_at_r=None,
                        time_stop_bars=time_stop, timeframe_minutes=frame)
        return Backtest(df, FixedSignal(), config).run().trades[0]

    full_trade, gap_trade = trade(full, None), trade(loaded, None)
    assert (full_trade.exit_reason, full_trade.exit_time) == ("sl", full.index[2])
    assert (gap_trade.exit_reason, gap_trade.exit_time) == ("tp", full.index[5])
    # An omitted TP produces the reverse change when a later SL is present.
    inverse_prices = full.copy()
    inverse_prices.loc[full.index[2], ["low", "high"]] = [99, 105]
    inverse_prices.loc[full.index[5], ["low", "high"]] = [97, 101]
    assert trade(inverse_prices, None).exit_reason == "tp"
    assert trade(inverse_prices.drop(full.index[2]), None).exit_reason == "sl"
    neutral = full.assign(open=100, close=100, low=99, high=101)
    fast, delayed = trade(neutral, 2), trade(neutral.drop(full.index[2]), 2)
    assert fast.exit_reason == delayed.exit_reason == "time_stop" and fast.bars_held == delayed.bars_held == 2
    assert (fast.exit_time, delayed.exit_time) == (full.index[3], full.index[4])
    assert trade(neutral, None, signal=1).entry_time == full.index[2]
    assert trade(neutral.drop(full.index[2]), None, signal=1).entry_time == full.index[3]


def test_diagnostic_export_is_explicit_and_uses_canonical_jsonl(tmp_path):
    middle, end = START + 5 * MINUTE, START + 10 * MINUTE
    run, report = pilot(tmp_path, end, [interval("active", START, middle)])
    flags = ["--provider", "dukascopy", "--start", START.isoformat(), "--end", end.isoformat(),
             "--timeframe", "5", "--data-root", str(run.store.root), "--offline"]
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.safe_dump(run.config))
    flags.extend(["--config", str(cfg_file)])
    assert main(["export", *flags]) == 1
    assert not run.base("diagnostics").exists()
    assert main(["export-diagnostic", *flags]) == 0
    path = run.base("diagnostics") / "M5.diagnostic.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    meta = json.loads(path.with_suffix(".json").read_text())
    assert [row["is_complete"] for row in rows] == [True, None]
    assert meta["dataset_verdict"] == report["acceptance_verdict"] == "NOT VERIFIED"
    assert meta["export_mode"] == "diagnostic" and meta["engine_compatible"] is False
    assert not (run.base("exports") / "M5.csv").exists()


@pytest.mark.parametrize("frame", [5, 15])
def test_calendar_closure_and_cutoff_pass_preflight_but_tampered_sidecar_fails(tmp_path, frame):
    from xauusd.data_pipeline.export import verify_export
    from xauusd.data_pipeline.storage import write_json

    gap_start = START + frame * MINUTE
    resume = gap_start + frame * MINUTE
    end = START + (3 * frame + 1) * MINUTE
    run, report = pilot(tmp_path, end, [
        interval("active", START, gap_start),
        interval("daily_maintenance", gap_start, resume),
        interval("active", resume, end),
    ], missing=range(frame, 2 * frame))
    assert report["acceptance_verdict"] == "ACCEPTED"
    path, meta = export(run, frame, report)
    assert meta["gaps"] == [
        {"start": gap_start, "end": resume, "status": "scheduled_closure"},
        {"start": end - MINUTE, "end": end, "status": "cutoff_edge"},
    ]
    assert list(load_csv(path, "UTC").index) == [START, resume]
    assert verify_export(run, frame)["export_mode"] == "accepted"
    meta["gaps"][0]["status"] = "unexpected_missing"
    write_json(path.with_suffix(".json"), meta)
    with pytest.raises(ValueError, match="gap or coverage"):
        verify_export(run, frame)


def test_calendar_requires_explicit_scope_and_keeps_other_provider_isolated():
    from xauusd.data_pipeline.calendar import Calendar

    end = START + MINUTE
    valid = interval("early_close", START, end)
    ambiguous = {k: v for k, v in valid.items() if k != "instrument"}
    with pytest.raises(ValueError, match="explicit instrument"):
        Calendar("dukascopy", [ambiguous])
    assert Calendar("histdata", [valid]).state(START) == "unknown_schedule"
    mt5 = dict(valid, provider="mt5", feed_id="XM-Live")
    assert Calendar("mt5", [mt5], feed_id="XM-Live").closed(START, end)
    assert not Calendar("mt5", [mt5], feed_id="XM-Demo").closed(START, end)
    with pytest.raises(ValueError, match="requires feed_id"):
        Calendar("mt5", [{k: v for k, v in mt5.items() if k != "feed_id"}], feed_id="XM-Live")
