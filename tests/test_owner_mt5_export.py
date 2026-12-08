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
