# Phase 05A Test Report

Seluruh pengujian strategi memakai fixture sintetis. Jadwal, berita, harga dan kalender broker aktual belum diverifikasi. Tidak ada pengambilan final holdout atau backtest historis.

| Pemeriksaan | Hasil |
| --- | --- |
| Regresi Phase 02A–03C dan Phase 02B ALT2 | 406 lulus pada approved baseline |
| Phase 05A | 28 kasus fixture, termasuk M5 BUY dan M15 SELL ekuivalen dengan replay offline |
| Regresi gabungan kandidat | 434 lulus (406 regresi, 28 Phase 05A) |
| Legacy Python/JS parity | 9 kasus, 420 trades sintetis, 30.000 candle |
| Regresi JavaScript | 48 execution cases, 14 invalid config, 2 annualization, 4 precision boundaries |
| Regenerasi fixture legacy dan build web | Fixture identik dan build berhasil |
| Freeze dan raw dataset commit guard | Tidak ada file baseline yang berubah. Guard dataset lama lulus. |
| Demo mock | 19.062 event, 6.114 candle closed, 6.350 keputusan eksperimen. Tiga keputusan BUY adalah output fixture. |
| Demo rekaman | 6 event committed dan M1 bid/ask yang diuji. Jalankan ulang pada jurnal yang sama mempertahankan 6 event. |
| Smoke test HTTP lokal | Health 503 karena snapshot fixture sudah stale. Endpoint GET lain dan OpenAPI 200, POST 405, filter invalid 422. |

Peringatan runtime berasal dari deprecation Pandas legacy dan Starlette TestClient.

## Bukti rekayasa

- Candle diuji untuk bid/ask independen, close-only, bucket startup parsial, M5/M15/H1 causal alignment, kalender, dan missing intervals.
- Fixture memasukkan quote duplikat, out-of-order dan terlambat, source identity berbeda, serta konflik sequence. Prefix keputusan tetap identik setelah event tambahan. Gate stale, heartbeat timeout, reconnect, cooldown, probe dan shutdown diperiksa.
- Fixture transaksi gagal setelah proyeksi ditulis. Seluruh perubahan parsial di-rollback, proses dibangun ulang dari jurnal, dan retry menghasilkan satu keputusan per strategi. Restart di tengah stream menghasilkan trace identik dengan replay utuh. Mismatch konfigurasi, proyeksi yang diubah, dan concurrent writer terdeteksi.
- News unknown, news blackout, kalender unknown, stream unverified, expiry, dan warmup memblokir aksi. Tes outage berita juga menggunakan setup BUY yang sudah warm.
- Approved offline replay dan realtime menerima candle hasil fixture yang sama. Tes membandingkan trace sebelum posisi pertama, termasuk M5/S01 BUY dan M15/S01 SELL. Lihat [perbedaan semantik](../docs/PHASE_05A_SIGNAL_SERVICE_SPEC.md#hubungan-dengan-replay-offline).
- Test holdout memastikan gate menolak sumber historis sebelum iterator dapat dibaca. Warmup MT5 juga menolak permintaan fixture melalui jalur riwayat terminal.

```bash
python -m pip install -r requirements-data.txt -r requirements-realtime.txt jsonschema==4.26.0 httpx==0.28.1
export PYTHONTZPATH=""
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
node web/tests/engine_regression.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python scripts/check_phase_05a_freeze.py
python scripts/check_dataset_commit.py
```

[GitHub Actions Phase 05A](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-realtime-infrastructure) · [Contoh respons API](../examples/phase_05a/api-responses.v1.json)
