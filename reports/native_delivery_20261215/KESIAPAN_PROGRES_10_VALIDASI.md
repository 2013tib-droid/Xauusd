# Progres 10 · Kesiapan eksekusi validasi historis (Phase 04)

Disusun 15 Des 2026 di laptop owner, kandidat `963f084573564c11e21d97a2a9579061353c1d53`.
**Tidak ada backtest historis, optimasi, atau perubahan parameter.** Yang dijalankan hanya alat status
matriks dan gladi pada fixture sintetis.

## Status: BLOCKED · 0 dari 11 sel READY · mekanika sintetis native PASS

| Bukti 15 Des (Windows, Python 3.12.10) | Hasil | Berkas bukti |
|---|---|---|
| `python -m xauusd.riset matriks` | exit 3 (BLOCKED), 0/11 sel READY | `p10_matriks_status.txt/.json` |
| `python -m xauusd.riset sintetis --jalur 200 --reps 2` | exit 0, 55 s. M5 dan M15 masing-masing 12 unit, 5 sel R3 × 12 arm, label SYNTHETIC | `p10_gladi_sintetis/manifest.json` |
| Checkout Windows standar (`core.autocrlf=true`) | **exit 2: pin SHA-256 protokol gagal** | temuan WIN-PIN-01 di bawah |

### Temuan WIN-PIN-01 (baru, MEDIUM, native)

Matriks mengunci `configs/phase_03c.v2.json` dan `configs/phase_03b.v1.json` dengan SHA-256 byte berkas.
Di checkout Windows dengan `core.autocrlf=true`, kedua berkas berisi CRLF (57 dan 33 CR), sehingga hash
berkas (`32443dc6…`, `62d4a1ec…`) berbeda dari pin. Padahal blob git-nya identik dengan pin (`38b02609…`,
`6f470e18…`). Alat menolak dengan "ambang/parameter protokol tidak boleh diubah diam-diam". Penolakannya
fail-closed dan benar secara keselamatan, tetapi berarti **R0–R4 tidak bisa dijalankan dari checkout
Windows standar**.

Malam ini alat dijalankan dari worktree terpisah `git -c core.autocrlf=false worktree add`, dan hash berkasnya
sama dengan pin. Usulan perbaikan untuk engineering cloud (perlu review):
`.gitattributes` dengan `configs/*.json -text` (atau `eol=lf`), ditambah tes yang memeriksa hash pin terhadap
`git show HEAD:<berkas>`. Jangan menormalkan CRLF di dalam alat, karena itu melemahkan arti pin.

## 1. Cakupan yang diminta vs matriks `configs/research_execution_matrix.json` (MAS-D, FROZEN_PROPOSAL)

