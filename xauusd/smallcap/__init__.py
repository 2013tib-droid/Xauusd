"""Simulator akun modal kecil (RQ-01, preregistrasi USD 100).

Modul ini mengimplementasikan mekanika akun dari
`reports/XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md`: 12 akun (fixed dan adaptive pada
0,5/1/2/3/5/7%), lot minimum, margin, stop-out, biaya, block bootstrap dan stress.

Modul ini TIDAK menghasilkan sinyal dan TIDAK menilai strategi. Ia hanya menerima aliran
peluang trade yang sudah dibekukan oleh protokol Phase 04. Selama data historis belum
qualified dan Phase 04 belum diotorisasi, satu-satunya input yang sah adalah data
sintetis berlabel, dan semua output berlabel SYNTHETIC — bukan bukti profitabilitas.
"""

BASE_RATES = (0.005, 0.01, 0.02, 0.03, 0.05, 0.07)
POLICIES = ("fixed", "adaptive")
INITIAL_EQUITY = 100.0
SEED = 20261207
BLOCK = 5
PATHS = 10_000
MIN_CLOSED_TRADES = 30
