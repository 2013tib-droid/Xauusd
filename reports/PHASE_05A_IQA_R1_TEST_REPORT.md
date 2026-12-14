# Phase 05A-IQA-R1 · Laporan pengujian

Pengujian memakai fixture sintetis, Python 3.12.14 dan dependensi yang dipin. Kasus latensi memakai setup S01 BUY M5 dan S01 SELL M15 yang telah melewati warmup serta terdeteksi pada replay strategi v1. Harga untuk percobaan acceptance disesuaikan ke sisi close agar gate drift tidak mengaburkan hasil latensi. Spread dan drift adverse diuji terpisah.

## Matriks acceptance

Baris menunjukkan delay publikasi dan kolom menunjukkan delay transport quote. Clock pasar quote dimulai pada timestamp publikasi. Pada delay transport 0, ordinal quote tetap setelah ordinal publikasi. Setiap sel diuji untuk BUY M5 dan SELL M15. **E** berarti eligible. **X** berarti ditolak.

| Publikasi / transport | 0 µs | 1 µs | 100 ms | 500 ms | 1 s | 2 s | 4,999999 s | 5 s | 5,000001 s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 µs | E | E | E | E | E | E | E | X | X |
| 1 µs | E | E | E | E | E | E | X | X | X |
| 100 ms | E | E | E | E | E | E | X | X | X |
| 500 ms | E | E | E | E | E | E | X | X | X |
| 1 s | E | E | E | E | E | E | X | X | X |
| 2 s | E | E | E | E | E | E | X | X | X |
| 4,999999 s | E | X | X | X | X | X | X | X | X |
| 5 s | X | X | X | X | X | X | X | X | X |
| 5,000001 s | X | X | X | X | X | X | X | X | X |

Setiap arah menghasilkan 38 eligible dari 81 kombinasi. Dari 162 kasus, 76 eligible, termasuk 74 kasus dengan delay positif pada setidaknya satu sumbu dan 50 kasus dengan delay positif pada kedua sumbu. Tepat 5 detik memenuhi batas transport inklusif, tetapi waktu penerimaan tersebut tidak menyisakan window entry. Di atas 5 detik menghasilkan audit `QUOTE_TRANSPORT_DELAY`. Publikasi tepat +5 detik mencatat `ENTRY_DEADLINE_ELAPSED`. Publikasi di atas +5 detik mencatat `CANDLE_PUBLICATION_DELAY`.

## Adversarial dan integrasi

- Heartbeat menyegel candle setelah tick akhir yang sudah diterima. Quote setelah seal tidak merevisi candle. Quote yang diterima sebelum publikasi atau terbentuk sebelum publikasi tidak dipakai. Quote dengan timestamp sama dan ordinal lebih besar dapat diuji.
- Missing quote, M1 kosong, spread widening, drift dua arah, news blackout, blackout singkat di antara event, news/calendar unavailable, session boundary, stream unverified dan disconnect diuji. Invalidasi tetap berlaku setelah quote normal atau reconnect. Risk failure menguji minimum lot di atas budget dan bracket invalid dengan konteks eksekusi sintetis terisolasi setelah setup warm.
- Journal terkunci per konfigurasi. Reopen saat `PENDING` merekonstruksi ordinal, state dan expiry. Deduplikasi heartbeat dan quote tidak menggeser ordinal. Replay atas prefix yang sama mempertahankan history serta audit yang sudah committed setelah quote berikutnya.
- Parity menjalankan transport fixture realtime dan offline replay untuk kedua arah dengan event normalisasi identik. Isi SQLite, manifest, offset, status, market, signal dan audit cocok byte-for-byte dalam dump.
- API in-process mencakup pending, eligible, expired, health aktif, OpenAPI, filter, metode read-only dan isolasi versi. Smoke loopback v2 memakai 6 event recorded dan 23.826 event mock. Data route merespons 200. Health pada fixture yang sudah stale merespons 503.

| Pemeriksaan | Bukti |
| --- | --- |
| Regresi IQA lama | 524 tes lulus pada checkout kandidat, dengan suite baru dikecualikan dari hitungan ini. |
| Targeted v2 dan suite gabungan | JUnit dan log tersedia pada artefak CI untuk SHA yang diuji. |
| Legacy Python/JS | 9 kasus cocok, 420 trade sintetis dan 30.000 bar. JS mencakup 48 manual execution, 14 invalid config, 2 annualization dan 4 precision boundary. |
| Phase 02B | Gate HistData/decoder/closure/deadline/download/retry 12 lulus. Gate kalender/DST 6 lulus. QA resolution 14 lulus. |
| Freeze dan raw dataset guard | CI memeriksa ancestry kedua baseline, diff scope, dan tracked data. |
| Restart recovery | Reopen v2 saat pending dan saat eligible, duplicate replay serta expiry deterministik. Suite v1 tetap mencakup proses yang berhenti sebelum dan sesudah commit. |
| Offline/realtime v2 | Dua uji parity memakai BUY M5 dan SELL M15. |

```sh
export PYTHONTZPATH=''
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/realtime/test_phase_05a_latency_v2.py
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
python scripts/check_phase_05a_freeze.py
python scripts/check_dataset_commit.py
python tests/realtime/smoke_phase_05a_iqa.py
python tests/realtime/smoke_phase_05a_latency_v2.py
```

Artefak workflow berisi SHA kandidat, SHA IQA, JUnit, log pytest dan diff binary/full-index dari baseline IQA ke kandidat. [Workflow GitHub Actions untuk branch kandidat](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-latency-v2)