| Diminta | Di matriks / protokol | Status kesiapan |
|---|---|---|
| Strategi M5 dan M15 | keluarga S01–S05 × TF {5, 15} = 10 kandidat (`family_size` 10) | siap secara kode; M5 butuh data (K:M5) |
| Protokol development / holdout | development 2020–2022, validasi 2023–2024, holdout 2025-01-01…2026-12-01; P7 holdout terkunci PASS; R4 butuh H:MANDAT + C:HOLDOUT | siap, holdout terkunci |
| Spread, komisi, slippage, swap | eksekusi resolusi tick bid/ask (spread dari data). Stres `spread_x1.5`, `slippage_x2`, `commission_x1.5`, `leverage_x0.5`, `joint`. Swap GOLD demo −74,84/+17,79 (v1.74 N4) | **komisi UNKNOWN (B17)**; P5 spec qualified belum lulus |
| Fixed fractional dan adaptive | `kebijakan: [fixed, adaptive]` (Q24-F1 closed terbatas) | siap sintetis |
| Modal USD 100 + tangga 250/500/1.000/2.000 | `modal_awal_usd` 100, `tangga_modal_usd` [100, 250, 500, 1000, 2000], sel R3-100…R3-2000 | siap sintetis |
| Risiko 0,5 / 1 / 2 / 3 / 5 / 7% | `risiko` [0.005 … 0.07] | siap sintetis (lihat catatan risiko) |
| Walk-forward | train 12 bulan / test 3 bulan, embargo 1 hari, warmup 7 hari | siap |
| Robustness, Monte Carlo, stress | bootstrap blok 5, 10.000 jalur (seed 20261207); DSR/PBO (8 blok); 6 skenario stres | siap sintetis |
| Manifest reproducibility | pin SHA-256 protokol, SHA matriks `90a3d780…`, manifest pra-jalan `jalankan`, manifest gladi | siap; **WIN-PIN-01** di Windows |
| Kriteria penerimaan | `acceptance`: expectancy > 0, PF ≥ 1,3, ≥ 300 trade, Sharpe ≥ 1,0, DD ≤ 15%, DSR ≥ 0,95, batas bawah expectancy > 0, expectancy stres > 0, leakage 0; seleksi `CLOSED_TRADE_EXPECTANCY_USD`, min 30 trade tertutup | beku. Target win rate 60% dilaporkan berdampingan, bukan kriteria seleksi |

**Catatan risiko.** Arm 2–7% adalah skenario simulator riset (keputusan owner B1/D6), bukan izin menaikkan
risiko. TRADING_PLAN tetap mengikat: risiko 1% per trade dan urutan §8. Protokol 03C v2 memakai 0,25% per
trade untuk portofolio. Paket 4 sudah menunjukkan USD 100 tidak memuat lot minimum 0,01 (1 oz) pada SL 10–30
di semua arm kecuali SL 5 pada 7% (TRADING_PLAN §3.2). Hasil R3-100 diperkirakan didominasi `MIN_LOT`, dan
itu harus dilaporkan apa adanya.

## 2. Gate akar (dari `matriks`, transitif)

| Gate | Sel terblokir | Pemilik |
|---|---:|---|
| K:B18-M1, K:B18-M15 (zona) | 9 | owner (D-TZ M15) + kustodian |
| K:B19-2021 | 9 | owner (sumber) + IQA (comparator) |
| K:B3 kalender | 9 | data |
| K:D-02 normalisasi | 9 | data |
| K:L5 izin backtest diagnostik | 9 | owner |
| K:PROV provenance | 9 | data |
| P:P6 gerbang kode sumber historis | 9 | engineering |
| K:M15-DEV, K:M5 | 8 | data |
| K:B2 tick bid/ask, K:B17, K:B18-2023, K:B5, K:D-01, K:XSRC, P:P1–P5 | 7 | owner / data / engineering |
| H:MANDAT, C:HOLDOUT | 1 (R4) | owner + perubahan kode terpisah |

## 3. Urutan eksekusi sesudah gate lulus (tidak dijalankan)

1. R0-M15 / R0-M5 integritas → 2. R1 diagnostik development (L5, bukan seleksi) → 3. R2 walk-forward
validasi, keluarga 10 kandidat, DSR/PBO, biaya tick → 4. R3 simulator akun per anak tangga modal pada aliran
OOS beku R2 → 5. R4 holdout sekali jalan, tanpa penyetelan ulang.

Larangan tetap berlaku: tanpa optimasi pada holdout, tanpa mengubah parameter berdasarkan hasil holdout, dan
perubahan ambang = amandemen protokol + review.

## 4. Keputusan owner yang dibutuhkan

1. B5: otorisasi Phase 04 + re-freeze protokol (P1).
2. L5: izin tertulis backtest diagnostik development.
3. D-B16-2 peta skip (P4; `configs/phase04_skip_map.proposal.json` masih usulan).
4. B17: spec broker qualified, termasuk komisi (P5).
5. Persetujuan matriks MAS-D dari FROZEN_PROPOSAL menjadi FROZEN.
