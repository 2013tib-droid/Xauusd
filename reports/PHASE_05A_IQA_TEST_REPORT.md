# Phase 05A IQA Test Report

Fixture sintetis dijalankan pada Python 3.12.14, Node 24.22.3 dan SQLite 3.53.1. Runner memakai tzdata dan dependensi Python yang dipin di workflow Phase 05A. Bukti kandidat asli dibuat pada checkout persis 683fff5f110711e3f5650255bc272f48b9320c80 sebelum setiap perbaikan terkait. [Log reproduksi asli](phase_05a_iqa/reproduction-original.log)

| Item | Hasil lokal |
| --- | --- |
| Approved research baseline 4d0b52b1ef15fcc23638f6d2339f77d75a3d2120 | 406 lulus |
| Phase 05A original pada suite yang sudah ada | 434 lulus |
| IQA original, kasus reproduksi terpilih | 31 gagal sesuai kondisi yang diaudit |
| Phase 05A revised, suite gabungan | 524 lulus, termasuk 434 regresi lama dan 90 kasus IQA |
| Legacy Python/JavaScript parity | Cocok untuk 9 kasus, 420 trade sintetis, 487 fill dan 30.000 bar. JavaScript lulus 48 execution cases, 14 invalid config, 2 annualization dan 4 precision boundary. |
| Phase 02B SQ | Script handoff pada f8198a93ab22b2105479dba2d63d60d597cd3c49 lulus, dengan resource tree sama seperti kandidat SQ 6410c619bb7219bf0172dfec108078dfc139a9c1. 161 regresi, parity, build, dan subgate 12/6/14 lulus. |
| Phase 02B pada revisi | Subgate HistData/decoder/closure/deadline/download/retry 12 lulus, calendar/DST 6 lulus, resolution 14 lulus. Suite gabungan mencakup ALT2. Pemeriksaan dependensi lulus. |
| Perlindungan baseline | Freeze check dan raw dataset commit guard lulus. Regenerasi fixture legacy byte-identik. Build legacy lulus. |
| Smoke demo HTTP | Recorded 6 event dan replay ulang 6 event. Mock 19.062 event. Route data dan OpenAPI 200, health 503 untuk jam fixture stale, invalid/duplikat filter 422, POST 405. |
| Restart dan konsistensi | Proses anak mati sebelum commit serta sesudah commit sebelum pengakuan ke pemanggil. Retry, duplicate replay, concurrent stale writer, pembaca WAL, config mismatch, checkpoint/payload yang dirusak, dan prefix invariance diverifikasi. |

Suite dan skrip bukti dapat dijalankan dari root checkout dengan dependensi yang dipin.

    export PYTHONTZPATH=''
    export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
    python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
    python -m pytest -q tests/realtime/test_phase_05a_iqa.py
    python scripts/check_phase_05a_freeze.py
    python scripts/check_dataset_commit.py
    python tests/realtime/smoke_phase_05a_iqa.py
    PYTHONPATH=. python tests/realtime/measure_phase_05a_iqa.py

## Signal validity dan latency

Setup BUY S01/M5 dan SELL S01/M15 berasal dari replay strategi v1. State dan tick sebelum boundary dibuat identik. Pengujian mengganti event pemicu dengan quote yang market timestamp-nya tetap di boundary atau dengan heartbeat. Kolom jumlah menampilkan empat ulangan per delay, dua setup dikali dua tipe event.

| Delay penerimaan | ENTRY_BOUNDARY_MISSED | Observasi |
| --- | --- | --- |
| 0 µs | 0/4 | Dua quote valid eligible. Dua heartbeat menerbitkan arah historis dengan ENTRY_QUOTE_UNAVAILABLE. |
| 1 µs | 4/4 | Availability mengikuti waktu penerimaan. |
| 100 ms | 4/4 | Candle diterbitkan, keputusan tanpa risk plan. |
| 500 ms | 4/4 | Candle diterbitkan, keputusan tanpa risk plan. |
| 1 s | 4/4 | Candle diterbitkan, keputusan tanpa risk plan. |
| 2 s | 4/4 | Candle diterbitkan, keputusan tanpa risk plan. |
| 5 s | 4/4 | Delay transport tepat pada batas inklusif. Entry tetap terlewat. |
| Seluruh ulangan delay positif | **24/24** | Jumlah kasus pengujian sintetis. |

Pada boundary tepat, M5 BUY dan M15 SELL cocok dengan approved offline replay sampai titik posisi pertama bisa memengaruhi state. Sepuluh kombinasi strategi/timeframe juga dibandingkan dengan SignalEngine v1 memakai ekuitas tetap, tanpa posisi, serta OHLC dan waktu yang sama. Perbandingan mencakup keputusan dan risk plan. Offline replay kemudian dapat memeriksa quote next-open, melakukan simulasi fill, dan mengubah state posisi serta ekuitas.

Kedua arah diuji pada spread melebar melewati limit, perubahan sisi entry, SL dan TP yang tersentuh, serta normalisasi quote setelah invalidasi. Skenario terpisah menguji quote boundary yang melampaui budget, heartbeat tanpa quote boundary, expiry tepat batas, snapshot lama setelah supersession, dan perubahan generation setelah reconnect.

## Data dan recovery

Oracle mengambil open/close/min/max dari vektor bid dan ask sintetis per bucket setengah terbuka. Oracle memeriksa M1, M5, M15 dan H1. Pengujian terpisah memeriksa sequence 2, 5, 10 dalam urutan kedatangan terbalik. Kasus lain meliputi duplikat, konflik sequence, watermark, missing interval, startup parsial, sesi tutup dan reopen, heartbeat stale, disconnect, jam mundur, future market timestamp, quote malformed dan angka nonfinite.

| Event | Candle | Keputusan | DB sesudah close | WAL sebelum close | Median recovery, 3 kali |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 128 | 39 | 40 | 200.704 B | 2.459.672 B | 0,027 s |
| 2.048 | 655 | 680 | 2.199.552 B | 4.190.072 B | 0,510 s |
| 19.062 | 6.114 | 6.350 | 19.980.288 B | 4.280.712 B | 4,677 s |

Pengukuran menggunakan satu writer, SQLite lokal, dan volume overlay mesin audit x86_64. Median mencakup pembukaan, rekonsiliasi penuh, dan penutupan jurnal. Ukuran WAL bergantung pada checkpoint SQLite. [Sampel pengukuran mentah](phase_05a_iqa/recovery-metrics.json)

## Identitas dan bukti CI

Workflow merekam SHA original dan SHA yang diuji, JUnit, log pytest, serta exact diff binary/full-index dari original ke SHA yang diuji. [Actions branch IQA](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-iqa)
