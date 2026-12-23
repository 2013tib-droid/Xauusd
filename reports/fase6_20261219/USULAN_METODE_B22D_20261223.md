# B22d · Metode penilaian jam sesudah reboot (O2 jalur B)

**Revisi 2 · 23 Desember 2026 · menunggu IQA mencocokkan teks.** Revisi ini menerapkan [disposisi IQA](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7973697275) (9 terima, 3 tolak) atas versi `92657ef`. Owner sudah menerima M-B versi perbaikan secara tertulis ([keputusan](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984)) dan menetapkan batas menunggu Helipod ([keputusan](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161)). Bila teks di sini berbeda dari disposisi, disposisi yang berlaku. IQA menyatakan teksnya [cocok](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-7987409325) dengan empat penyimpangan kecil, yang sudah diselaraskan di sini. Versi dokumen ini yang diusulkan untuk pra-registrasi, bukan versi `6247530` di #205.

Ini hanya dokumen. Tidak ada operasi VPS, perubahan task, config waktu, reboot, resync atau seri baru. Bukti B22b dan B22c tidak disentuh. Metode apa pun yang diputuskan **tidak berlaku surut ke B22c**. Hasil B22c tetap V1b AUTO-FAIL permanen ([disposisi IQA](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7969942370), [Tutup](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7973215411)). B22d, S15, V0a, L8 dan pilot tetap HOLD. Feature freeze berlaku.

