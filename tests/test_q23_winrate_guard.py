"""Q23-F1: target win rate owner (>60%) bukan gate acceptance atau objektif seleksi Phase 03C.

Tes ini mengunci keadaan sekarang supaya target win rate tidak diam-diam masuk ke seleksi
kandidat atau acceptance tanpa amandemen preregistrasi yang diputuskan owner SEBELUM hasil
aktual dilihat. Kalau owner memutuskan amandemen, ubah konfigurasi lewat re-freeze resmi dan
perbarui tes ini di PR yang sama — jangan hapus tesnya.
Sintetis; tidak membaca data pasar atau holdout.
"""

import json
from pathlib import Path

from xauusd.research.phase03c import walk_forward
from xauusd.research.phase03c.protocol import select

ROOT = Path(__file__).resolve().parents[1]
FROZEN_ACCEPTANCE = {"expectancy", "profit_factor", "trades", "sharpe", "drawdown", "dsr",
                     "expectancy_lower", "stress_expectancy", "leakage"}


def _config():
    return json.loads((ROOT / "configs/phase_03c.v2.json").read_text())


def test_acceptance_keys_frozen_and_have_no_win_rate():
    acc = _config()["acceptance"]
    assert set(acc) == FROZEN_ACCEPTANCE
    assert not any("win" in k.lower() for k in acc)


def test_selection_block_has_no_win_rate():
    sel = _config()["selection"]
    assert not any("win" in k.lower() or "win" in str(v).lower() for k, v in sel.items())


def test_training_score_is_expectancy_not_win_rate():
    import inspect
    src = inspect.getsource(walk_forward._attempt)
    assert 'trade_metrics(account.trades)["expectancy_usd"]' in src
    assert "win_rate" not in src and "win_rate" not in inspect.getsource(walk_forward._train)


def test_select_prefers_expectancy_over_high_win_rate_candidate():
    """Kandidat 70% menang +0,3R / 30% kalah -1R (E = -0,09R) kalah dari 40% +2R / 60% -1R (E = +0,2R)."""
    high_wr = 0.7 * 0.3 - 0.3 * 1.0
    low_wr = 0.4 * 2.0 - 0.6 * 1.0
    assert high_wr < 0 < low_wr
    assert select({"A_high_win_rate": high_wr, "B_low_win_rate": low_wr}) == "B_low_win_rate"
