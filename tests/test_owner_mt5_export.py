"""Alat ekspor MT5 owner: baca saja, tanpa data identitas akun."""

import ast
from pathlib import Path
from types import SimpleNamespace

from tools.owner.export_mt5_symbol_spec import draft_spec, export

SRC = Path(__file__).resolve().parents[1] / "tools/owner/export_mt5_symbol_spec.py"


class FakeMT5:
    ORDER_TYPE_BUY, ORDER_TYPE_SELL = 0, 1

    def __init__(self):
        self.calls = []

    def initialize(self):
        return True

    def shutdown(self):
        self.calls.append("shutdown")

    def last_error(self):
        return (0, "")

    def account_info(self):
        return SimpleNamespace(login=123456, name="Secret Name", server="XMGlobal-Demo", currency="USD",
                               leverage=1000, margin_so_mode=0, margin_so_call=50.0, margin_so_so=20.0,
                               trade_mode=0, limit_orders=200, email="x@example.invalid")

    def symbol_select(self, name, on):
        return True

    def symbol_info(self, name):
        if name != "GOLD":
            return None
        return SimpleNamespace(name="GOLD", trade_contract_size=100.0, volume_min=0.01, volume_step=0.01,
                               volume_max=50.0, spread=25, digits=2, point=0.01, swap_long=-50.0,
                               swap_short=20.0)

    def symbol_info_tick(self, name):
        return SimpleNamespace(bid=2650.0, ask=2650.25, time=1)

    def order_calc_margin(self, kind, name, vol, price):
        self.calls.append(("calc", kind))
        return round(vol * 100 * price / 1000, 2)

    def terminal_info(self):
        return SimpleNamespace(build=4755)


def test_export_omits_identity_and_never_trades():
    mt5 = FakeMT5()
    ev = export(mt5)
    text = repr(ev)
    for secret in ("123456", "Secret Name", "XMGlobal", "example.invalid"):
        assert secret not in text
    assert ev["account_rules"]["trade_mode_label"] == "DEMO"
    assert ev["margin_for_min_lot"]["buy"] == 2.65
    assert mt5.calls[-1] == "shutdown"


def test_source_has_no_order_sending_calls():
    names = {n.attr for n in ast.walk(ast.parse(SRC.read_text())) if isinstance(n, ast.Attribute)}
    assert not names & {"order_send", "order_check", "positions_get", "history_deals_get"}


def test_draft_spec_is_never_qualified_and_leaves_costs_unknown():
    d = draft_spec(export(FakeMT5()))
    assert d["qualified"] is False
    assert d["commission_per_lot_side"] is None and d["slippage"] is None
    assert (d["contract_size"], d["min_lot"], d["leverage"], d["stop_out_level"]) == (100.0, 0.01, 1000, 20.0)


# --- v1.26: simbol bersufiks XM (GOLD.i#, GOLDmicro), akun USC, dan cek konsistensi -------------

class SuffixMT5(FakeMT5):
    """Terminal akun Ultra Low: simbol 'GOLD.i#', step 0,001 (sesuai laporan owner 9 Des)."""

    def __init__(self, currency="USD", tick_value=1.0, margin_factor=1.0, symbols=("GOLD.i#",)):
        super().__init__()
        self.currency, self.tick_value, self.margin_factor, self.symbols = currency, tick_value, margin_factor, symbols

    def account_info(self):
        acct = super().account_info()
        acct.currency = self.currency
        return acct

    def symbol_info(self, name):
        if name not in self.symbols:
            return None
        cs = 1.0 if "micro" in name else 100.0
        return SimpleNamespace(name=name, trade_contract_size=cs, volume_min=0.01, volume_step=0.001,
                               volume_max=50.0, trade_tick_size=0.01, trade_tick_value=self.tick_value * cs / 100,
                               currency_profit="USD", digits=2, point=0.01)

    def symbols_get(self, group=None):
        return [SimpleNamespace(name=n) for n in self.symbols if "GOLD" in n and group == "*GOLD*"]

    def order_calc_margin(self, kind, name, vol, price):
        cs = 1.0 if "micro" in name else 100.0
        return round(vol * cs * price / 1000 * self.margin_factor, 2)


def test_suffixed_symbol_is_discovered_and_consistent():
    ev = export(SuffixMT5())
    assert ev["symbol"]["name"] == "GOLD.i#"
    assert ev["symbol"]["volume_step"] == 0.001
    assert ev["checks"] == []
    d = draft_spec(ev)
    assert d["lot_step"] == 0.001 and d["_symbol"] == "GOLD.i#" and d["_checks"] == []


def test_cent_account_is_flagged_not_silently_treated_as_usd():
    ev = export(SuffixMT5(currency="USC"))
    assert "ACCOUNT_CURRENCY_NOT_USD:USC" in ev["checks"]
    assert draft_spec(ev)["_account_currency"] == "USC"


def test_margin_and_tick_value_mismatch_are_reported():
    ev = export(SuffixMT5(tick_value=0.5, margin_factor=2.0))
    assert any(c.startswith("TICK_VALUE_MISMATCH") for c in ev["checks"])
    assert sum(c.startswith("MARGIN_MODEL_MISMATCH") for c in ev["checks"]) == 2


def test_missing_data_is_unchecked_not_passed():
    ev = export(FakeMT5())  # tanpa trade_tick_size
    assert "TICK_VALUE_UNCHECKED" in ev["checks"]


def test_all_flag_exports_standard_and_micro_separately(tmp_path, capsys):
    from tools.owner.export_mt5_symbol_spec import main
    mt5 = SuffixMT5(symbols=("GOLD.i#", "GOLDmicro"))
    main(["--out", str(tmp_path), "--all"], mt5=mt5)
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["mt5_symbol_spec_GOLD.i_.json", "mt5_symbol_spec_GOLDmicro.json",
                     "smallcap_spec_GOLD.i_.draft.json", "smallcap_spec_GOLDmicro.draft.json"]
    import json
    micro = json.loads((tmp_path / "smallcap_spec_GOLDmicro.draft.json").read_text())
    assert micro["contract_size"] == 1.0 and micro["qualified"] is False


def test_explicit_unknown_symbol_fails_closed():
    import pytest
    with pytest.raises(SystemExit, match="SYMBOL_NOT_FOUND"):
        export(SuffixMT5(), "GOLDmicro")


def test_filled_draft_with_annotations_loads_but_stays_unqualified(tmp_path):
    import json
    from xauusd.smallcap.spec import BrokerSpec
    d = draft_spec(export(SuffixMT5()))
    d.update(commission_per_lot_side=0.0, slippage=0.05, financing_per_lot_night=0.0)
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(d))
    spec = BrokerSpec.load(p)
    assert spec.lot_step == 0.001 and spec.qualified is False
    assert spec.qualification_problems()  # tetap belum qualified