Jalur A adalah tiket ke Helipod soal jam awal guest KVM. Repo hanya memuat [drafnya](TIKET_HELIPOD_JAM_KVM_DRAF.md). Tanggal pengiriman dan jawabannya dikonfirmasi owner sebelum metode dikunci. Dokumen ini adalah jalur B dari keputusan owner O2 (22 Des). Ia tidak mengulang diagnosis dan alat di [#204](https://github.com/2013tib-droid/Xauusd/pull/204) (`5d2230c`), dan hanya menjawab empat butir yang masih terbuka di [ringkasan review #204](https://github.com/2013tib-droid/Xauusd/pull/204#issuecomment-7935423221).

## 1. Masalah

1. **V1b sebagaimana tertulis** ([checklist](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md)): seri ≥ 24 jam, *setiap* sampel tersinkron dengan offset terukur dan |offset| < 0,1 s, minimal satu reboot, dan setiap gap antarsampel > 0 dan ≤ 600 s termasuk melintasi reboot. Aturan gap 600 s masuk pada 17 Des (`6e33e47`), **sebelum** B22b dan B22c.
2. **B22c, 21 Des.** T0 (sampel terakhir sebelum reboot) jatuh pada 11:31:02.8989017Z. Sampel pertama sesudah boot (T0 + 137,8 s) mencatat +0,978997 s. Dua peer independen juga melihat sekitar +0,978 s sebelum W32Time menerima sumber, dan sekitar 5 menit kemudian offset −0,0637 s. Jam guest sudah meleset sekitar 1 s sebelum disiplin dimulai ([#204 PEMULIHAN §1](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)).
3. **Batas fisik.** Koreksi bertahap W32Time paling cepat 0,5 s/s, dan penyesuaian 262 pertama baru terjadi sesudah sampel itu. Bila selisih awal sekitar 1 s dikoreksi bertahap, sampel yang diambil segera setelah sync berada di atas 0,1 s, apa pun parameter guest-nya. Sampel itu lolos bila selisih awalnya kecil (urusan penyedia), bila sampelnya datang lebih lambat, atau bila W32Time mengoreksi langsung (*step*).
4. **Tiga reboot yang ada tidak seragam.** B22 (19 Des) mencatat −0,028848 s pada T0 + 415,8 s. B22b mencatat 0,007783 s dan gagal karena `synced=False`, dengan pergeseran boot sekitar 1,27 s yang konsisten dengan koreksi langsung. Hanya B22c yang gagal karena offset.

**Akibatnya,** B22d dengan V1b sebagaimana tertulis dan tanpa perubahan di sisi penyedia berisiko tinggi gagal lagi bila selisih awal dikoreksi bertahap. Biayanya sekitar 30 jam tanpa informasi keputusan baru.

## 2. Inkonsistensi ukur pada V1b sekarang

V1b sudah mengizinkan seri **tanpa sampel sama sekali** sampai 600 s sesudah T0. Seandainya sampel pertama pascaboot jatuh pada T0 + 590 s, transien awal tidak akan pernah teramati. B22c gagal karena peluncur kebetulan sudah siap mencatat pada T0 + 138 s. Artinya, lulus atau gagalnya V1b sekarang ikut ditentukan oleh **kapan peluncur siap**, bukan hanya oleh keadaan jam. Variasi itu bukan sifat jam. B22 mendukung hal ini: sampel pertamanya baru datang pada T0 + 415,8 s dan lolos ambang.

Desain operasionalnya juga mengandaikan ada masa pemulihan. Sesudah boot, [`Start-QuantLabCollector.ps1`](../../deployment/vps/scripts/Start-QuantLabCollector.ps1) (L115) menolak start sampai jam tersinkron dan |offset| ≤ `TargetOffsetS`. Ia menunggu paling lama `ClockWaitMinutes` (60), lalu gagal dengan `CLOCK_NOT_READY` (CLK-BOOT-01: tunggu sinkron, bukan resync paksa). Gerbang ini baru terbukti di kode dan tes, belum di VPS (S15 HOLD). Selama aplikasi berjalan, Health hanya memberi WARN bila offset melampaui batas, tanpa menghentikan apa pun.

Inkonsistensi ini **tidak membenarkan** pelonggaran diam-diam. Ia hanya menunjukkan bahwa pertanyaan metodenya sah dan harus diputuskan secara terbuka.

## 3. Pilihan metode

| | Metode | Ambang 0,1 s | Bergantung Helipod | Sifat | Saran |
|---|---|---|---|---|---|
| **M-A** | V1b tidak berubah, jam awal guest diperbaiki penyedia | tetap untuk semua sampel | ya | perbaikan teknis | **jalur utama** |
| **M-B** | Jendela pemulihan tetap (T0, T0 + 600 s], memakai toleransi gap yang sudah ada | tetap di luar jendela dan pada sampel terakhir di jendela | tidak | **definisi ulang penerimaan, keputusan owner** | cadangan, **diterima owner** dengan plafon 1,0 s |
| M-C | Jadwal sampel formal tetap (mis. T0 + 480 s) | sampel sebelumnya tidak dinilai | tidak | pelonggaran | tolak |
| M-D | Peluncur menunggu offset < 0,1 s sebelum mencatat | — | tidak | seleksi berdasarkan hasil | tolak |
| M-E | Mengubah ambang, `MaxAllowedPhaseOffset`, memaksa step atau resync | dilonggarkan | tidak | pelonggaran atau merusak kronologi | tolak |
| M-0 | Jalankan B22d sekarang dengan V1b lama tanpa perubahan penyedia | tetap | tidak | sah, tetapi berisiko tinggi gagal | jangan dijalankan |

### M-A · V1b tidak berubah, jam awal guest diperbaiki penyedia

- **Dasar.** Ini menghilangkan penyebab fisik di §1 butir 3. Seluruh kriteria tetap, termasuk sampel pertama pascaboot.
- **Risiko.** Penyedia bisa saja tidak sanggup atau tidak memberi jadwal. Perubahan node atau image juga dapat membatalkan kesetaraan host, sehingga perlu kualifikasi ulang. Satu reboot yang kebetulan baik pun tidak membuktikan perbaikan.
- **Kriteria sebelum data.** V1b dan guard #195 apa adanya. Sebelum Pasang harus ada bukti tertulis dari penyedia tentang apa yang diubah, beserta penilaian kesetaraan host. Bukti itu syarat masuk, bukan bukti bahwa perbaikannya berhasil. Satu seri, satu reboot terjadwal, semua sampel dinilai.
- **Pelonggaran?** Tidak. Tidak ada kriteria yang berubah.

### M-B · Jendela pemulihan tetap yang dijangkarkan ke T0

**Definisi (pengganti dari IQA, berlaku menggantikan versi `92657ef`).**

> Jendela adalah (T0, T0 + 600 s] menurut `utc` sampel. T0 adalah sampel terakhir sebelum satu-satunya reboot.
> 1. Setiap sampel di jendela wajib tersinkron, bersumber peer sah, terukur, berhingga dan **|offset| < 1,0 s**. Batas ini juga berlaku untuk nilai RECHECK dan RETRY_OFFSET.
> 2. **Sampel terakhir di dalam jendela wajib |offset| < min(0,1; `TargetOffsetS`)**. Bila hanya ada satu sampel, sampel itulah yang diuji.
> 3. Setiap sampel sebelum dan sesudah jendela wajib |offset| < min(0,1; `TargetOffsetS`).
> 4. Tepat satu pergantian boot di seluruh seri. Syarat V1b lain tetap, termasuk gap (0,600].

- **Yang dilonggarkan.** Hanya sampel jendela sebelum sampel terakhir, dari < 0,1 s menjadi < 1,0 s. Aturan 2 memilih sampel menurut waktu, bukan nilai. Jendela tidak diperpanjang dari waktu boot atau sync.
- **Cacat versi `92657ef`.** Versi itu tidak memberi plafon di jendela dan tidak menguji sampel terakhirnya. Karena gap boleh sampai 600 s, sampel pertama yang diuji bisa jatuh hampir di T0 + 1.200 s (sekitar T0 + 738 s dengan irama B22c). Jadi klaim "tidak memberi waktu lebih dari V1b" tidak benar dan dicabut.
- **Pengaruh B22c, dinyatakan terbuka.** Metode ini ditulis **sesudah** hasil B22c diketahui, termasuk bahwa jam pulih ke −0,0637 s sekitar 5 menit sesudah baris 23.
  - Angka 600 s sudah ada sejak 17 Des (`6e33e47`, #137), tetapi sebagai toleransi satu sampel terlambat. Pemakaiannya sebagai tenggat pemulihan offset dipilih sesudah melihat data.
  - Plafon 1,0 s adalah nilai baku `MaxAllowedPhaseOffset` untuk host standalone. Plafon ini tidak buta data: baris 23 B22c (0,978997 s) lolos dengan selisih tipis.
  - M-B akan membebaskan satu-satunya pelanggaran offset B22c yang dilaporkan. B22c **tetap** V1b AUTO-FAIL dan tidak dinilai ulang.
  - Bias ini tidak membatalkan M-B karena aturannya dibekukan sebelum data B22d, tetapi M-B tidak boleh disebut bebas dari pengaruh B22c.
- **Plafon tetap.** 1,0 s berlaku apa pun nilai efektif `MaxAllowedPhaseOffset` host, dan tidak dinaikkan bila B22d gagal tipis.
- **Risiko yang diterima owner.** Galat jam sampai < 1,0 s dalam 600 s sesudah reboot, selain pada sampel terakhir di jendela. Ini hanya aman bila tidak ada yang beroperasi sebelum gerbang jam terbuka. Gerbang itu harus terbukti native di VPS sesudah reboot sebelum pilot. Simulasi tidak cukup.
- **Label hasil.** "PASS metode M-B", **bukan** PASS V1b. Validator menulisnya sebagai baris `V1b-MB`. [Penilai L8](../../tools/owner/nilai_bukti_l8.py) mensyaratkan baris `V1b`, jadi paket M-B **belum** memenuhi syarat masuknya. Apakah PASS M-B cukup untuk membuka L8 perlu keputusan IQA dan owner tersendiri.
- **Kapan bisa dinilai.** Sampel terakhir di jendela baru pasti setelah ada sampel sesudah T0 + 600 s. Sebelum itu alat menolak dengan `JENDELA_BELUM_TERTUTUP`.
- **Pelonggaran? Ya, terhadap teks V1b.** Ini penerimaan risiko oleh owner, **bukan perbaikan teknis**, dan tidak boleh dicatat sebagai perbaikan teknis.

### M-C · Jadwal sampel formal tetap (kandidat F)

- **Dasar.** Waktu sampel ditetapkan sebelum reboot, jadi tidak bergantung pada hasil.
- **Masalahnya.** Sampel yang sudah terukur sebelum jadwal dikeluarkan dari penilaian. Jadi M-C lebih lemah daripada M-B, yang tetap mencatat dan melaporkan semua sampel. Angka 480 s sendiri sudah ada sejak 20 Des sebagai target peluncuran (`a4380e0`), jadi penolakan ini tidak bertumpu pada dugaan penyetelan.
- **Pelonggaran?** Ya, dan lebih besar daripada M-B. Tetap sebagai penanda diagnostik saja.

### M-D · Peluncur menunggu offset di bawah ambang

Peluncur baru mencatat sampel pertama setelah offset < 0,1 s, sehingga nilai yang gagal tidak pernah masuk CSV. Itu **seleksi berdasarkan hasil**, dan IQA sudah menahannya ([RUNBOOK_B22D](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/RUNBOOK_B22D.md)). Ditolak.

### M-E · Mengubah ambang atau disiplin jam

Contohnya ambang 1 s, mengubah `MaxAllowedPhaseOffset`, memaksa step atau resync. Ambang yang lebih besar adalah pelonggaran terang-terangan, dan hanya owner yang bisa memutuskannya sebagai penerimaan risiko. Step dan resync merusak urutan UTC dan dilarang owner. Ditolak, dan tidak disarankan.

### M-0 · Jalankan sekarang tanpa perubahan

Metode ini sah, tetapi menurut §1 berisiko tinggi gagal. Data replikasi selisih awal pun tidak memerlukan seri baru, karena event historis bisa dibaca ([#204 PEMULIHAN §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)). Jangan dijalankan.

**Jalur yang berlaku.** M-A jalur utama, M-B cadangan. Pilihannya menurut tabel di §5. M-A dan M-B tidak digabung dalam satu seri.

## 4. Butir terbuka dari review #204

| Butir | Usulan | Dasar | Risiko | Kriteria sebelum data | Pengaruh pada 0,1 s |
|---|---|---|---|---|---|
| 1. Batas otomatis vs manual | Daftar manual di [B22D_BLOCKER §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/B22D_BLOCKER_20261222.md) diterima dengan **prinsip veto**: pemeriksaan manual hanya bisa menggagalkan, tidak pernah meluluskan. Semua yang menentukan PASS dihitung otomatis dari salinan berhash, termasuk klasifikasi jendela M-B dari T0. | Penilaian manual tidak boleh memasukkan pilihan berdasarkan hasil. | Manual yang terlewat tidak bisa menghasilkan PASS palsu, hanya membuat bukti tidak lengkap. | Daftar manual dibekukan, dan setiap butirnya punya bukti yang dicatat sebelum hasil dipakai. | Tidak ada. |
| 2. Batas 360 s dari jadwal reboot | Diterima: stempel `.reboot.log` harus ≤ jadwal + 360 s (inklusif). Event 12 terjadi sesudah shutdown dan boot, jadi tidak ikut dibatasi 360 s. | Ini kepatuhan prosedur, yaitu reboot terjadi seperti dijadwalkan, bukan akurasi jam. Jadwal ditetapkan sebelum data, sedangkan waktu mulai skrip tidak tercatat. Menghitung dari jadwal lebih ketat, karena setiap keterlambatan ikut terhitung. | FAIL palsu bila shutdown tertunda, misalnya oleh update. Risiko ini fail-closed, dan pemeriksaan P7 atas pending reboot sudah ada. | 360 s dan jadwal UTC dibekukan sebelum Pasang dan tidak diubah sesudahnya. | Tidak ada. Gap ≤ 600 s dan ambang tetap. |
| 3. Cek silang tertinggal > 600 s | Diterima sebagai FAIL integritas. Batas ini hanya memeriksa kelangsungan proses. Offset cek silang tidak dinilai, tetapi tetap dilaporkan. | Cek silang ke server independen bersifat diagnostik. Batas ini hanya memastikan proses kedua hidup: dua kali intervalnya (300 s), sama dengan gap V1b. | FAIL palsu bila stripchart ke dua server tertahan timeout. Risiko ini fail-closed. | Baris cek silang terakhir ≥ baris utama terakhir − 600 s, dengan kedua server ada sebelum dan sesudah boot. | Tidak ada. Pada M-B, nilainya di dalam jendela menjadi pembanding independen bahwa selisih awal adalah keadaan jam, bukan artefak ukur. |
| 4. Jam awal guest sesudah reboot | Lihat §3: M-A utama, M-B cadangan yang sudah diterima owner, M-C/M-D/M-E/M-0 ditolak. | §1 dan §2. | §3. | §3 dan §6. | M-A tidak melonggarkan. M-B melonggarkan terhadap teks dan dinyatakan terbuka sebagai keputusan owner. |

## 5. Pilihan jalur menurut jawaban Helipod

| Jawaban Helipod | Jalur |
|---|---|
| Perbaikan dengan bukti tertulis, node dan image sama | **M-A**, sesudah inventaris ulang host |
| Perbaikan dengan pindah node atau ganti image | Kualifikasi ulang host dulu. B22d belum bisa langsung mulai |
| Menolak, tidak tahu, hanya penjelasan, atau tanpa bukti | **M-B** |
| Tidak menjawab sampai batas owner | **M-B** |

**Batas menunggu** ([keputusan owner](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161)): saat review IQA atas alat M-B selesai, tanpa tanggal kalender. Bila syarat masuk M-A terpenuhi sebelum itu, owner masih bisa memilih M-A. Sesudah metode dikunci sebelum Pasang, jawaban Helipod tidak mengubah metode seri itu. Perubahan oleh Helipod memerlukan persetujuan owner tersendiri.

## 6. Pra-registrasi, berlaku untuk metode apa pun

1. Sebelum Pasang, label metode (M-A atau M-B), SHA dokumen metode, SHA commit alat (`AlatSha`, yang mengikat validator, guard dan semua skrip operasi), jadwal reboot UTC, dan nilai 360 s, 600 s serta 0,1 s dicatat dalam satu berkas pra-registrasi ([contoh](pra-registrasi-b22d.example.psd1)) yang hash-nya disetujui tertulis oleh IQA dan owner. Plafon 1,0 s ikut dicatat. [`Seri-B22d.ps1`](Seri-B22d.ps1) menolak berjalan bila hash atau isinya berbeda.
2. Tidak ada perubahan apa pun sesudah baris pertama. Penyimpangan membuat seri tidak sah. Seri itu tidak dinilai ulang dengan aturan lain dan tidak diganti diam-diam.
   - **Satu seri per keputusan.** FAIL di bawah M-A **tidak** otomatis membuka M-B. FAIL di bawah M-B tidak boleh diulang tanpa keputusan IQA dan owner yang baru.
   - Semua percobaan dilaporkan, termasuk yang dibatalkan atau gagal di tengah jalan.
3. Semua baris disimpan. Tidak ada pemangkasan, penggabungan, retry di luar retry bawaan, resync atau reboot tambahan. Nilai dijalankan sekali.
4. B22b dan B22c tidak dinilai ulang dengan metode baru, termasuk untuk "informasi" sekalipun.
5. AUTO-PASS bukan penerimaan native. Gerbang jam collector tetap harus dibuktikan di VPS sebelum pilot.

## 7. Putusan IQA dan penerapannya

| # | Butir | Putusan | Penerapan di revisi ini |
|---|---|---|---|
| 1 | Prinsip veto | Terima | §4. Pernyataan owner tanpa resync manual tetap wajib untuk penerimaan akhir |
| 2 | 360 s dari jadwal | Terima, dikoreksi | §4, hanya stempel `.reboot.log` |
| 3 | Cek silang 600 s | Terima | §4 |
| 4 | M-A jalur utama | Terima | §3 dan §5 |
| 5 | M-0 tidak dijalankan | Terima, alasan dikoreksi | §1 dan §3 |
| 6 | M-B sah secara metodologis | Terima bersyarat | Definisi pengganti di §3, [diterima owner](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984) |
| 7 | Jangkar T0 dan 600 s | Terima | §3 |
| 8 | Tanpa ambang di jendela | **Tolak** | Plafon 1,0 s dan aturan sampel terakhir, §3 |
| 9 | Syarat keselamatan | Terima | §3, gerbang jam wajib terbukti native. Label "PASS metode M-B" |
| 10 | Tolak M-C, M-D, M-E | Terima, alasan M-C dikoreksi | §3 |
| 11 | Pra-registrasi | **Tolak** | Satu seri per keputusan, §6 butir 2 |
| 12 | Cakupan feature freeze | **Tolak** | §8 |

## 8. Perubahan alat

Dicatat sebagai **pelaksanaan perubahan gate yang diputuskan owner**, bukan perbaikan teknis.

| Alat | Perubahan |
|---|---|
| [`Test-QuantLabVpsAcceptance.ps1`](../../deployment/vps/scripts/Test-QuantLabVpsAcceptance.ps1) | `-Metode M-A` (default, V1b asli) atau `M-B`. M-B menolak reboot kedua dan melaporkan semua nilai di jendela |
| [`Assert-B22RebootSeries.ps1`](Assert-B22RebootSeries.ps1) (guard #195) | Aturan jendela yang sama, default tetap V1b asli |
| [`Transisi-B22d.ps1`](Transisi-B22d.ps1) | `-Metode`, plafon untuk RECHECK dan RETRY_OFFSET pada M-B, pin hash guard baru |
| [`Lanjut-SeriJam-B22d.ps1`](Lanjut-SeriJam-B22d.ps1), [`Reboot-B22d.ps1`](Reboot-B22d.ps1), [`Seri-B22d.ps1`](Seri-B22d.ps1) | Baru: peluncur, reboot tunggal, dan langkah Pasang, Tugas, Verifikasi, Salin, Nilai, Tutup |
| [Checklist V1b](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md), [RUNBOOK_B22D](RUNBOOK_B22D.md) | Mode dan prosedur |

Semua alat ini baru diuji secara sintetis. Pemakaiannya memerlukan review IQA, merge dan izin operasi terpisah.
