# B22d · Metode penilaian jam sesudah reboot (O2 jalur B)

**Revisi 1 · draft · 23 Desember 2026.** Dokumen ini direvisi sesuai [disposisi IQA 7973697275](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7973697275) atas versi `92657ef`, serta keputusan owner [7974512984](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984) dan [7974536161](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161). Isinya hanya dokumen. Tidak ada operasi VPS, perubahan task, config waktu, reboot, resync atau seri baru. Bukti B22b dan B22c tidak disentuh. Metode apa pun **tidak berlaku surut ke B22c**. Hasil B22c tetap V1b AUTO-FAIL permanen ([disposisi IQA](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7969942370), [Tutup](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7973215411)). B22d, S15, V0a, L8 dan pilot tetap HOLD. Feature freeze dan semua safety gate tetap berlaku.

Jalur A (tiket ke Helipod soal jam awal guest KVM) sudah dikirim owner. Dokumen ini adalah jalur B dari keputusan owner O2 (22 Des). Ia tidak mengulang diagnosis dan alat di [#204](https://github.com/2013tib-droid/Xauusd/pull/204) (`5d2230c`), dan hanya menjawab empat butir yang masih terbuka di [ringkasan review #204](https://github.com/2013tib-droid/Xauusd/pull/204#issuecomment-7935423221).

## 0. Status keputusan

| Hal | Status |
|---|---|
| Disposisi IQA atas `92657ef` | 9 TERIMA, 3 TOLAK (butir 8, 11, 12). Butir yang ditolak sudah diganti di revisi ini sesuai disposisi. |
| M-A | Jalur utama. Diterima IQA (butir 4). |
| M-B | **Diterima owner secara tertulis, dengan definisi pengganti IQA** (§3, [7974512984](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984)). Definisi M-B di `92657ef` tidak berlaku. M-B adalah penerimaan risiko dan pelonggaran terhadap teks V1b, bukan perbaikan teknis. |
| Batas menunggu Helipod | Saat review IQA atas alat M-B selesai, tanpa tanggal kalender ([7974536161](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161), §5). |
| Penyusun | Boleh menyiapkan revisi dokumen dan alat M-B di repo lewat PR draft. Tidak ada izin operasi. |
| Masih perlu persetujuan terpisah | Merge; persetujuan tertulis IQA dan owner atas label metode, hash dokumen, SHA alat dan jadwal sebelum Pasang; setiap operasi VPS termasuk Pasang, reboot dan Nilai. |

Langkah IQA berikutnya hanya **mencocokkan teks revisi ini dengan disposisi**, tanpa review metode baru. Alat M-B direview terpisah.

## 1. Masalah

1. **V1b sebagaimana tertulis** ([checklist](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md)): seri ≥ 24 jam, *setiap* sampel tersinkron dengan offset terukur dan |offset| < 0,1 s, minimal satu reboot, dan setiap gap antarsampel > 0 dan ≤ 600 s termasuk melintasi reboot. Aturan gap 600 s masuk pada 17 Des (`6e33e47`, PR #137, merged 17 Des 09:16Z), **sebelum** B22b dan B22c.
2. **B22c, 21 Des.** T0 (sampel terakhir sebelum reboot) jatuh pada 11:31:02.8989017Z. Sampel pertama sesudah boot (T0 + 137,8 s) mencatat +0,978997 s. Dua peer independen juga melihat sekitar +0,978 s sebelum W32Time menerima sumber, dan sekitar 5 menit kemudian offset −0,0637 s. Jam guest sudah meleset sekitar 1 s sebelum disiplin dimulai ([#204 PEMULIHAN §1](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)).
3. **Tiga reboot, hanya satu gagal karena offset.**
   - **B22 (19 Des):** sampel pertama pascaboot pada T0 + 415,8 s mencatat −0,028848 s, di bawah ambang.
   - **B22b (20 Des):** sampel pertama pascaboot mencatat 0,007783 s. Seri gagal karena `synced=False`, bukan karena offset. Pergeseran boot sekitar 1,27 s konsisten dengan koreksi langsung (*step*) oleh W32Time.
   - **B22c (21 Des):** gagal karena offset, seperti butir 2.
4. **Batas fisik koreksi bertahap.** Koreksi bertahap W32Time paling cepat 0,5 s/s, dan penyesuaian 262 pertama pada B22c baru terjadi sesudah sampel itu. Bila selisih awal sekitar 1 s **dikoreksi bertahap**, sampel yang diambil segera setelah sync akan di atas 0,1 s, apa pun parameter guest-nya. Sampel itu bisa lolos bila selisih awalnya sudah kecil (urusan penyedia) atau bila selisih itu dikoreksi dengan step, seperti kemungkinan pada B22b. Waktu sampel pertama juga ikut menentukan hasil (§2).

**Akibatnya,** B22d dengan V1b sebagaimana tertulis dan tanpa perubahan di sisi penyedia **berisiko tinggi gagal bila selisih awal dikoreksi bertahap**. Biayanya sekitar 30 jam per seri.

## 2. Inkonsistensi ukur pada V1b sekarang

V1b sudah mengizinkan seri **tanpa sampel sama sekali** sampai 600 s sesudah T0. Seandainya sampel pertama pascaboot jatuh pada T0 + 590 s, transien awal tidak akan pernah teramati. B22c gagal karena peluncur kebetulan sudah siap mencatat pada T0 + 138 s. B22 mendukung hal yang sama dari arah sebaliknya: sampel pertamanya baru jatuh pada T0 + 415,8 s dan lolos. Artinya, lulus atau gagalnya V1b sekarang ikut ditentukan oleh **kapan peluncur siap**, bukan hanya oleh keadaan jam. Variasi itu bukan sifat jam.

Desain operasionalnya juga mengandaikan ada masa pemulihan. Sesudah boot, [`Start-QuantLabCollector.ps1`](../../deployment/vps/scripts/Start-QuantLabCollector.ps1) (L115) menolak start sampai jam tersinkron dan |offset| ≤ `TargetOffsetS`. Ia menunggu paling lama `ClockWaitMinutes` (60), lalu gagal dengan `CLOCK_NOT_READY` (CLK-BOOT-01: tunggu sinkron, bukan resync paksa). Gerbang ini baru terbukti di kode dan tes, belum di VPS (S15 HOLD). Selama aplikasi berjalan, Health hanya memberi WARN bila offset melampaui batas, tanpa menghentikan apa pun.

Inkonsistensi ini **tidak membenarkan** pelonggaran diam-diam. Ia hanya menunjukkan bahwa pertanyaan metodenya sah dan harus diputuskan secara terbuka.

## 3. Pilihan metode

| | Metode | Ambang 0,1 s | Bergantung Helipod | Sifat | Status |
|---|---|---|---|---|---|
| **M-A** | V1b tidak berubah, jam awal guest diperbaiki penyedia | tetap untuk semua sampel | ya | perbaikan teknis | **jalur utama** |
| **M-B** | Jendela tetap (T0, T0 + 600 s] dengan plafon 1,0 s dan aturan sampel terakhir | tetap di luar jendela dan pada sampel terakhir di jendela | tidak | **pelonggaran teks V1b, penerimaan risiko owner** | cadangan, diterima owner tertulis |
| M-C | Jadwal sampel formal tetap (mis. T0 + 480 s) | sampel sebelumnya tidak dinilai | tidak | pelonggaran | ditolak |
| M-D | Peluncur menunggu offset < 0,1 s sebelum mencatat | — | tidak | seleksi berdasarkan hasil | ditolak |
| M-E | Mengubah ambang, `MaxAllowedPhaseOffset`, memaksa step atau resync | dilonggarkan | tidak | pelonggaran atau merusak kronologi | ditolak |
| M-0 | Jalankan B22d sekarang dengan V1b lama tanpa perubahan penyedia | tetap | tidak | sah, tetapi berisiko tinggi gagal bila selisih awal dikoreksi bertahap | tidak dijalankan |

### M-A · V1b tidak berubah, jam awal guest diperbaiki penyedia

- **Dasar.** Ini menghilangkan penyebab fisik di §1 butir 4. Seluruh kriteria tetap, termasuk sampel pertama pascaboot.
- **Risiko.** Penyedia bisa saja tidak sanggup atau tidak memberi jadwal. Perubahan node atau image juga dapat membatalkan kesetaraan host, sehingga perlu kualifikasi ulang. Satu reboot yang kebetulan baik pun tidak membuktikan perbaikan.
- **Kriteria sebelum data.** V1b dan guard #195 apa adanya. Sebelum Pasang harus ada bukti tertulis dari penyedia tentang apa yang diubah, beserta penilaian kesetaraan host. Bukti penyedia adalah **syarat masuk, bukan bukti bahwa perbaikannya berhasil**. Satu seri, satu reboot terjadwal, semua sampel dinilai.
- **Pelonggaran?** Tidak. Tidak ada kriteria yang berubah.

### M-B · Jendela tetap yang dijangkarkan ke T0, dengan plafon dan aturan sampel terakhir

**Definisi (pengganti dari IQA, diterima owner).**

> Jendela adalah (T0, T0 + 600 s] menurut `utc` sampel. T0 adalah sampel terakhir sebelum satu-satunya reboot.
> 1. Setiap sampel di jendela wajib tersinkron, bersumber peer sah, terukur, berhingga dan **|offset| < 1,0 s**. Batas ini juga berlaku untuk nilai RECHECK dan RETRY_OFFSET.
> 2. **Sampel terakhir di dalam jendela wajib |offset| < min(0,1; `TargetOffsetS`)**. Bila hanya ada satu sampel, sampel itulah yang diuji.
> 3. Setiap sampel sebelum dan sesudah jendela wajib |offset| < min(0,1; `TargetOffsetS`).
> 4. Tepat satu pergantian boot di seluruh seri. Syarat V1b lain tetap, termasuk gap (0,600].

Aturan 2 memilih sampel menurut waktu, bukan nilai. Yang dilonggarkan tinggal sampel jendela sebelum sampel terakhir. Panjang dan jangkar jendela tetap. Jendela tidak diperpanjang dari waktu boot atau sync, karena jangkar yang ikut bergeser dengan sync yang terlambat akan bergantung pada hasil.

Definisi M-B di `92657ef` (tanpa ambang di dalam jendela, sampel pertama yang diuji baru sesudah jendela) **ditolak IQA dan tidak berlaku**. Definisi itu tidak menegakkan janji 600 s: sampel pertama yang diuji bisa jatuh hampir di T0 + 1.200 s (dengan irama B22c sekitar T0 + 738 s), sedangkan V1b sekarang menuntut sampel < 0,1 s paling lambat T0 + 600 s. Tanpa plafon, galat berapa pun di dalam jendela juga akan diterima. Aturan 2 dan plafon aturan 1 menutup kedua celah itu.

- **Dasar.**
  1. Janji 600 s ditegakkan oleh aturan 2: harus ada sampel < 0,1 s paling lambat T0 + 600 s, sama seperti V1b sekarang. Yang berbeda dari V1b hanya sampel jendela sebelum sampel terakhir, yang boleh sampai < 1,0 s.
  2. Klasifikasi sampel bergantung hanya pada stempel waktunya, tidak pada nilai offset, sehingga tidak ada pemilihan sampel berdasarkan hasil.
  3. Tidak ada sampel yang dibuang. Semua tetap di CSV dan laporan.
  4. Metode ini menyamakan V1b dengan desain CLK-BOOT-01: sesudah reboot sistem menunggu jam, dan yang diuji adalah apakah jam kembali dan bertahan.
- **Dasar plafon 1,0 s.** Angka ini adalah nilai baku `MaxAllowedPhaseOffset` untuk host standalone, yaitu batas koreksi bertahap W32Time ([#204 PEMULIHAN §2](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)). Nilai efektif host belum ada di repo. Batas 2,0 s di preflight sudah ada sejak 13 Des, tetapi lebih longgar. Plafon ini **tidak buta data**: baris 23 B22c (0,978997 s) lolos dengan selisih tipis. Plafon tetap 1,0 s apa pun nilai efektif host, dan **tidak dinaikkan bila B22d gagal tipis**.
- **Risiko.**
  1. Sampai 600 s sesudah reboot, galat jam sampai < 1,0 s diterima tanpa kegagalan, selain pada sampel terakhir di jendela. Ini hanya aman bila tidak ada yang beroperasi sebelum gerbang jam terbuka. Gerbang itu belum terbukti di VPS, dan Health tidak menghentikan apa pun saat berjalan.
  2. M-B dipilih sesudah melihat B22c (pernyataan terbuka di bawah).
  3. Validator V1b, guard #195 dan `Transisi-B22d.ps1` perlu perubahan beserta regresinya, dan itu perlu review terpisah (§6, perubahan alat).
  4. Bila selisih awal sesudah reboot ≥ 1,0 s atau pulihnya lebih lambat dari 600 s, seri tetap gagal. Itu memang dikehendaki.
- **Kriteria sebelum data.** Definisi di atas, T0, 600 s, 1,0 s dan 0,1 s dibekukan dalam dokumen yang hash-nya disetujui tertulis oleh IQA dan owner sebelum baris pertama. Validator dan guard yang menerapkannya di-review dan dipatok SHA-nya. Seluruh nilai offset di dalam jendela dilaporkan.
- **Syarat keselamatan (butir 9).** M-B hanya boleh dipakai untuk pilot bila gerbang jam collector (`CLOCK_NOT_READY`) terbukti **native di VPS sesudah reboot**. Simulasi tidak cukup. Hasil seri dicatat **"PASS metode M-B"**, bukan PASS V1b asli.
- **Pelonggaran? Ya, terhadap teks V1b.** Metode ini meluluskan lintasan yang ditolak oleh "setiap sampel < 0,1 s", misalnya sampel seperti baris 23 B22c bila sampel terakhir di jendela sudah < 0,1 s. Nilai ambang 0,1 s tidak diubah, dan di luar jendela tidak ada yang berubah. M-B adalah **keputusan owner** untuk menerima galat jam sampai < 1,0 s dalam 600 s sesudah reboot, sebagai pelonggaran V1b. **Ini bukan perbaikan teknis** dan tidak boleh dicatat sebagai perbaikan teknis.

#### Pernyataan terbuka: M-B dipilih sesudah melihat B22c

**Angka 600 s tidak disetel sesudah B22c. Pemakaiannya sebagai jendela pemulihan dipilih sesudah melihat data.**

- Batas gap 600 s masuk lewat `6e33e47`, PR #137, yang merged 17 Des 09:16Z. Itu empat hari sebelum reboot B22c. Teks aslinya sudah menyebut "termasuk reboot".
- Tujuan asalnya toleransi satu sampel terlambat, bukan masa bebas ambang. Pemakaian 600 s sebagai tenggat pemulihan offset baru ditemukan sesudah kegagalan B22c (21 Des 11:56Z).
- Saat usulan ditulis, sudah diketahui bahwa B22c pulih ke −0,0637 s sekitar 5 menit sesudah baris 23. M-B akan membebaskan satu-satunya pelanggaran offset B22c yang dilaporkan. Plafon 1,0 s pun ditetapkan sesudah nilai baris 23 (0,978997 s) diketahui.
- **B22c tetap AUTO-FAIL.** M-B tidak berlaku surut dan B22c tidak dinilai ulang dengan M-B, termasuk untuk "informasi".

Bias ini tidak membatalkan M-B, karena aturannya dibekukan sebelum ada data B22d. Namun M-B **tidak boleh disebut bebas dari pengaruh B22c**.

### M-C · Jadwal sampel formal tetap (kandidat F)

- **Dasar.** Waktu sampel ditetapkan sebelum reboot, jadi tidak bergantung pada hasil.
- **Masalahnya.** Sampel yang sudah terukur sebelum jadwal dikeluarkan dari penilaian. Jadi M-C lebih lemah daripada M-B, yang tetap mencatat, menguji dengan plafon dan melaporkan semua sampel.
- **Koreksi atas `92657ef`.** Angka 480 s **tidak** muncul sesudah B22c. Ia sudah ada pada 20 Des sebagai target peluncuran (`a4380e0`, [RENCANA_SERI_B22_BARU](RENCANA_SERI_B22_BARU_20261220.md)). Penolakan M-C tetap berlaku karena sampel yang sudah terukur dikeluarkan dari penilaian.
- **Pelonggaran?** Ya, dan lebih besar daripada M-B. Tetap sebagai penanda diagnostik saja.

### M-D · Peluncur menunggu offset di bawah ambang

Peluncur baru mencatat sampel pertama setelah offset < 0,1 s, sehingga nilai yang gagal tidak pernah masuk CSV. Itu **seleksi berdasarkan hasil**, dan IQA sudah menahannya ([RUNBOOK_B22D](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/RUNBOOK_B22D.md)). Ditolak.

### M-E · Mengubah ambang atau disiplin jam

Contohnya ambang 1 s untuk seluruh seri, mengubah `MaxAllowedPhaseOffset`, memaksa step atau resync. Ambang yang lebih besar untuk seluruh seri adalah pelonggaran terang-terangan. Step dan resync merusak urutan UTC dan dilarang owner. Ditolak. Plafon 1,0 s pada M-B hanya berlaku di dalam jendela dan tidak mengubah disiplin jam host.

### M-0 · Jalankan sekarang tanpa perubahan

Metode ini sah, tetapi berisiko tinggi gagal bila selisih awal dikoreksi bertahap (§1). Data replikasi selisih awal pun tidak memerlukan seri baru, karena event historis bisa dibaca ([#204 PEMULIHAN §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)). Tidak dijalankan.

**Jalur.** M-A jalur utama. M-B sudah diputuskan owner sebagai cadangan. Pilihan untuk B22d mengikuti tabel jalur di §5. Jangan menggabungkan M-A dan M-B dalam satu seri. Metode dikunci sebelum Pasang dan tidak berubah sesudahnya.

## 4. Butir terbuka dari review #204

| Butir | Putusan | Dasar | Risiko | Kriteria sebelum data | Pengaruh pada 0,1 s |
|---|---|---|---|---|---|
| 1. Batas otomatis vs manual | Daftar manual di [B22D_BLOCKER §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/B22D_BLOCKER_20261222.md) diterima dengan **prinsip veto**: pemeriksaan manual hanya bisa menggagalkan, tidak pernah meluluskan. Semua yang menentukan PASS dihitung otomatis dari salinan berhash, termasuk klasifikasi jendela M-B dari T0. Daftar §3 cukup untuk Verifikasi. Penerimaan akhir tetap memerlukan pernyataan owner tanpa resync manual. | Penilaian manual tidak boleh memasukkan pilihan berdasarkan hasil. | Manual yang terlewat tidak bisa menghasilkan PASS palsu, hanya membuat bukti tidak lengkap. | Daftar manual dibekukan, dan setiap butirnya punya bukti yang dicatat sebelum hasil dipakai. | Tidak ada. |
| 2. Batas 360 s dari jadwal reboot | Diterima. Yang dibatasi adalah **stempel `.reboot.log`**: ≤ jadwal + 360 s (inklusif), seperti di `Transisi-B22d.ps1` L197. **Event 12 tidak ikut dibatasi 360 s**, karena Event 12 terjadi sesudah shutdown dan boot. Event 1074 dan 12 cukup berada di jendela query Verifikasi dan berurutan dengan stempel `.reboot.log`. | Ini kepatuhan prosedur, yaitu reboot terjadi seperti dijadwalkan, bukan akurasi jam. Jadwal ditetapkan sebelum data. Menghitung dari jadwal lebih ketat, karena setiap keterlambatan skrip ikut terhitung. | FAIL palsu bila skrip reboot tertunda, misalnya oleh update. Risiko ini fail-closed, dan pemeriksaan P7 atas pending reboot sudah ada. | 360 s dan jadwal UTC dibekukan sebelum Pasang dan tidak diubah sesudahnya. | Tidak ada. Gap ≤ 600 s dan ambang tetap. |
| 3. Cek silang tertinggal > 600 s | Diterima sebagai FAIL integritas. Batas ini hanya memeriksa kelangsungan proses. Offset cek silang tidak dinilai, tetapi tetap dilaporkan. | Cek silang ke server independen bersifat diagnostik. Batas ini hanya memastikan proses kedua hidup: dua kali intervalnya (300 s), sama dengan gap V1b. | FAIL palsu bila stripchart ke dua server tertahan timeout. Risiko ini fail-closed. | Baris cek silang terakhir ≥ baris utama terakhir − 600 s, dengan kedua server ada sebelum dan sesudah boot. | Tidak ada. Pada M-B, nilainya di dalam jendela menjadi pembanding independen bahwa selisih awal adalah keadaan jam, bukan artefak ukur. |
| 4. Jam awal guest sesudah reboot | Lihat §3: M-A utama, M-B cadangan dengan definisi pengganti, M-C/M-D/M-E/M-0 ditolak. | §1 dan §2. | §3. | §3 dan §6. | M-A tidak melonggarkan. M-B melonggarkan terhadap teks dan dinyatakan terbuka sebagai keputusan owner. |

## 5. Diputuskan sekarang atau menunggu Helipod

| Bisa sekarang | Menunggu Helipod |
|---|---|
| Semua 12 butir disposisi IQA | Apakah jam awal bisa diperbaiki, kapan, dan buktinya |
| Keputusan tertulis owner atas M-B (sudah, [7974512984](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984)) | Apakah node atau image berubah |
| Revisi dokumen, alat M-B, review dan CI | Pilihan M-A atau M-B menurut tabel berikut |
| Peluncur, skrip reboot dan langkah Pasang/Tugas/Salin/Nilai/Tutup | |
| Batas menunggu Helipod (sudah, [7974536161](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161)) | |

| Jawaban Helipod | Jalur |
|---|---|
| Perbaikan dengan bukti tertulis, node dan image sama | **M-A**, sesudah inventaris ulang host |
| Perbaikan dengan pindah node atau ganti image | Kualifikasi ulang host dulu. **B22d belum bisa langsung mulai.** |
| Menolak, tidak tahu, hanya penjelasan, atau tanpa bukti | **M-B** (sudah diputuskan owner tertulis) |
| Tidak menjawab sampai batas owner | Sama dengan baris di atas |

**Batas menunggu Helipod** adalah saat review IQA atas alat M-B selesai, tanpa tanggal kalender. Bila saat itu belum ada perbaikan yang terbukti, B22d memakai M-B. Bila syarat masuk M-A terpenuhi sebelum itu, owner masih bisa memilih M-A. Sesudah metode dikunci sebelum Pasang, jawaban Helipod tidak mengubah metode seri itu.

Tiket yang didraf di #204 hanya meminta informasi. Perubahan oleh Helipod memerlukan persetujuan owner tersendiri.

## 6. Pra-registrasi dan perubahan alat

### Pra-registrasi, berlaku untuk metode apa pun

1. Sebelum Pasang, label metode (M-A atau M-B), SHA dokumen metode, SHA validator dan guard, jadwal reboot UTC, dan nilai 360 s, 600 s, 1,0 s serta 0,1 s dicatat dalam bukti B22d dan disetujui tertulis oleh IQA dan owner.
2. Tidak ada perubahan apa pun sesudah baris pertama. Penyimpangan membuat seri tidak sah. Seri itu tidak dinilai ulang dengan aturan lain dan tidak diganti diam-diam.
3. Semua baris disimpan. Tidak ada pemangkasan, penggabungan, retry di luar retry bawaan, resync atau reboot tambahan. Nilai dijalankan sekali.
4. B22b dan B22c tidak dinilai ulang dengan metode baru, termasuk untuk "informasi" sekalipun.
5. AUTO-PASS bukan penerimaan native. Gerbang jam collector tetap harus dibuktikan di VPS sebelum pilot.
6. **Satu seri per keputusan.** FAIL di bawah M-A **tidak** otomatis membuka M-B. FAIL di bawah M-B tidak boleh diulang tanpa keputusan IQA dan owner yang baru. **Semua percobaan dilaporkan**, termasuk yang gagal atau tidak sah.

### Perubahan alat (pengganti butir 12)

Dicatat sebagai **pelaksanaan perubahan gate yang diputuskan owner**, bukan perbaikan teknis. Cakupannya:

- **Validator V1b:** mode M-A/M-B eksplisit, dengan V1b asli sebagai default. Pada M-B ia harus menolak reboot kedua. Sekarang ia menerima ≥ 1 reboot, sedangkan guard hanya dipanggil saat Verifikasi, jadi reboot tak terjadwal sesudahnya bisa lolos.
- **Guard #195:** aturan jendela yang sama.
- **`Transisi-B22d.ps1` (#204, belum merged):** hash guard dipatok di L16 dan RECHECK diuji 0,1 s di L154–162. Tanpa perubahan, alat ini tetap menolak M-B.
- **Checklist V1b dan RUNBOOK_B22D.**
- **Regresi:** tepat 600 s dan satu tick sesudahnya, tepat 0,1 s dan 1,0 s, satu sampel di jendela, sampel terakhir gagal, reboot kedua, dan V1b asli tidak berubah.

Alat B22d yang belum ada (peluncur, skrip reboot dan langkah Pasang/Tugas/Salin/Nilai/Tutup) hanya ditulis dan diuji secara sintetis, tidak dijalankan di VPS. Alat ini, bukan metode, yang kini menahan kesiapan B22d.

## 7. Putusan IQA atas 12 butir `92657ef`

Dicatat dari [disposisi IQA](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7973697275). Bukan pertanyaan baru.

| # | Putusan | Di revisi ini |
|---|---|---|
| 1. Prinsip veto | TERIMA | §4 butir 1 |
| 2. 360 s dari jadwal | TERIMA, dengan koreksi: yang dibatasi stempel `.reboot.log`, bukan Event 12 | §4 butir 2 |
| 3. Cek silang 600 s | TERIMA. Hanya kelangsungan proses, offset tetap dilaporkan | §4 butir 3 |
| 4. M-A jalur utama | TERIMA. Bukti penyedia adalah syarat masuk, bukan bukti keberhasilan | §3 M-A |
| 5. M-0 tidak dijalankan | TERIMA. Alasan dilunakkan (Koreksi 1) | §1, §3 M-0 |
| 6. M-B sah secara metodologis | TERIMA, bersyarat: prospektif, diputuskan owner tertulis sebagai pelonggaran, memakai perbaikan butir 8, 11 dan 12 | §0, §3 M-B, §6 |
| 7. Jangkar T0, panjang 600 s | TERIMA | §3 M-B |
| 8. Tanpa ambang di dalam jendela | **TOLAK.** Diganti plafon 1,0 s dan aturan sampel terakhir | §3 M-B, definisi pengganti |
| 9. Syarat keselamatan | TERIMA. Gerbang terbukti native di VPS sesudah reboot; hasil dicatat "PASS metode M-B" | §3 M-B |
| 10. Tolak M-C, M-D, M-E | TERIMA. Alasan M-C soal 480 dikoreksi (Koreksi 2) | §3 M-C |
| 11. Pra-registrasi §6 | **TOLAK.** Ditambah aturan satu seri per keputusan | §6 butir 6 |
| 12. Cakupan feature freeze | **TOLAK.** Diganti cakupan perubahan alat sebagai pelaksanaan perubahan gate yang diputuskan owner | §6 perubahan alat |

**Koreksi fakta yang diterapkan.** (1) "Pasti" dan "hampir pasti gagal" di §1 diganti "berisiko tinggi gagal bila selisih awal dikoreksi bertahap", dengan data B22 dan B22b. (2) Angka 480 s sudah ada sejak 20 Des (`a4380e0`), bukan muncul sesudah B22c.
