# IQA independen PR #169 · v2.08

**Lulus dengan batasan untuk angka deploy dan snapshot B22. V0a terhambat, B22 belum final, NO-GO tetap.** Tingkat temuan mengacu pada dampak terhadap keputusan operasional. Tidak ada penerimaan native atau penutupan blocker.

Audit statis atas [diff cc1f531…2c57c12](https://github.com/2013tib-droid/Xauusd/compare/cc1f531...2c57c12). Nomor baris merujuk head 2c57c12, termasuk XAUUSD_MASTER_PROJECT_LOG.md baris 9 dan 11. A = LAPORAN_APPLY_REBOOT_MT5_20261219.md, T = LAPORAN_TINDAKLANJUT_165_167_20261219.md. Bukti relatif ke bukti/ di direktori ini, P = apply-20261219/, Q = s14-s15-20261219/. Semua waktu UTC. Dari direktori ini, `sha256sum -c SHA256SUMS.txt` cocok 53/53 termasuk seluruh 23 berkas bukti dalam diff. Ini menguji integritas salinan. Ketiga CSV yang ditambahkan ke daftar izin scripts/check_dataset_commit.py berisi pengukuran jam.

## HIGH · DEPLOY-S15-01 menghalangi V0a

Q/apply-s15-20261219-093110.txt:1–10 mencatat Access is denied pada Health S4U dan penghentian sebelum tugas berikut. Q/s15-s4u-diagnosa.txt:1–11 melaporkan sesi elevated, folder tugas tidak ada, hak batch hanya untuk grup 544/551/559 dan quantlab tanpa hak itu. Riwayat terlampir berakhir 08:06 sehingga ketiadaan entri sesudah 09:31 bergantung pada catatan diagnosis. K2 deployment/vps/scripts/Deploy-QuantLabVps.ps1:383–384,405–427 memakai S4U untuk Health dan LogRotate. Pencarian SeBatchLogon di deployment K2 tidak menemukan pemberian hak.

**MEDIUM · Kepastian sebab berlebihan** (A:71–79, log:9, web/progres.html:93,114,413). Hak batch yang dilaporkan hilang merupakan dugaan kuat. Uji dummy mengubah akun dan jenis logon sekaligus. Tidak ada ekspor keanggotaan lengkap, pembandingan dengan hak sebagai satu-satunya variabel atau bukti bahwa kebijakan host adalah bawaan. LogRotate belum dicoba. Pertahankan O-8 terbuka sampai ada verifikasi hak efektif dan hasil registrasi terkontrol serta dry-run penuh exit 0. Tidak ada perubahan hak dalam IQA.

## MEDIUM · Kronologi Apply melewatkan satu eksekusi

P/deploy-history-20261219-0806.jsonl:1–3 menunjukkan pembuatan user S04 pada 07:56:58, changed=1, failed=0, exit=0. P/apply-s01-s13-20261219-155802.txt:1–8 sudah menunjukkan S04 SESUAI pada run 07:58:04. **16 benar untuk run kedua** (A:12,23). Hitungan baris 1–96 memberi 12 SESUAI dan 16 UBAH. JSONL:4–36 mengonfirmasi S05 ×10 lalu S08, S10, S10b, S12, S13, S13b masing-masing sekali, gagal 0, exit 0. Total dua run 17 perubahan. P/current.json:1–6 menunjuk K2 44b41c8. Tambahkan run pertama pada kronologi dan batasi baseline disk pada run kedua.

**INFO · Rekonsiliasi dry-run.** T:22–38 cocok dengan dryrun-k2-42-20261219-152947.txt:1–38 dan dryrun-prod-20261219-154545.txt:1–38 (hanya header berbeda). S03 47,6 GiB lolos 40/42, 11 sesuai, 21 rencana, hanya S14 gagal. Q/dryrun-20261219-093009.txt:1–38 memberi 29 sesuai S01–S14, empat rencana S15, nol gagal. Exit 1 dan 10 disimpulkan dari aturan deployment/vps/docs/INSTALL_RUNBOOK.md:132. Kedua plan mengulang teks masing-masing setelah normalisasi BOM dan akhir baris, termasuk dryrun-k2-42-plan-20261219-152947.json yang berisi teks biasa. vps.config.volume-tunggal-42.psd1:27,61,107 menetapkan K2, 42 dan lima peer. SHA-256 file cocok Q/mt5-config-verifikasi.txt:8–10. A:11 mencatat promosi config, sehingga penyangkalan perubahan config oleh agen di A:116 perlu memperjelas pelaku atau periode.

## MEDIUM · Ruang terpakai ±2,2 GiB merupakan estimasi

Konversi setiap byte bebas dengan pembagi 1.073.741.824. Bandingkan T:47 dan A:25–36.

| Titik | Byte bebas | GiB | Sumber |
|---|---:|---:|---|
| 07:31 | 51086200832 | 47,577732 | ruang-c-20261219-0731.txt:1–2 |
| 07:58 | 52434403328 | 48,833344 | P/ruang-c-sebelum-20261219-155802.txt:1 |
| 08:06 | 51695906816 | 48,145565 | P/ruang-c-sesudah-20261219-155802.txt:1 |
| Setelah reboot | — | 48,396 | owner, A:32 |
| Setelah MT5 | — | 46,868 | owner, A:33 |
| 09:30 | 50321674240 | 46,865711 | Q/ruang-c-20261219-093009.txt:1 |
| 09:31 sebelum S15 | 50321608704 | 46,865650 | Q/ruang-c-sebelum-s15-20261219-093110.txt:1 |
| 09:31 sesudah | 50321588224 | 46,865631 | Q/ruang-c-sesudah-s15-20261219-093110.txt:1 |

**LOW · Presisi.** Sebelum Apply dibulatkan 48,833, bukan 48,834. Sesudahnya 48,146 dan akhir 46,866 benar. S15 berselisih 20.480 byte meski sama pada tiga desimal. File 07:31 baris 3–7 menunjukkan ekstensi usang, tanpa bukti langsung penyebab kenaikan berikutnya atau pelepasan pagefile.

Penurunan selama run kedua 0,687778 ditambah selisih owner 1,528 menghasilkan 2,215778 GiB. Penurunan neto 07:58–09:31 hanya 1,967712 GiB termasuk rebound reboot. Dua titik owner tidak punya rekaman byte di paket. Selisih seluruh volume tidak mengisolasi S10–S13 atau MT5. Gunakan label estimasi gabungan dan lampirkan pencatatan per tahap bila perlu atribusi.

## INFO · B22 memenuhi batas pada interval yang tersedia

Hitung selisih utc berurutan, pisahkan menurut boot_utc, ambil maksimum nilai absolut offset_s × 1000. b22-clock-series-0935.csv:2–75 mencakup 6:07:07,21. Seluruh timestamp naik, boot tidak melampaui sampel, 74/74 True dari peer config. Gap lain 232,208–313,078 s. P/reboot.txt:1 dan b22-jalan-0935.log:4–5 (UTF-16) mengonfirmasi perintah 08:08:58, boot 08:10:17,500 dan peluncuran 08:15:35,398. CSV:59–60 memberi 08:08:41,8931013 → 08:15:37,7098056 = **415,8167043 s ≤ 600**. Satu pergantian boot. Maksimum 58 sampel awal 0,648 ms (baris 50), 16 berikut 28,848 ms (baris 60), sesuai 0,65 dan 28,8.

b22-clock-crosscheck-0935.csv:2–117 memuat 109/116 nilai, baris 118–149 memuat 31/32. Puncak pascareboot time.windows.com 29,2664 ms dan pool.ntp.org 28,1852 ms (118–119). Timeout pool 0x800705B4 pada 3,9,57,61,75,105,111,125. Hasil mendukung seri utama. Tanpa resync dan dispersion 8,01 s tetap keterangan owner (A:16,50–54). Durasi 24 jam belum terbukti.

**LOW · Dua koreksi B22.** b22-clock-series-0728.csv:2–51 identik dengan 50 sampel awal, 4,074 jam sinkron. T:99 menyebut time5 saja padahal time1–5 masing-masing 5,9,8,10,18 sampel. A:47 dan log:9 menyebut ≤5,6 ms setelah sampel pertama. CSV 0935:70 mencapai 5,613 ms. Tulis ≈5,6 atau ≤5,613. Tetap di bawah 100 ms.

## INFO · S14 dan penyimpangan MT5

INSTALL_RUNBOOK.md:136–158 meminta instalasi langsung. A:58–65 secara terbuka mencatat Program Files lalu robocopy /E. Q/dryrun-20261219-093009.txt:32 dan Q/mt5-config-verifikasi.txt:1–7 mendukung S14 SESUAI, kedua terminal Valid MetaQuotes 5.0.0.6415 dengan SHA-256 identik, installer 6380 dan satu executable tersisa di Program Files. Hash tidak membuktikan metode salin, login, opsi atau uninstall. O-9 tetap terbuka.

## INFO · O-3 konsisten secara aritmetika

A:83–100 memakai 0,02 + 0,32 + [0, 0,08] + [0, 0,10] = 0,34–0,52 GiB. Git mengonfirmasi 060ab84 leluhur K2 dan jumlah ukuran blob dari git ls-tree -rl sebesar 13.044.401 byte. Ukuran alokasi, venv K2 dan cache tidak disertai inventaris mentah. Dari 46,865631 tersisa 46,345631–46,525631, margin 40 sebesar 6,346–6,526 dan 42 sebesar 4,346–4,526. Pada biaya 1,04 tersisa 45,826, lalu 44,126 jika ekstensi memakai 1,7 lagi. Log:9 menggabungkan skenario dasar dan ganda. Margin ≥5,8 di web:114 berlaku sebelum tambahan ekstensi. Build dan history MT5 belum dihitung. O-3 tetap estimasi tanpa izin eksekusi.

## MEDIUM · Matriks tertinggal

web/progres.html:93–94,114–115,413–414,869 sejalan dengan log untuk status utama dan NO-GO, dengan batas bukti di atas. reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md:1–15 masih v2.05 dan menunggu Apply, baris 26 merekam riwayat sebelum reboot. Tambahkan status terkini terpisah dari riwayat agar instruksi lama tidak memicu pengulangan Apply. S15/V0a terhambat, B22 menunggu ≥24 jam, L8 belum dijalankan. Kriteria tetap **150 ms, idle 0/30**. Tanpa operasi native, broker, pilot, historical backtest atau trading.
