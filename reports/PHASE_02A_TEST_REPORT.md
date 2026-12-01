# Phase 02A · Hasil Pengujian

- Baseline `6511205061b80957da9a57e21801b82508137689`
- Candidate engine `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Draft [PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

## Eksekusi aktual

Handover memverifikasi ulang suite Python, job paritas lokal, regenerasi fixture, build statis, dan reproduksi pada worktree baseline baru. Pada commit laporan sebelumnya `75f9f1d140aa097cc5894722e228797f29d79743`, GitHub Actions menyelesaikan langkah uji Python, paritas JavaScript, dan pemeriksaan fixture dengan status sukses. Job build dan deploy dilewati oleh workflow PR. [GitHub Actions run #12](https://github.com/2013tib-droid/Xauusd/actions/runs/46677289082)

| Pemeriksaan | Baseline | Candidate |
|---|---:|---:|
| Semua tes Python | 55 lulus | 97 lulus |
| Regresi Python terpilih dengan API baseline | 10 gagal | 10 lulus sebagai bagian dari 97 |
| Regresi deterministik JavaScript | — | 26 skenario eksekusi, 14 konfigurasi invalid, 2 annualization lulus |
| Paritas fixture lintas runtime | 9 kasus, 529 trade cocok | 9 kasus, 420 trade cocok |
| Regenerasi fixture dan diff | — | Dua file fixture identik dengan yang dikomit |
| Build statis GitHub Pages | — | `bash web/build.sh` lulus |
| Smoke dashboard Chromium headless | — | Upload CSV, run, pemilihan strategi, grafik balance/equity, dan ekspor ledger lulus |
| Smoke Python CLI | — | Ketiga strategi dieksekusi melalui CLI dengan slippage 0,10 |
| Smoke briefing dan macro input | — | CLI `xauusd.now` menerima DXY/US10Y dan membuat HTML/JSON |

Lingkungan lokal memakai Python 3.12.14, pandas 3.1.2, NumPy 2.5.5, pytest 9.2.0, dan Node v24.22.3. Python menampilkan 89 warning deprecations pandas dari utilitas data dan tes lama. Build lokal menguji artefak situs, sedangkan publikasi Pages mengikuti workflow branch utama.

## Bukti sebelum dan sesudah

| Tes | Hasil baseline | Ekspektasi manual yang dipenuhi candidate |
|---|---|---|
| Entry SL | `end_of_data` | SL 98, BUY 0,50 lot, P/L −100 pada bar 1 |
| Entry TP | `end_of_data` | TP 104, P/L +200 pada bar 1 |
| Entry SL dan TP | `end_of_data` | SL 98 menang atas TP 104, P/L −100 |
| SELL adverse gap | Fill 102 | Open ask 104,50, P/L −225 |
| Re-entry | 3 trade | 2 trade, entry kedua di bar 3 setelah exit pertama di bar 2 |
| RR gap | 1 trade | 0 trade, entry 101 memberi reward 2 / risk 3 |
| Floating drawdown | Equity bar 1 sebesar 10.000 | Equity 9.950 dengan balance 10.000, DD 50 atau 0,50% |
| Invalidasi statis | Fill close 99 | Fill open berikutnya 98, P/L −50 |
| BE independen | `end_of_data` | `be_stop` di 100 saat partial nonaktif |
| Threshold berbeda | `be_stop` setelah partial | Partial +50 di +1R, SL −50 karena +2R belum tercapai |

Kasus lain memakai perhitungan manual. Sizing berkomisi memberi 0,47 lot, dari 100 / (2 × 100 + 10) dibulatkan turun. Gross rugi 94 dan komisi 4,70 menghasilkan net −98,70. Slippage 0,25 pada kedua sisi BUY stop menghasilkan entry 100,25, exit 97,75, dan risiko 100 pada 0,40 lot. Expected Sharpe untuk return [0,25, 0] dengan sample standard deviation adalah 190,49 pada M5 dan 109,98 pada M15. Dengan leverage 2, posisi 1,5 lot pada entry 100 membutuhkan margin 7.500. Close 90 memberi equity 8.500 dan margin 6.750 (125,93%), sehingga stop-out 130% dijadwalkan dan diisi pada open 99.

## Reproduksi candidate

```bash
python -m pip install -r requirements.txt
python -m pytest tests/ -q
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python -m xauusd.run --data web/tests/fixture.csv.gz --strategy all --slippage 0.10
python -m xauusd.now --data web/tests/fixture.csv.gz --source-tz UTC \
  --now 2026-11-13T12:00:00Z --macro DXY=99.30:-0.25 --macro US10Y=4.12:1.8 \
  --out /tmp/xau-phase-brief.html --json /tmp/xau-phase-brief.json
```

Untuk smoke dashboard, layani hasil build dengan `python -m http.server 3000 -d _site`. Ekstrak fixture existing dengan `gzip -dc web/tests/fixture.csv.gz > /tmp/xau-fixture.csv`. Unggah CSV, pilih UTC dan M15, isi modal 50.000 serta slippage 0,10, dan jalankan backtest. Pilih strategi Trend. Periksa kedua kurva, tile Gross P/L dan CSV ekspor yang memuat kolom `gross_pnl` serta `commission`.

## Reproduksi baseline

Dari working tree candidate, gunakan worktree terpisah. Perintah pertama di dalam subshell menguji baseline asli sebelum menambah file tes candidate.

```bash
baseline=/tmp/xau-phase-02a-baseline
candidate=$PWD
git worktree add --detach "$baseline" 6511205061b80957da9a57e21801b82508137689
(cd "$baseline" && python -m pytest tests/ -q && node web/tests/parity.mjs)
cp "$candidate/tests/test_phase_02a.py" "$baseline/tests/"
cp "$candidate/web/tests/engine_cases.json" "$baseline/web/tests/"
(
  cd "$baseline"
  python -m pytest -q --tb=short \
    'tests/test_phase_02a.py::test_manual_engine_case[entry SL]' \
    'tests/test_phase_02a.py::test_manual_engine_case[entry TP]' \
    'tests/test_phase_02a.py::test_manual_engine_case[entry SL and TP]' \
    'tests/test_phase_02a.py::test_manual_engine_case[SELL adverse gap]' \
    'tests/test_phase_02a.py::test_manual_engine_case[re-entry chronological]' \
    'tests/test_phase_02a.py::test_manual_engine_case[reject RR after entry gap]' \
    'tests/test_phase_02a.py::test_manual_engine_case[floating drawdown before flat exit]' \
    'tests/test_phase_02a.py::test_manual_engine_case[static invalidation fills next open]' \
    'tests/test_phase_02a.py::test_manual_engine_case[standalone BE without costs]' \
    'tests/test_phase_02a.py::test_manual_engine_case[partial and different breakeven thresholds]'
)
```

Worktree baseline baru menghasilkan `55 passed, 63 warnings` untuk suite existing, disusul paritas lama 9 kasus dan 529 trade. Subshell regresi menghasilkan `10 failed, 10 warnings` dengan exit code 1 pada baseline. Suite kandidat yang dijalankan ulang menghasilkan `97 passed, 89 warnings` dengan exit code 0. Semua sepuluh skenario pembanding termasuk dalam suite kandidat. Data yang telah tersedia dan candle manual digunakan untuk pengujian mekanik engine. Lihat [cakupan paritas](PHASE_02A_PARITY_REPORT.md) dan [batasan](PHASE_02A_KNOWN_LIMITATIONS.md).
