# Pre-VPS Final Acceleration A–D · 17 Desember 2026

## Baseline dan rekonsiliasi

Main `4b26c2a71eae2a701b86b503c922658322066fb6` (#137). Inventaris metadata 138 PR (136 closed dan dua open #138/#139; nomor 83 bukan PR yang dapat diambil). Detail diperiksa untuk PR terkait sprint, bukan review ulang semua diff PR lama. #134–137 merged; #122, #124–132 telah terintegrasi. [CI main](https://github.com/2013tib-droid/Xauusd/actions/runs/50018617877) sukses. #134 lock [CI](https://github.com/2013tib-droid/Xauusd/actions/runs/49970844777), #137 [uji](https://github.com/2013tib-droid/Xauusd/actions/runs/49997427411) sukses. #138 head `37999a1` mergeable, empat workflow sukses ([uji](https://github.com/2013tib-droid/Xauusd/actions/runs/50019031052)); #139 draft head `4ce06f0` tidak mergeable, enam workflow head lama sukses ([W-NAT](https://github.com/2013tib-droid/Xauusd/actions/runs/50013444331)). CI lama bukan CI kandidat baru.

## Hasil software

| Paket | Commit | Hasil | Batas |
|---|---|---|---|
| A — Progres 7 | `c7c6a0e69f5cdc3305eaa98fe6171acc53f51812` | 15 blob nonshared dari #139 identik, parent #138 head terbaru. SHA256SUMS bukti 7/7. A9 dan analisis L8 12 PASS Linux | Bukan ulang L8/Drive, bukan penerimaan Windows baru; #139 dilaporkan 2415 PASS, 5 FAIL dan 8 collection errors, bukan full PASS |
| B — Progres 8 | `1de032eaf838d60070c0ba40fc86fa7909c2efae` | `tests/realtime/test_mock_receipt_writer_integration.py`: observed writer SQLite → read-only API TestClient → metadata receipt mock M5/M15. 11 PASS termasuk 9 lama, 22 subtests, 77,43 s Linux | Hanya sintetis, no order, sticky stop; bukan pilot atau penerimaan B8/B13 |
| C — Progres 9 | `43f8909c239b836d6c21975636ef843b7f651fe1` | CLI `scripts/dev_coverage_plan.py` dan 13 tes PASS, daftar chunk Dev yang memerlukan bukti independen | PVA-01 tetap OPEN, tidak qualified, tidak menyentuh data pasar; [laporan C](DELIVERY_PRE_VPS_FINAL_C_20261217.md) |
| D — Integrasi | kandidat PR ini | Node test Paket J di workflow Situs & Uji; 10 PASS/1 SKIP lokal Node 24.24.0, file YAML parse valid. Master Log v1.92, dashboard dan matriks sinkron | Test report asli PAKET_C_JSON opsional skip; DOM tiruan, bukan browser. CI gabungan dan review delta pending |

## Status dan urutan tersisa

- Fase 6 14/17 dan Progres 7 15/22, B4 diterima terbatas fixture sintetis saja. #138/#139 tidak ditutup sebelum integrasi baru diterima dan masuk main; jika #138 terlebih dulu di-merge, verifikasi ancestry dan diff kandidat. Jangan merge #139 konflik secara paksa.
- Software existing: MIG-E-01 implementasi lock + hosted Windows PASS, penerimaan independen sebelum S13. 7C validator jam implemented + CI, tetap membutuhkan penerimaan dan bukti native. A9/L8-ANL dan bukti laptop dipertahankan. Regresi Windows 5 FAIL/8 collection errors dicatat, bukan green; 4 dist belum dibangun, 1 tzdata PermissionError, 8 modul POSIX fcntl. Jangan menutupi kegagalan/skip secara umum.
- VPS: owner memilih/provision, SHA terpatok, lock diterima, grant OAuth baru berdasarkan mandat; jalankan V0–V8 tertib sesuai runbook dan izin. B22 offset <0,1 s dan seri sesuai V1b, preflight, L8 0/30 deadline 150 ms, B8/B13 IQA; hentikan pada kegagalan. B7 NOT ESTABLISHED; receipt N6/C1-20, independensi backup dan restore lintas host butuh mandat sendiri. B4 terbatas bukan backup.
- Progres 8 NO-GO: empat gate inti belum terpenuhi, tambahan host preflight dan demo/koneksi broker harus diverifikasi kembali. Progres 9 0/16 VERIFIED, rights, coverage PVA-01, provider, D-TZ, kalender, B19, segregasi dan mandat masih diperlukan. Matriks riset 0/11 READY. Tidak ada izin historis, holdout, pilot, sinyal/actionable, trading, eviction atau operasi data aktual.

## Prompt terpisah untuk sesi berikutnya (jangan berkonflik)

### Claude Code — acceptance native software (tanpa VPS)

Baca CLAUDE.md, Master Log v1.92, PR konsolidasi dan laporan #134/#137/#138/#139; ambil main terbaru. Jangan ulang Paket A–D. Fokus acceptance delta yang sudah diwajibkan untuk MIG-E-01 sebelum S13, #120/DC-IQA-01, L8-ANL-01/A9-WIN-01 dan validator V1b 7C. Periksa CI exact head, hash dan tes terarah saja. Jika ada blocker nyata, perbaiki hanya tools/owner dan tests owner yang relevan, branch `claude/pre-vps-acceptance-delta`. Jangan mengubah deadline 150 ms, gate 0/30, batas jam, atau lock yang dipatok tanpa aturan. Selesaikan regresi Windows hanya jika dapat direproduksi: bangun dist seperti CI, isolasi tes benar-benar POSIX tanpa menyembunyikan failure, perbaiki kasus folder tzdata dengan regression yang tepat. Tidak melakukan uji native, MT5/Drive, transfer, historical backtest, holdout, data aktual, pilot, trading atau eviction. Laporkan SHA, hasil, residual dan reviewer disposition; jangan sentuh log/dashboard/matrix hingga giliran integrator tunggal.

### Codex — delivery CI & kesiapan data

Baca main, PR konsolidasi v1.92, laporan C dan #124–129; jangan ulang receipt/writer, inventaris PVA-01 atau tes viewer yang sudah lulus. Fokus CI exact head, perbaiki hanya regresi baru yang konkret di tes/web/CI terkait, jalankan lokal fixture sintetis (termasuk laporan Paket C sintetis opsional untuk viewer jika aman), dan siapkan template permintaan bukti independen per chunk Dev yang belum tersedia tanpa mengisi bukti palsu. Branch `codex/pre-vps-ci-data-delta`, ownership scripts/dev_coverage_plan dan tests/web; jangan edit tools/owner milik Claude. Jangan akses data pasar, holdout, MT5/Drive, historical backtest, pilot, trading atau mengubah threshold. Tidak mengklaim COMPLETE, VERIFIED atau READY. Laporkan exact SHA, file, test dan keputusan owner yang diperlukan. Integrator saja yang akan merekonsiliasi Master Log, progres.html dan matrix setelah keduanya siap.

Tidak ada perubahan izin. Keputusan merge/acceptance dan native tetap terpisah.
