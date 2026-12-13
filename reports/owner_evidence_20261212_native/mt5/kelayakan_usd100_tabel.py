"""Kelayakan ukuran posisi modal USD 100 — aritmetika spesifikasi saja.
Bukan backtest, bukan sinyal, bukan bukti profitabilitas. Sizing lewat xauusd.engine.size_position
(satu sumber kebenaran). Spesifikasi: ekspor read-only GOLD 11 Des 2026 (snapshot 12 Des BLOCKED)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from xauusd.engine import size_position

spec = json.loads((Path(__file__).resolve().parents[2] / "owner_evidence_20261211/mt5/mt5_symbol_spec.json").read_text())
s, q = spec["symbol"], spec["quote_at_export"]
CONTRACT, MIN_LOT, LEV = s["trade_contract_size"], s["volume_min"], spec["account_rules"]["leverage"]
SPREAD = round(q["ask"] - q["bid"], 2)            # USD/oz, Jumat 11 Des 14:40 UTC
COMMISSION = 0.0                                  # TIDAK diketahui (API tidak menyediakan) -> 0 = batas bawah biaya
COST_PER_LOT = (SPREAD * CONTRACT) + COMMISSION   # round-trip, USD per 1,00 lot
MARGIN_MIN = spec["margin_for_min_lot"]["buy"]
EQUITY = 100.0
print(f"Simbol {s['name']} (kontrak {CONTRACT:g} oz/lot, lot min {MIN_LOT}, step broker {s['volume_step']}, "
      f"step repo 0,01, leverage 1:{LEV}). Spread snapshot {SPREAD} USD/oz. Komisi tidak diketahui (dipakai 0).")
print(f"Margin 0,01 lot pada {q['ask']}: {MARGIN_MIN:.2f} USD. Swap long {s['swap_long']} poin/lot/malam "
      f"= {s['swap_long']*0.01:.2f} USD per 0,01 lot (Rabu 3x). Equity {EQUITY:.0f} USD.\n")
hdr = ("SL$/oz", "Risiko", "Budget$", "Lot ideal", "Lot (skip)", "Rugi@SL 0,01$", "Rugi@SL %eq", "Biaya RT 0,01$",
       "Margin 0,01$", "Modal min$", "Layak", "Alasan")
print(" | ".join(hdr)); print(" | ".join("---" for _ in hdr))
for sl in (5, 8, 12, 15, 21, 30):
    for risk in (0.5, 1, 2, 3, 5, 7):
        budget = EQUITY * risk / 100
        lot, loss = size_position(EQUITY, sl, risk, min_lot=MIN_LOT, lot_step=0.01, max_lot=s["volume_max"],
                                  undersized_policy="skip", cost_per_lot=COST_PER_LOT, contract_size=CONTRACT)
        ideal = budget / ((sl * CONTRACT) + COST_PER_LOT)
        loss_min = MIN_LOT * (sl * CONTRACT + COST_PER_LOT)
        need = loss_min / (risk / 100)
        ok = lot >= MIN_LOT
        why = ("-" if ok else f"lot ideal {ideal:.4f} < 0,01; 0,01 lot = rugi {loss_min:.2f}$ ({loss_min/EQUITY:.1%}) > budget {budget:.2f}$")
        print(f"{sl} | {risk:g}% | {budget:.2f} | {ideal:.4f} | {lot:.2f} | {loss_min:.2f} | {loss_min/EQUITY:.1%} | "
              f"{MIN_LOT*COST_PER_LOT:.2f} | {MARGIN_MIN:.2f} | {need:,.0f} | {'YA' if ok else 'TIDAK'} | {why}")
print("\nLayak = size_position(skip) menghasilkan lot >= 0,01 tanpa menaikkan risiko (TRADING_PLAN §3.2).")
print("Risiko 2-7% hanya skenario riset dari arahan owner §9; rulebook tetap 1%. Margin bukan pembatas di 1:1000;")
print("pembatasnya lot minimum. Komisi/slippage/swap aktual belum terkualifikasi (B17), jadi biaya di sini batas bawah.")
