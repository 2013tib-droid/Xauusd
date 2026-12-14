# XAUUSD QuantLab · Phase 05B-UAT

| Identitas | Nilai |
| --- | --- |
| Kandidat dasar yang ditetapkan | `6c37159b645366e5cbf5022765d3766f258d3945` |
| Branch UAT | `codex/phase-05b-uat` |
| Scope | Dashboard sintetis, execution API v2 dengan SQLite mock |
| External preview | **NOT AVAILABLE** |

[GitHub Actions branch UAT](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05b.yml?query=branch%3Acodex%2Fphase-05b-uat) · [CI kandidat dasar](https://github.com/2013tib-droid/Xauusd/actions/runs/47042530845)

## Hasil implementasi

- Overview pada layout bertumpuk menempatkan ringkasan M5 dan M15 sebelum chart, termasuk dalam urutan navigasi keyboard. Summary menunjukkan arah, jumlah per status eligibility, dan konflik BUY/SELL dengan detail seri yang bisa dibuka. Layout desktop tetap menggunakan chart di kiri dan ringkasan di kanan.
- Signals menampilkan sepuluh seri ringkas. Arah publikasi dan eligibility terlihat saat baris tertutup. Jika publikasi sebuah seri belum ada, arah ditampilkan sebagai tanda pisah. `NO TRADE` hanya muncul bila keputusan tersebut tercatat di API. Riwayat tetap memperlihatkan keputusan publikasi yang immutable.
- Referensi executable hanya tampil selama validasi `ELIGIBLE` berlaku. Plan yang masih tersimpan setelah eligibility ditutup diberi label **Historical candidate plan**. Dashboard memutus referensi ketika feed, identitas checkpoint, atau clock browser memerlukan validasi baru.
- Asia/Jakarta adalah default. Pilihan UTC tersedia dan disimpan per browser jika storage tersedia.
- Launcher membuat jurnal SQLite sintetis sementara, menjalankan API v2 di loopback, dan membuka halaman setelah server siap. [Panduan Windows dan akses HP di LAN](../docs/PHASE_05B_UAT_WINDOWS_STARTUP.md)

## Bukti visual

- [Overview desktop 1440×900](phase_05b_uat/screenshots/desktop-overview-stale.png) · [Overview tablet 768×1024](phase_05b_uat/screenshots/tablet-overview-stale.png)
- [Overview mobile 390×844](phase_05b_uat/screenshots/mobile-overview-stale.png) · [Overview 360×800](phase_05b_uat/screenshots/small-mobile-overview-stale.png)
- [Signals mobile](phase_05b_uat/screenshots/mobile-signals.png) · [Directional BUY expired](phase_05b_uat/screenshots/desktop-expired-signal.png)
- [History](phase_05b_uat/screenshots/desktop-history.png) · [System](phase_05b_uat/screenshots/desktop-system.png)
- [API error](phase_05b_uat/screenshots/desktop-overview-error.png) · [Connecting](phase_05b_uat/screenshots/desktop-overview-loading.png)

## Verdict

| Gate | Verdict |
| --- | --- |
| DASHBOARD ENGINEERING | **PASS** |
| MOBILE UX | **PASS** |
| SIGNAL STATE SAFETY | **PASS** |
| SYNTHETIC DASHBOARD UAT | **READY** |
| OWNER UAT | **PENDING** sampai pengguna menguji sendiri |
| LIVE BROKER READINESS | **BLOCKED** |
| HISTORICAL VALIDATION | **BLOCKED** |
| LIVE TRADING | **DISABLED** |
| PROFITABILITY | **NOT VERIFIED** |

## Batas verifikasi

Browser UAT menggunakan Chromium headless dengan empat viewport. Browser background dan sleep/resume diuji melalui event lifecycle dan simulasi sleep di harness. Pengujian ponsel fisik, Safari/WebKit, Windows secara native, dan aturan firewall LAN di perangkat pengguna masih pending. Demo biasa memutar sekali fixture dengan timestamp tetap, sehingga feed memperlihatkan **Stale feed** pada jam server saat ini. State pendek menggunakan harness dalam pengujian. Screenshot expired diambil dari backend v2 dengan jam normal.

Jika jurnal mundur ke checkpoint yang lebih lama dengan identitas sama, tab mempertahankan snapshot sebelumnya dan menutup entry sampai mendapat checkpoint yang dapat diterima. Jika pergantian jurnal itu disengaja, buka ulang dashboard untuk memulai sesi validasi baru setelah memastikan jurnal yang benar berjalan.

[Rincian pengujian dan reproduksi](PHASE_05B_UAT_TEST_REPORT.md)
