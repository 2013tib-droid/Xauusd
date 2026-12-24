# Rencana sesudah B22d sampai pilot demo (24 Des 2026)

**Usulan, HOLD.** Disusun tanpa akses VPS dan bukan izin operasi. B22d belum berjalan dan **belum tentu lulus**. Per 24 Des 10:34Z, IQA sudah menyetujui [pra-registrasinya](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-8028732784), sedangkan persetujuan owner belum terlihat di #206. Semua durasi dan tanggal adalah **perkiraan** bila setiap gate lulus sekali jalan. Gate dan ambang tidak berubah.

## 1. Urutan (memakai Jalur 1 di §3)

| Tahap | Prasyarat | Pelaksana | Izin owner | Perkiraan | Berhenti bila |
|---|---|---|---|---|---|
| **Tutup B22d** | Verifikasi OK, Salin dan Nilai sekali, disposisi IQA | Sesi VPS | Tutup | 15 menit, selesai ±26 Des malam WIB | Hash/proses tidak cocok. Bila Tutup gagal, nonaktifkan kedua task |
| **S04c/S15**, didahului S12/S13 | B22d ditutup, bukti S15 di Windows dicocokkan, C: ≥ 42 GiB, folder task `\QuantLab\` kosong, IQA menerima urutan baru | Sesi VPS, owner mengetik sandi | K4 baru, ubah SHA di config, Apply per tahap, rollback | 2–3 jam | Rencana di luar daftar, XML/SID berbeda, atau satu registrasi gagal. Jangan ulangi |
| **V0a–V2** | S15 terpasang, dua catatan Health OK termasuk jam, CSV formal B22d, V0c | Sesi VPS | Snapshot | 30 menit | Exit ≠ 0. Jangan ulang demi hijau |
| **L8 (V3)** | V0–V2 hijau, keputusan dan penilai §4, kontrol L8 untuk SHA baru sudah merge, firewall O-5, > 600 s sesudah boot | **Owner**, tanpa agen di VPS | Keputusan L8 tertulis, K5 baru | 3 jam, selesai sebelum LogRotate 23:15 WIB | Exit 1–4, termasuk preflight gagal atau kontrol 0/10. Satu run saja |
| **V4** (B8/B13) | Bukti L8 utuh | IQA | Penerimaan V3/V4, EDR-L8-05 | 0,5–1 hari | Kegagalan bukan fail-closed, atau ada worker yatim |
| **Reboot uji**: V8, gerbang jam, Health | V4 diterima, prosedur disetujui IQA | Sesi VPS | Satu reboot | 1–2 jam | Collector jalan tanpa mandat, atau gerbang terbuka saat jam belum siap |
| **V7** (MT5 baca-saja) | V4 diterima, pasar buka | Owner login, sesi VPS probe | Probe | 30–60 menit | Bukan DEMO, trading aktif, ada order/posisi, atau spesifikasi berbeda |
| **Pilot** | Semua baris [runbook pilot §1](../PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md) termasuk B22 (§4), dua jadwal LogRotate dengan satu rotasi nyata | Owner di konsol, sesi VPS mencatat | Mandat tertulis B9/L7 | Maks. 2 jam + review ±1 hari | Pemicu runbook §5. Tidak diulang di sesi yang sama |

**Bisa dikerjakan sekarang tanpa VPS:** dua PR draft (§3, §4), bukti S15 di Windows lain, prosedur reboot uji, SHA di runbook pilot, dan penegasan IQA apakah V5/V6 serta B17 wajib sebelum pilot.

## 2. Disposisi Q1–Q7 dan SHA alat S15

Sumber: [Q1–Q3](https://github.com/2013tib-droid/Xauusd/pull/192#issuecomment-7899470431), [Q4–Q7](https://github.com/2013tib-droid/Xauusd/pull/192#issuecomment-7899491690).

| | Status | Pembaruan |
|---|---|---|
| Q1 alat | **Perbarui** | Registrasi S15 ditolak dengan `ef2d217`, yang belum memuat #193. Syarat checkout bersih dan detached tetap |
| Q2 K2 tetap | **Sebagian** | Syarat STOP, XML dan SID tetap. S04c sudah terpasang 21 Des, jadi pada K2 tinggal empat tugas S15. "L8 pada K2" gugur bila Jalur 1 dipilih |
| Q3 waktu | **Perbarui** | T-A gugur, berlaku T-D (sesudah seri ditutup). B22d berjalan **tanpa** Health, padahal Q3 ingin Health teruji sebelum seri final. Perlu disposisi IQA |
| Q4 Health saat L8 | **Berlaku** | — |
| Q5 tanpa henti dini | **Berlaku** | B22b selesai, asasnya berlaku juga untuk B22d |
| Q6 kandidat pilot | **Berlaku** | CSV rujukan menjadi B22d. Usulan SHA lama (`49ae0fd`, `e120a91`) belum memuat #193. Urutannya berubah bila Jalur 1 dipilih |
| Q7 snapshot | **Perbarui** | Acuannya hasil formal B22d, bukan P6 B22c. Perintah [O-8 §4.2](RENCANA_O8_PROVISIONING_PRA_L8_20261221.md) perlu `-Metode M-B` |

**Usulan SHA alat S15: `a7fea9020f2fbc3006cd9aa672c1330276ea4216`** (merge #206), di worktree baru, bukan `wt-b22d`. Skrip deploy dan modulnya identik dengan #193 dan `cc38eb8` yang sudah disetujui owner. Bedanya, `cc38eb8` tidak punya `-Metode M-B`, sehingga V0–V2 butuh checkout kedua. Alat M-B sudah direview IQA, dan CI `uji`, `build` dan `deploy` hijau di SHA ini. `main` `ec583c3` hanya menambah catatan. Persetujuan untuk `cc38eb8` tidak otomatis pindah, dan S15 tetap **belum terbukti native**.

## 3. Kandidat baru dan L8 ulang

**Kandidat baru wajib.** Menurut Q6, modul jam K2 (`44b41c8`) bisa menilai jam sinkron padahal statusnya tidak lengkap. **L8 ulang tidak otomatis wajib, tetapi juga tidak otomatis bebas:** L8 di K2 hanya berlaku untuk kandidat baru bila V3/V4 sah, kesetaraan terbukti, dan IQA serta owner menerimanya per gate.

| | Jalur 1: kandidat baru dulu, L8 sekali | Jalur 2: L8 di K2, lalu migrasi (O-8′ sekarang) |
|---|---|---|
| Pekerjaan | S15, V0–V2 dan penerimaan LogRotate satu kali | S15 dan V0–V2 dua kali, ditambah suite Windows dan disposisi kesetaraan |
| Kode | Kunci K2 di `uji_l8_native.ps1:111` dan `run_ab_helipod.ps1`, tes serta runbook L8 §5 diganti lewat PR | Tidak ada |
| Risiko | Menunggu PR dan IQA | Bila kesetaraan ditolak: L8 kedua dan PR yang sama, tambahan 2–3 hari |
| Pilot | Paling cepat 30 Des, realistis **4–6 Jan 2027** | Paling cepat 4 Jan, realistis 5–8 Jan 2027 |

**Rekomendasi: Jalur 1 dengan kandidat `a7fea90`.** Bukti L8 menjadi langsung, dan PR kontrol bisa direview bersama PR penilai yang memang dibutuhkan sebelum L8. Syaratnya, IQA dan owner mengganti O-8′ dan urutan Q2/Q6 secara tertulis. Bila ditolak, pakai Jalur 2.

- `xauusd/`, `tests/realtime`, dependensi dan preflight identik antara K2 dan `a7fea90`. #209 mengubah `xauusd/`, jadi jangan mengambil kandidat dari `main` sesudah #209 masuk.
- Pergantian SHA saja tidak membutuhkan seri 24 jam baru, asalkan hash CSV, host dan konfigurasi waktu terbukti sama.
- Pasar libur 1 Jan, dan kepadatan tick di pekan akhir tahun kurang mewakili.

## 4. Bila B22d PASS dengan M-B

PASS M-B **tidak membuka L8** ([keputusan owner](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-7993346494)). Yang dibutuhkan:

1. **Keputusan tertulis owner sesudah hasil ada**, dengan semua syarat di keputusan itu.
2. **PR tersendiri untuk `nilai_bukti_l8.py`.** Usulan isinya:
   - Bawaan tetap menolak `V1b-MB`. Opsi M-B eksplisit wajib disertai tautan keputusan owner dan SHA-256 CSV formal, yang harus sama dengan `clock-series.csv` di snapshot.
   - Tepat satu `V1b-MB AUTO-PASS`. V0a, V0b, V1a dan V2 tetap wajib.
   - `mulai_pengukuran` > 600 s sesudah boot terakhir (Event 12), dengan offset V1a dari boot yang sama < 0,1 s.
   - Laporan selalu menulis `V1b-MB, bukan PASS V1b`. Hasil terbaik tetap kandidat yang menunggu IQA. Sertakan tes penolakan.
3. **Penegasan IQA.** [Runbook B22d](RUNBOOK_B22D.md) tidak mengakui keluaran validator di luar `Seri-B22d.ps1` sebagai hasil formal, padahal snapshot L8 dibuat di luarnya. Usulan: baris itu hanya salinan yang terikat hash ke hasil formal.
4. **B22 untuk pilot tetap terbuka.** Runbook pilot meminta V1b < 0,1 s. Perlu keputusan terpisah sesudah gerbang jam terbukti native. Pilot memakai CLI manual yang tidak melewati `Start-QuantLabCollector.ps1`, jadi IQA perlu menetapkan gerbang mana yang diuji.

## 5. Keputusan dan tugas owner

**Keputusan**

1. **B22d:** setujui hash `a43bd358…9387`, izin Pasang, dan penonaktifan task darurat. *Rekomendasi: setuju, bila siap 25 Des 08:00–09:50 WIB.*
2. **Tutup B22d:** beri izin yang baru berlaku sesudah IQA tidak keberatan. *Rekomendasi: setuju, agar tidak menunggu dua kali.*
3. **Urutan:** ganti O-8′ dengan Jalur 1. *Rekomendasi: setuju, bila IQA menerima.*
4. **SHA:** tetapkan `a7fea90` sebagai alat S15 dan kandidat baru. *Rekomendasi: setuju, bila IQA menerima.*
5. **Dua PR draft** (kontrol L8 dan penilai): izinkan disusun sekarang tanpa merge. *Rekomendasi: setuju, ini pekerjaan blocker, bukan fitur.*
6. **Pemasangan:** beri K4 baru dan izin config, S12, S13, S15 serta rollback per tahap. *Rekomendasi: putuskan sesudah B22d ditutup.*
7. **L8 dengan M-B:** terima `V1b-MB` sebagai syarat masuk L8 dan beri K5 baru. *Rekomendasi: tunggu hasil dan disposisi IQA.*
8. **Penerimaan L8:** terima V3/V4 dan putuskan EDR-L8-05. *Rekomendasi: ikuti review IQA, tanpa run ulang demi hijau.*
9. **Reboot uji:** izinkan satu reboot sesudah L8. *Rekomendasi: setuju, sesudah prosedurnya direview.*
10. **B22 untuk pilot:** tentukan apakah M-B cukup. *Rekomendasi: belum, tunggu gerbang jam terbukti dan pendapat IQA.*
11. **V7 dan pilot:** beri izin probe, lalu mandat pilot terpisah. *Rekomendasi: jadwalkan pilot mulai 4 Jan.*
12. **Tiket Helipod:** tagih jawabannya. *Rekomendasi: ya, karena itu syarat jalur V1b asli (M-A).*

**Harus dikerjakan sendiri**

- Menulis persetujuan di GitHub dan menghubungi Helipod.
- Mengetik sandi `quantlab` di konsol VPS tepercaya, dua kali per pemasangan S15 (Health dan LogRotate). Pastikan masih ingat, karena menggantinya adalah perubahan akun yang butuh izin sendiri. Jangan kirim sandi ke chat atau agen.
- Memasang, menguji dan mencabut firewall O-5 di konsol cloud.
- Menjalankan L8: tutup IDE, browser, MT5 dan semua sesi Claude di VPS, jalankan blok runbook, putus RDP dalam 90 detik, lalu jangan sambung selama 2 jam 30 menit.
- Menyatakan tertulis: tanpa resync manual selama B22d, dan tanpa credential laptop di VPS (V0c).
- Login MT5 DEMO, mematikan Algo Trading, dan memblokir trading lewat Python.
- Menandatangani izin pilot dan berada di konsol selama pilot agar bisa menghentikannya.

## 6. Bila B22d gagal

- **Jendela Pasang terlewat, belum ada yang berjalan:** bukan kegagalan seri. Buat jadwal, berkas, hash dan persetujuan baru.
- **Pasang atau Tugas gagal:** berhenti, jangan ulangi, dan pastikan task reboot nonaktif.
- **Verifikasi gagal:** ulangi sebelum Salin hanya bila sebabnya sementara. Selain itu jangan Salin.
- **Nilai AUTO-FAIL atau `HASIL_TIDAK_SAH`:** final. Jangan nilai ulang, ganti metode, naikkan plafon 1,0 s, resync, atau memulai seri pengganti.

Simpan semua bukti, minta disposisi IQA, lalu Tutup dengan izin owner. **L8 dan pilot tetap HOLD.** IQA dan owner lalu memilih jalur baru: perbaikan jam oleh Helipod dengan V1b asli (disarankan), atau pindah host dengan kualifikasi ulang. Seri baru butuh alat, review dan pra-registrasi baru, sekitar 3–4 hari di luar waktu penyedia. Sementara itu S12/S13/S15, V0a, V0b, V1a, V2 serta penerimaan Health dan LogRotate tetap bisa dikerjakan dengan izin terpisah, karena tidak bergantung pada lulusnya seri. Bila host diganti, semuanya diulang.
