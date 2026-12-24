# Rencana sesudah B22d sampai pilot demo (24 Des 2026, revisi 2)

**Rencana, HOLD. Bukan izin operasi.** Owner [memilih Jalur 1](https://github.com/2013tib-droid/Xauusd/pull/210#issuecomment-8034917714) (kandidat baru dulu, L8 sekali), menggantikan O-8′ dan urutan Q2/Q6, dengan semua syarat [IQA](https://github.com/2013tib-droid/Xauusd/pull/210#issuecomment-8034842167). Itu bukan izin Apply, S15, L8, reboot atau pilot. B22d belum berjalan dan **belum tentu lulus**. Per 24 Des 13:45Z, persetujuan hash dan izin Pasang dari owner belum terlihat di #206. Gate dan ambang tidak berubah.

Kode T1–T10 menandai sepuluh tahap yang ditambahkan IQA.

## 1. Urutan

Tanggal adalah **perkiraan** bila Pasang berjalan 25 Des dan setiap gate, review dan izin lancar sekali jalan. Setiap hari tertunda menggeser semua tahap sesudahnya.

| Tahap (WIB) | Prasyarat | Pelaksana | Izin owner | Durasi | Berhenti bila |
|---|---|---|---|---|---|
| **1. B22d, lalu Tutup** · 25–26 Des | Hash disetujui IQA (ada) dan owner. Verifikasi OK sebelum Salin, Nilai sekali. Tutup sesudah disposisi IQA. Bukti disalin ke luar VPS (T10) | Sesi VPS | Pasang sampai Nilai, lalu Tutup. Transfer bukti | ±25 jam + IQA 4–12 jam | Lihat §6. Selama seri: tanpa S12, S13, S15 atau perubahan task lain |
| **2. S12, S13/S13b, S15** · 27 Des | B22d ditutup, bukti S15 di Windows dicocokkan, rollback config dan `current.json` ke K2 sudah tertulis. Ukur C: sebelum S12 dan sesudah S13 (T8) | Sesi VPS, owner mengetik sandi | K4 baru, config, Apply per tahap, rollback | 2–3 jam | Rencana memuat selain S12, S13, S13b dan empat tugas S15. **S04c atau S07 muncul: STOP**, karena S07 bisa me-restart W32Time. C: < 42 GiB. Satu registrasi gagal: jangan ulangi |
| **3. Periksa pemasangan** · 27 Des | Cocokkan manual XML keempat tugas: SID, S4U/Interactive, RunLevel, pemicu, aksi (T4). Cocokkan freeze venv kandidat dan kontrol. Dua catatan Health berurutan OK termasuk jam | Sesi VPS, IQA | — | 1 jam | Ada selisih. Health WARN/CRIT jam: HOLD dan disposisi IQA, tanpa resync atau seri ulang. V0a hijau **tidak** membuktikan XML benar |
| **4. Alat L8** · 27–28 Des | PR kontrol (§3) dan PR penilai (§4) merge, suite Windows untuk alat dan deployment hijau, misalnya `uji_native_05c.ps1 -RegresiPenuh`, karena LANGKAH3 L8 hanya menjalankan `tests/realtime` (T6), SHA alat L8 disetujui, lalu checkout-nya diterima di VPS (T1) | Penyusun PR, IQA, sesi VPS | Merge, SHA alat L8, checkout | 0,5–1 hari | Checkout kotor, SHA berbeda, atau suite gagal |
| **5. V0a–V2** · 28 Des | Tahap 1–4 selesai, keputusan L8 (§4), V0c dari owner, C: diukur lagi (T8) | Sesi VPS | Snapshot | 30 menit | Exit ≠ 0. **Tidak boleh ada reboot antara snapshot dan L8** |
| **6. L8 (V3)** · 28 Des | V0–V2 hijau, firewall O-5, > 600 s sesudah boot, offset terukur < 0,1 s, Health tetap aktif | **Owner**, tanpa agen di VPS | K5 baru, jendela run | 3 jam, selesai sebelum 23:15 | Exit 1–4. Satu run, tanpa ulangan demi hijau |
| **7. V4 dan penilaian** · 29–30 Des | Bukti utuh dan disalin ke luar VPS (T10). IQA memeriksa **manual** `kontrol_gagal` dan LANGKAH3, karena penilai tidak menilainya (T5) | IQA | Terima V3/V4, EDR-L8-05 | 1–2 hari | Kontrol 0/10, suite tidak hijau, kegagalan bukan fail-closed, atau ada worker yatim |
| **8. V7** · 30 Des | V4 diterima, pasar buka. Dipindah ke depan reboot uji karena gerbang wrapper butuh MT5 (T3) | Owner login, sesi VPS probe | Login MT5 dan probe | 1 jam | Bukan DEMO, trading aktif, ada order/posisi, atau spesifikasi berbeda |
| **9. Reboot uji dan dua gerbang jam** · 30–31 Des | V7 lolos, prosedur §4 direview IQA | Sesi VPS, owner login MT5 lagi | Satu reboot, config dan mandat uji | 2 jam + IQA 1 hari | Collector jalan, gerbang terbuka sebelum jam siap, atau Health tidak pulih sendiri |
| **10. Berkas pilot** · 31 Des–2 Jan | Runbook pilot §2 dan §7 diganti dari `e120a91` ke `a7fea90` lewat PR dan disposisi IQA (T7). Dua jadwal LogRotate, satu rotasi nyata. B22 untuk pilot diputuskan | Penyusun PR, IQA | B22 untuk pilot, mandat B9/L7 | 1–2 hari | Ada baris [runbook pilot §1](../PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md) yang belum terpenuhi |
| **11. Pilot** · paling cepat 4 Jan | Pada T−30 menit **dan** tepat sebelum start: jam, akun DEMO, kunci trading, nol order/posisi (T9) | Owner di konsol, sesi VPS mencatat | Mandat tertulis | Maks. 2 jam + review ±1 hari | Pemicu runbook §5. Tidak diulang di sesi yang sama |

**Perkiraan pilot: paling cepat Senin 4 Jan, realistis 5–8 Jan 2027** (sebelumnya 30 Des dan 4–6 Jan). Penambahnya: persetujuan SHA alat L8, merge penilai yang harus menunggu hasil B22d, V7 sebelum reboot, bukti dua gerbang jam, dan libur 1 Jan.

**Aman disusun sekarang tanpa VPS, sebagai draft tanpa merge:** PR kontrol L8, PR penilai dan pencatatan pembungkus (T2), uji S15 di Windows sekali pakai, prosedur reboot uji, V8 dan jam pra-start, SHA runbook pilot, daftar periksa XML, rollback, dan formulir izin.

## 2. Disposisi Q1–Q7 dan SHA

| | Status sekarang |
|---|---|
| Q1 alat | **Diganti:** `a7fea90`, bersih dan detached. `ef2d217` ditolak karena belum memuat #193 |
| Q2 K2 tetap | **Diganti Jalur 1.** Syarat STOP, XML dan SID tetap. S04c sudah terpasang 21 Des menurut laporan |
| Q3 waktu | **Diganti:** S15 sesudah B22d. Seri tanpa Health diterima bersyarat. Hasilnya dilabeli "tanpa Health aktif" dan tidak boleh diklaim membuktikan jam stabil dengan Health |
| Q4 Health saat L8 | **Berlaku:** Health tetap aktif, L8 selesai sebelum 23:15 WIB |
| Q5 tanpa henti dini | **Berlaku** juga untuk B22d |
| Q6 kandidat pilot | **Terpenuhi lewat Jalur 1:** kontrol SHA baru yang direview, K5 baru, run formal baru |
| Q7 snapshot | **Diganti:** acuannya hasil formal B22d, dengan `-Metode M-B` dan syarat §4 |

**Tiga SHA dicatat terpisah:**

| Peran | SHA | Status |
|---|---|---|
| Kandidat | `a7fea9020f2fbc3006cd9aa672c1330276ea4216` | Disetujui owner. Tidak ikut berpindah bila alat berubah |
| Alat S15 dan validator snapshot | `a7fea9020f2fbc3006cd9aa672c1330276ea4216` | Disetujui owner untuk S15. Worktree baru, bukan `wt-b22d`. Sama dengan SHA alat di pra-registrasi B22d, jadi validatornya juga sama |
| Alat L8 | Commit merge sesudah PR kontrol dan PR penilai | **Belum ada.** `a7fea90` masih mengunci K2. Perlu persetujuan IQA dan owner |

`a7fea90` setara K2 hanya pada runtime (`xauusd/`, `tests/realtime`, dependensi, pin, preflight). Alat dan deployment berbeda. S15 **belum terbukti native**. #209 mengubah `xauusd/`, jadi tidak boleh ikut ke kandidat.

## 3. Jalur 1 dan syaratnya

Pilot wajib memakai kandidat baru, karena modul jam K2 bisa menilai jam sinkron padahal statusnya tidak lengkap. Pada Jalur 1, L8 berjalan sekali langsung di kandidat itu, jadi tidak ada L8 ulang.

- **PR kontrol L8** mengganti pin K2 dengan pin kandidat yang sama ketatnya, bukan parameter bebas, di: `uji_l8_native.ps1:111`, `run_ab_helipod.ps1:14-16`, `test_helipod_ab.py:18`, `test_helipod_jeda.py:30`, runbook L8 baris 93, 105, 120 dan 121, serta `ACCEPTANCE_CHECKLIST.md:68`. Direview IQA dan merge sebelum L8.
- **Tetap:** 150 ms, 30 run, idle 0/30, kontrol `060ab84` gagal ≥ 1/10 berselang-seling, L1/L2 gagal aman, 0 yatim, suite penuh hijau, satu run.
- **K4 baru** sebelum S12/S13 dan **K5 baru** sebelum L8. Referensi dan bukti K2 tidak dipakai untuk V3/V4 kandidat baru.
- **Bila salah satu syarat ditolak, L8 HOLD.** Jalur 2 (L8 di K2, lalu migrasi) tetap ada dengan syarat Q6 penuh dan keputusan owner baru.

## 4. Syarat jam: dari B22d ke L8, lalu ke pilot

**`V1b-MB` untuk L8.** PASS M-B tidak membuka L8 dengan sendirinya. Urutannya: baris `HASIL` PASS di `state\b22d\seri-b22d.log` (bukan `HASIL_TIDAK_SAH`), disposisi IQA, lalu keputusan tertulis owner. Baris di snapshot L8 hanya **salinan**, dengan syarat:

- SHA-256 `clock-series.csv`, T0, isi jendela, SHA validator dan nilai `Time` di config sama dengan hasil formal. Tautan disposisi, keputusan owner dan hash pra-registrasi dicatat.
- V1a AUTO-PASS di paket yang sama. Bila terjadi reboot sesudah snapshot, snapshot diambil ulang dengan disposisi IQA.

**PR penilai dan pembungkus.** Boleh disusun sekarang sebagai draft, tetapi **merge menunggu keputusan owner sesudah hasil B22d ada**.

- Bawaan tetap menolak. Opsi eksplisit menuntut tepat satu `V1b-MB AUTO-PASS` dan **nol** baris `V1b`. V0a, V0b, V1a dan V2 tetap wajib. Laporan selalu menulis `V1b-MB, bukan PASS V1b`.
- `l8_tanpa_agen.ps1` ditambah pencatatan **Event 12 terakhir dan offset terukur** sebelum pengukuran (T2). Tanpa itu, syarat > 600 s dan < 0,1 s tidak bisa dinilai.
- Tes penolakan: tanpa opsi, hash berbeda, baris ganda, `V1b` dan `V1b-MB` bersamaan, AUTO-FAIL, tanpa rujukan keputusan, boot ≤ 600 s, offset ≥ 0,1 s, serta data boot atau offset hilang.

**Dua gerbang jam wajib terbukti native sebelum pilot.**

1. **Wrapper collector sesudah reboot.** Dengan config pilot, `Start-QuantLabCollector.ps1` berhenti di `COLLECTOR_DISABLED` sebelum memeriksa jam. Karena itu dipakai salinan config dengan `Enabled=true`, State dan Logs terisolasi (termasuk salinan `current.json`), dan **tanpa `-Apply`**. Config produksi tidak diubah.
   - V8 diuji terpisah tanpa mandat: harus `NO_MANDATE`, dan task Collector produksi tetap nonaktif tanpa proses.
   - Uji jam memakai mandat uji berlabel dan MT5 terbuka. Bukti: menunggu selagi jam belum siap, lalu `WOULD_START` hanya sesudah sinkron dan |offset| ≤ 0,1 s.
   - Jam bisa sudah pulih sebelum MT5 sempat dibuka. Bila penolakan tidak teramati, tulis **BELUM TERBUKTI**, pilot tetap HOLD, dan minta disposisi IQA. Jangan mengubah jam, resync atau reboot berulang.
2. **Pra-start CLI pilot.** Pilot tidak melewati wrapper, dan atestasi HTTPS di CLI tidak menegakkan 0,1 s. Wajib ada pemeriksaan tertulis yang direview dan dibuktikan di host: sumber salah satu peer config, Leap sah, |offset| < 0,1 s, sinkron terakhir sesudah boot, dan > 600 s sesudah Event 12. Atestasi CLI tetap wajib sebagai lapis kedua.

**Batas pilot.** B22 untuk pilot tetap terbuka, karena M-B bukan V1b. V5/V6 tidak wajib untuk satu pilot maksimal 2 jam tanpa upload, eviction atau penghapusan, tetapi izinnya harus menulis **B7 NOT ESTABLISHED** dan menerima risiko kehilangan data sesi. Keduanya wajib sebelum pengumpulan berkelanjutan atau eviction. B17 tidak wajib ditutup untuk pilot tick baca-saja, tetapi tetap wajib untuk backtest historis dan Phase 04. V7 tetap wajib dan tidak menutup B17.

## 5. Keputusan owner yang masih terbuka, urut waktu

| # | Kapan | Keputusan | Rekomendasi |
|---|---|---|---|
| 1 | Sebelum 25 Des 09:50 WIB | Setujui hash `a43bd358…9387`, izin Pasang sampai Nilai, dan penonaktifan task darurat | Setuju, bila siap hadir mulai 08:00 WIB |
| 2 | Sekarang | Izinkan PR dan prosedur di akhir §1 disusun sebagai draft tanpa merge | Setuju, agar siap saat B22d selesai |
| 3 | Sesudah Nilai dan disposisi IQA | Izin Tutup B22d dan menyalin bukti ke luar VPS | Setuju, bila IQA tidak keberatan |
| 4 | Sesudah no. 3, hanya bila PASS M-B | Terima `V1b-MB` sebagai syarat masuk L8, lalu izinkan merge PR penilai | Tunggu hasil, ikuti disposisi IQA |
| 5 | Sesudah B22d ditutup | K4 baru, perubahan config, Apply S12/S13/S13b/S15 per tahap, dan rollback | Setuju per tahap, bila rencana hanya memuat tahap itu |
| 6 | Sesudah kedua PR direview | Merge PR kontrol, SHA alat L8, dan checkout-nya di VPS | Setuju, bila IQA menerima SHA yang sama |
| 7 | Sesudah tahap 1–4 selesai | Izin snapshot V0–V2, lalu K5 baru dan jendela L8 | K5 hanya bila V0–V2 hijau |
| 8 | Sesudah review L8 | Terima atau tolak V3/V4 dan putuskan EDR-L8-05 | Ikuti IQA, tanpa run ulang demi hijau |
| 9 | Sesudah V4 diterima | Izin login MT5 dan probe V7 | Setuju, saat pasar buka |
| 10 | Sesudah V7 | Satu reboot uji dengan config dan mandat uji terisolasi | Setuju, bila prosedurnya sudah direview |
| 11 | Sesudah kedua gerbang terbukti | Apakah B22 dengan M-B cukup untuk pilot | Belum, putuskan dengan pendapat IQA |
| 12 | Terakhir | SHA runbook pilot dan mandat pilot B9/L7, termasuk B7 NOT ESTABLISHED | Paling cepat 4 Jan, bila semua baris terpenuhi |

## 6. Bila B22d gagal

- **Jendela Pasang terlewat, belum ada yang berjalan:** bukan kegagalan seri. Buat jadwal, berkas, hash dan persetujuan baru.
- **Pasang atau Tugas gagal:** berhenti, jangan ulangi, dan pastikan task reboot nonaktif.
- **Verifikasi gagal:** ulangi sebelum Salin hanya bila sebabnya sementara. Selain itu jangan Salin.
- **Nilai AUTO-FAIL atau `HASIL_TIDAK_SAH`:** final. Jangan nilai ulang, ganti metode, naikkan plafon 1,0 s, resync, atau memulai seri pengganti.

Simpan bukti, minta disposisi IQA, lalu Tutup dengan izin owner. **L8 dan pilot HOLD, dan perkiraan tanggal di §1 gugur.** IQA dan owner memilih jalur baru: perbaikan jam oleh Helipod dengan V1b asli (disarankan), atau pindah host dengan kualifikasi ulang. Seri baru butuh alat, review dan pra-registrasi baru, sekitar 3–4 hari di luar waktu penyedia. Tahap 2–3 tetap bisa dikerjakan dengan izin terpisah, karena tidak bergantung pada lulusnya seri. Bila host diganti, tahap itu diulang.

## 7. Yang harus owner kerjakan sendiri

- **Sandi `quantlab`:** ketik di konsol VPS tepercaya, dua kali (Health dan LogRotate). Pastikan masih ingat, karena menggantinya butuh izin perubahan akun. Jangan kirim ke chat atau agen.
- **L8:** pasang dan cabut firewall O-5, tutup IDE, browser, MT5 dan semua sesi Claude di VPS, jalankan blok runbook, putus RDP dalam 90 detik, lalu jangan sambung selama 2 jam 30 menit.
- **MT5:** login DEMO untuk V7, segera sesudah reboot uji, dan untuk pilot. Matikan Algo Trading dan blokir trading lewat Python.
- **Pernyataan tertulis:** tanpa resync manual selama B22d, dan tanpa credential laptop di VPS (V0c).
- **Pilot:** tanda tangani izin dan tetap di konsol sampai selesai.
- **Helipod:** tagih jawaban tiket jam, karena itu syarat jalur V1b asli.
