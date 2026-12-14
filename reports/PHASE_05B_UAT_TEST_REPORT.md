# Phase 05B-UAT · Laporan pengujian

Branch `codex/phase-05b-uat`, diturunkan langsung dari `6c37159b645366e5cbf5022765d3766f258d3945`. Verifikasi lokal memakai Python 3.12, Node 24, Playwright 1.62 dan Chromium 156 di Linux. [GitHub Actions branch UAT](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05b.yml?query=branch%3Acodex%2Fphase-05b-uat)

## Reproduksi di kandidat sebelum patch

| Kondisi | Hasil pada kandidat dasar | Verifikasi perbaikan |
| --- | --- | --- |
| Rollback snapshot yang sama dua kali | Penolakan pertama menggeser checkpoint pembanding. Snapshot lama kedua diterima. | Unit test menolak kedua respons dan menerima checkpoint semula. |
| Seri terbit hilang dalam generation yang sama | Snapshot kosong diterima sesudah snapshot dengan publikasi. | Unit menolak penghilangan serial. Browser menolak batch parsial dan satu timeframe yang tiba-tiba hilang. |
| Deadline `.250900Z` | `Date.parse` memotong fraksi di bawah milidetik, sehingga eligibility berakhir lebih cepat. | Unit menguji sebelum dan setelah batas, batas eksklusif, lease, dan rewind clock. Browser memeriksa enam digit fraksi waktu quote. |
| Salah satu permintaan paralel gagal | Permintaan saudaranya tetap aktif setelah bundle gagal. | Unit menahan respons saudara dan mengonfirmasi abort saat bundle gagal. Browser menunda respons lama ketika lifecycle berubah. |
| Candles HTTP 400 sementara | Chart tetap kosong setelah endpoint kembali aktif dan feed stale berhasil direfresh. | Browser melihat HTTP 400, kemudian chart pulih pada polling berikutnya walaupun checkpoint jurnal tetap. |
| Checkout dengan spasi | Build tidak bisa meresolusi `src/dashboard.ts` dari path URL yang terenkode. | Build esbuild lulus dari direktori yang namanya mengandung spasi setelah memakai konversi filesystem path. |
| Overview mobile dan detail seri | Di 360×800 chart berada sebelum ringkasan, default UTC, dan baris Signals tanpa disclosure. | Browser memeriksa urutan DOM, perubahan zona waktu, disclosure, focus keyboard, dan overflow. |

## QA frontend dan browser

| Area | Bukti |
| --- | --- |
| Deadline, countdown, dan latency | Unit memeriksa deadline sub-milidetik, batas freshness paling awal, pengurangan latensi dari lease server, dan penutupan pada batas. Browser melihat countdown saat `ELIGIBLE` dan memajukan clock melewati deadline. |
| Polling dan respons terlambat | Unit memeriksa pembatalan paralel dan request slot. Browser menahan History S01 hingga sesudah S02 tampil, dan mengirim status lama setelah kembali dari background. Keduanya gagal menimpa state terbaru. |
| Background, sleep, resume, offline | Harness mengirim event visibility, mensimulasikan sleep, dan membuktikan referensi hilang saat revalidasi. Playwright memutus dan menghubungkan jaringan lagi. Browser reguler juga mencakup `pageshow` dari halaman yang dipulihkan. |
| Config mismatch, seri hilang dan duplikat | Browser memodifikasi payload SQLite di interception test. Config yang berbeda, duplikat, batch parsial dan timeframe yang hilang ditolak. Snapshot berikutnya yang lengkap memulihkan tampilan. Snapshot awal tanpa publikasi diperbolehkan saat warmup. |
| State dan plan | Harness membaca PENDING, ELIGIBLE dan INVALIDATED dari API v2 dengan SQLite sungguhan. Aktualisasi invalidasi memakai quote sintetis yang bergeser. BUY tetap tercatat setelah expiry dalam demo jam riil. Plan tertahan dan diberi label historis, tanpa referensi tervalidasi. |
| Konflik, precision dan timezone | Browser memeriksa fixture UI berisi BUY dan SELL dalam satu timeframe serta status keduanya. Nilai referensi dan enam digit fraksi timestamp diteruskan ke UI. Asia/Jakarta default, UTC dapat dipilih dan tersimpan setelah reload. |
| Responsive, keyboard, XSS | Empat viewport lulus pemeriksaan overflow. Skip link, navigasi keyboard, Space untuk detail seri, Enter dan Escape pada dialog, dan pemulihan fokus diuji. Payload markup di reason codes tampil sebagai teks. Request dashboard terpantau GET same-origin dan percobaan POST mendapat 405. |

Browser reguler memakai server same-origin, backend execution v2, dan dua SQLite sintetis terpisah. Jam UAT reguler berjalan normal. Harness mengambil proyeksi dari API v2 pada timestamp fixture, mengintersep respons di Playwright, dan menggunakan clock test untuk transisi yang berdurasi pendek. Payload konflik, config, duplikat, missing, dan error sengaja diubah untuk memverifikasi penanganan frontend.

## Regresi dan demo

| Pemeriksaan | Hasil |
| --- | --- |
| Python | **719/719 lulus**. Ada 127 peringatan deprecation pandas dari suite yang sudah ada. |
| Frontend unit | **13/13 lulus** termasuk 8 baseline dan 5 tambahan. |
| Browser E2E dan harness | **Lulus**. Overview diuji di 1440×900, 768×1024, 390×844, dan 360×800. Signals, History, System, dan Research juga dilalui. |
| Parity Python/JS | **Lulus**. 9 kasus fixture, 420 trade sintetis dan 30.000 bar fixture. Fixture parity tetap identik setelah regenerasi. |
| Legacy engine dan build | **Lulus**. 48 kasus eksekusi manual, 14 config invalid, 2 annualisasi, 4 batas presisi, dan build. |
| API v2, baseline protection dan dataset guard | **Lulus**. Smoke API v2, perlindungan baseline research dan realtime, cakupan perubahan UAT, serta pemeriksaan file dataset yang dilacak. |
| Launcher | **Lulus di Linux**. Build di path berspasi, endpoint OpenAPI v2 melalui loopback, startup launcher dan shutdown diuji. Instruksi dijalankan dari Windows PowerShell oleh owner saat UAT. |

```sh
npm ci --prefix web/quantlab
npm test --prefix web/quantlab
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
python tests/realtime/smoke_phase_05a_latency_v2.py
node web/tests/parity.mjs
node web/tests/engine_regression.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python scripts/check_phase_05b_freeze.py
python scripts/check_dataset_commit.py
python web/quantlab/tests/browser.py --expired-base http://127.0.0.1:3001
python -m web.quantlab.tests.signal_browser
```

Gunakan dua server fixture seperti di workflow untuk dua perintah Playwright. Port 3000 melayani replay mock v2 reguler dan port 3001 melayani fixture directional expired. [Konfigurasi dan startup fixture](../.github/workflows/phase-05b.yml)
