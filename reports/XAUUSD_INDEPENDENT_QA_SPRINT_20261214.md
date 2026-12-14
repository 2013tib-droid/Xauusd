# PAKET-1-20261214 · Review independen L8, Q24 dan Q22

## Ringkasan dan basis

Rekonsiliasi #95 dengan #92–#94 pada main `f151155` (v1.60), kandidat QA `dbf40e9`. Uji ulang Linux mencakup tiga berkas target dan `tests/test_paket1_20261214.py`. Hasilnya 89 lulus dan 2 xfail ketat. Dengan `--runxfail`, kedua tes P1-01 dan P1-02 gagal sesuai temuan. Suite penuh tidak diulang.

**L8 tetap FAILED.** Dua kegagalan deterministik pada handshake dan diagnosis fase menghalangi penerimaan paket EDR. Recovery tetap dibatasi 150 ms. **Q24-F1 dan Q22-F1 dapat ditutup terbatas** pada sizing sintetis dan aritmetika GOLD yang diperiksa. Tidak ada izin trading. USD 100 gagal di semua 12 kombinasi.

14 Desember 2026 UTC · cabang `codex/independent-qa-sprint-20261214`. Tiga fetch main memberi `5644a43e89d02da526f4baac828788460df2dca2` (#86, sesudah #84 dan #85). Pencarian GitHub `repo:2013tib-droid/Xauusd is:open` untuk PR kosong saat mulai. Saat finalisasi muncul #92 (konsolidasi, v1.58), #93 (Drive, v1.59) dan #94 (historis, v1.58). Tidak ada duplikasi review ini. Integrasi #94 menggunakan v1.60. Header dan ringkasan log v1.57 cocok dengan [sprint](XAUUSD_ACCELERATION_SPRINT_20261213.md). Baris §7 masih memakai nomor sementara 1.54 untuk sprint itu. Riwayat dipertahankan, delta baru v1.61. [L8 Cloud 3](XAUUSD_L8_NATIVE_RELIABILITY_20261212.md) menjadi referensi pengukuran owner, tanpa mengklaim pengukuran ulang.

Review kode, tes sintetis dan ekspor DEMO saja. Tanpa perubahan implementasi, profil, modal atau deadline. Tidak membuka holdout, menjalankan backtest historis, terminal, pilot atau transaksi.

## Matriks bukti dan putusan

| Item | Putusan | Bukti dan batas |
|---|---|---|
| EDR-L8-01 | Lulus kode, persetujuan owner dan native pending | `sdk_worker.py:45–53,258–283` memakai perf_counter_ns di kedua proses. Stempel progress dan deadline sebanding. Timer restart, ReadClock dan durasi data terpisah. Uji clock kasar mengisolasi deadline operasi. Jam presisi tidak menjamin CPU tersedia. |
| EDR-L8-02 | Gagal P1-01 | Factory mendahului READY, token dan PID divalidasi. Deadline operasi baru dimulai setelah startup. Anggaran startup 10 s belum keras. |
| EDR-L8-03 | Gagal diagnosis P1-02 | Token usang atau belum mulai → admission, belum selesai → execution, selesai → reply. Snapshot saat induk bangun bisa berbeda dari keadaan saat deadline. SDK_TIMEOUT tetap terjadi. |
| EDR-L8-04 | Lulus terbatas Linux, containment Windows terbuka | `_failed/close` membersihkan sebelum melempar. Grace 50 ms, terminate 250, kill 500, join reader 250. Proses yang tetap hidup memicu RuntimeError dan referensi dipertahankan. Linux memakai prctl dan watcher. Windows memakai Job Object kill-on-close, gagal assign memicu kegagalan startup. Perlu bukti parent mati sebelum/sesudah assign dan saat anak menahan GIL. |
| EDR-L8-05 | Keputusan owner | Pertahankan 150 ms dan penghentian sesi saat worker hilang hingga kontrak baru disetujui. |
| Q24-F1 | CLOSED terbatas sintetis | `simulate.py:134–218`, oracle Fraction Q24, grid dan puncak exit tambahan di bawah. |
| Q22-F1 | CLOSED terbatas GOLD | `kelayakan.py:68–201`, ekspor DEMO, tes verdict dan perhitungan independen di bawah. B17 terbuka. |

## Temuan dan spesifikasi remediasi

1. **P1-01 HIGH untuk kontrak startup** · `_start/_await_ready` memulai jam setelah process.start dan pemasangan job. Setelah poll positif, recv/decode dapat melampaui batas tanpa pemeriksaan ulang. Tes `test_late_ready` memajukan jam sampai batas +1 ns dan mendapat None (diterima). Engineering perlu menetapkan deadline absolut sebelum spawn, membatasi penantian spawn/IPC termasuk frame parsial, memeriksa stop dan waktu ulang sebelum menerima READY, lalu membersihkan generasi tanpa dispatch. Uji batas −1/0/+1 ns, start tertahan, stop saat recv dan PID yatim. Bukti saat ini menunjukkan penerimaan terlambat, belum mengukur frekuensi di Windows.
2. **P1-02 MEDIUM untuk diagnosis** · `request:316–325` memberi timeout_phase snapshot tanpa deadline. Dalam `test_parent_resumes_after_child_finishes` anak mulai 1 ms, selesai 160 ms, induk aktif 170 ms. Pada 150 ms fase seharusnya execution, tercatat reply. Bandingkan started dan finished terhadap deadline absolut serta token, pisahkan waktu observasi. Uji juga mulai setelah batas (admission), selesai sebelum batas (reply) dan timestamp tepat di batas. Jangan memperpanjang operasi.

**Validitas injeksi.** Tes lifecycle memakai spawn nyata, delay factory, dispatch, SDK dan reader, READY palsu, exception, stop, SIGTERM di POSIX serta objek proses tiruan yang tak bisa mati. Sleep mereproduksi urutan, tanpa menjamin beban scheduler Windows. Dua tes baru memisahkan logika waktu dari OS dengan jam dan IPC/thread tiruan. Tes fase menonaktifkan close hanya pada objek tiruan. Keduanya strict xfail khusus AssertionError agar XPASS menggagalkan CI. Setelah perbaikan oleh engineer lain, lepas penanda dan lakukan review ulang. Risiko sisa untuk EDR-04 ialah join terbatas tanpa verifikasi reader mati. Uji reader tertahan melebihi 250 ms dan pastikan delivery generasi lama tidak menimpa telemetri baru. Queue per request dan token membatasi risiko pertukaran hasil.

**Recovery.** `tick_capture.py:286–334` menunda slot jika sisa anggaran kurang, meneruskan 0,15 s utuh ke pages (maksimal empat panggilan internal), mencatat kegagalan di jurnal dan melakukan safe_stop RECOVERY_SESSION_LOST bila worker operasional hilang. Error adapter yang mempertahankan sesi dapat dicatat degraded. Tes timeout lifecycle memeriksa alasan stop dan jurnal. Waktu cleanup berada di luar 150 ms. Uji DC-IQA-01 menggunakan SDK 130 ms dan commit 30 ms. Komentar lama tentang 120 ms pada slot terakhir tidak mencerminkan guard saat ini.

## Pilihan EDR-L8-05 dan pekerjaan native

Pada poll 1 s, empat slot × (150 + 40 + 5) ms = 780 dari 800 ms. Cadangan scheduler harus di bawah 10 ms per slot untuk menyisakan ruang. Laporan L8 mencatat maks 17,9 ms tenang dan 62 ms saat beban. Menambah reserve slot saja tidak menambah waktu operasi. SDK 130 ms tetap hanya menyisakan 20 ms untuk dispatch dan balasan.

| Pilihan owner | Dampak |
|---|---|
| Pertahankan kontrak sekarang | Fail-closed, risiko stop saat kontensi tetap ada. Rekomendasi sementara. |
| Tiga slot | Kapasitas burst turun 25%, ruang per siklus naik. Uji backlog dan watermark. |
| Poll lebih panjang atau fraksi recovery lebih besar | Data lebih lambat atau ruang capture lebih sempit. Ukur ulang freshness. |
| Pisahkan 150 ms eksekusi dan batas total baru | Atribusi lebih jelas, latensi maksimum berubah. Perlu batas keras, anggaran commit dan persetujuan ulang sebelum implementasi. |

B13/B20/DC-IQA-01 tetap terbuka. Ikuti [runbook native](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) dengan SHA hasil remediasi. Sebelum review ulang dan persetujuan clock EDR-01, hanya diagnosis. Laptop owner, sinkronisasi jam dan preflight, lifecycle 1×, restart 3×, tenang 0 gagal dari 30, L1/L2 masing-masing 5 dengan stop aman bila timeout dan nol yatim, lalu 05c penuh sesuai runbook. Simpan semua run termasuk gagal, stempel fase, startup, CPU/RAM, PID dan jurnal. Hosted Windows CI tidak menggantikan laptop.

## Pemeriksaan risiko

**Q24.** Budget fixed = equity saat ini × rate. Adaptive mengalikan 1, 0,75 atau 0,5 pada interval DD di bawah 10%, 10% hingga kurang dari 20%, lalu ≥20%. Filter 1e−9 memilih penghitungan ulang saldo dan puncak rasional. Filter grid 1e−12 relatif memilih floor rasional dari jarak, separuh spread masuk, dua slippage, dua komisi dan carry konservatif. Keduanya tidak menambah budget. Max lot dibatasi per step. Di bawah minimum posisi dilewati sesuai [§3.2](../docs/TRADING_PLAN.md).

Fixture USD 200/lot, rate 2%, step 0,001. Equity 99,99999999999999 / 100 / 109,99999999999999 / 110 menghasilkan 0 / 0,010 / 0,010 / 0,011 untuk kedua policy, dibandingkan eksak. Setelah rugi USD 1 pada equity 100, posisi berikutnya dilewati. Tambahan untuk residual mutan sprint §3.6 memakai mid favorable = exit tetapi spread 0,5 vs 0,1. Exit menaikkan puncak ke 110. Equity 99/88 menghasilkan adaptive 0,011/0 dan fixed 0,015/0,014. Cakupan ini tidak membuktikan semua lintasan float atau membuka B16.

**Q22.** [Ekspor](owner_evidence_20261211/mt5/mt5_symbol_spec.json) 11 Des 14:40:26 UTC, DEMO USD GOLD, konsisten dengan [profil](../configs/smallcap_profiles/xm_standard_gold.export_20261211.json). Kontrak 100 oz, min/step/max 0,01/0,001/50. Tick 0,01 × 100 = USD 1 per lot, USD 0,01 pada minimum. Leverage 1:1000, ask 3718,10 memberi margin 3,7181 dibulatkan 3,72 seperti ekspor. Call 50%, stop-out 20% mode persen. Level sesudah SL = 100 × (equity − rugi) / margin, tolak jika ≤20%. Ini model margin harga input, tanpa jaminan likuidasi aktual.

| SL USD/oz | Rugi minimum dengan asumsi RTC 0,30 | Anggaran USD pada 0,5/1/2/3/5/7% | Hasil |
|---|---|---|---|
| 12 | 12,30 | 0,50 / 1 / 2 / 3 / 5 / 7 | 6 TOLAK_MIN_LOT |
| 21 | 21,30 | sama | 6 TOLAK_MIN_LOT |

Bahkan biaya nol tidak membuat USD 7 cukup. RTC adalah skenario spread dan slippage, spread snapshot 0,55. Komisi dan slippage null menghasilkan BATAS_BAWAH. Kontrol USD 2460 pada 0,5% dan SL 12 pas secara nominal, tetap BERSYARAT. LAYAK_ARITMETIKA tidak mengubah qualified=false atau memberi izin transaksi. Owner masih perlu bukti tertulis XM tentang biaya dan swap serta verifikasi L9. Risiko 5–7% hanya riset. Tidak ada perubahan kebijakan modal.

## Reproduksi dan hasil

Linux 6.18.64 x86_64, kuota 2 CPU, Python 3.12.14, pytest 9.2.0, NumPy 2.5.5, pandas 3.1.2, Node v24.22.3. Bash di root repo. Venv di direktori kerja terpisah. Instalasi dasar memakai requirements.txt, pin tambahan dipasang selama tes awal. `pip check` bersih. Untuk reproduksi siapkan seluruh dependensi dahulu.

```bash
python3 -m venv ../work/env
source ../work/env/bin/activate
uv pip install --no-cache --python ../work/env/bin/python -r requirements-data.txt -r requirements-realtime.txt -r requirements-low-storage-backup.txt -r requirements-drive-oauth.txt
# A
python -m pytest -q tests/realtime/test_phase_05c_l8_lifecycle.py tests/test_q24_q12_candidates_review.py tests/test_smallcap_kelayakan_verdict.py
# B dan C pada commit tes pertama
python -m pytest -q -rx tests/test_paket1_20261214.py
python -m pytest -q tests/realtime/test_phase_05c_*.py tests/test_q{3,12,24}_*.py tests/test_smallcap*.py tests/test_paket1_20261214.py
# Prasyarat dashboard untuk full suite
npm ci --prefix web/quantlab --cache ../work/npm
npm run build --prefix web/quantlab
# D, E dan F pada commit tes kedua
python -m pytest -q tests/test_paket1_20261214.py -k exit_sets_peak
python -m pytest -q tests/
python -m pytest -q --runxfail tests/test_paket1_20261214.py -k 'late_ready or parent_resumes'
```

A memakai main di atas. B dan koleksi C memakai `1440765db46dca71ae5f9029a4cbc6b347249c3d`. D dan seterusnya memakai `4424cd692f6630e572ff9c022c93fedaae120e49`. B dan D diuji di working tree sebelum commit masing-masing. Durasi menurut pytest. Suite saling tumpang tindih, jangan dijumlahkan.

| Run | Detik | Lulus | Gagal | Skip | Xfail | Catatan |
|---|---:|---:|---:|---:|---:|---|
| A | 16,99 | 78 | 0 | 0 | 0 | Target penulis |
| B | 0,45 | 9 | 0 | 0 | 2 | P1-01/02 |
| C | 139,99 | 632 | 3 | 9 | 3 | Dashboard belum dibangun, xfail tambahan W-NAT-06 |
| D | 0,36 | 2 | 0 | 0 | 0 | 11 tidak dipilih |
| E | 836,82 | 2187 | 0 | 21 | 6 | 1352 peringatan, termasuk deprecation pandas dan Starlette. Ketiga kasus dashboard lulus |
| F | 0,44 | 0 | 2 | 0 | 0 | 11 tidak dipilih, kedua cacat terlihat langsung |

C gagal pada `test_phase_05c_market_data.py::test_dashboard_api_opt_in_and_execution_isolation` untuk SYNTHETIC, DEMO LIVE dan LIVE (fixture). Ketiganya RuntimeError karena web/quantlab/dist belum ada. Build dilakukan saat C masih berjalan, setelah ketiga kasus tersebut. E memakai build sesuai workflow Pages. F adalah pembuktian negatif eksplisit dengan penanda dinonaktifkan. Hasil aktual None dan Counter({'reply': 1}). Tidak ada pengulangan sampai hijau.
