# B22d · Usulan metode penilaian jam sesudah reboot (O2 jalur B)

**Usulan untuk diputuskan IQA sebelum ada data baru · draft · 23 Desember 2026.** Ini hanya dokumen. Tidak ada operasi VPS, perubahan task, config waktu, reboot, resync atau seri baru. Bukti B22b dan B22c tidak disentuh. Metode apa pun yang diputuskan **tidak berlaku surut ke B22c**. Hasil B22c tetap V1b AUTO-FAIL permanen ([disposisi IQA](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7969942370), [Tutup](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7973215411)). B22d, S15, V0a, L8 dan pilot tetap HOLD. Feature freeze berlaku.

Jalur A (tiket ke Helipod soal jam awal guest KVM) sudah dikirim owner. Dokumen ini adalah jalur B dari keputusan owner O2 (22 Des). Ia tidak mengulang diagnosis dan alat di [#204](https://github.com/2013tib-droid/Xauusd/pull/204) (`5d2230c`), dan hanya menjawab empat butir yang masih terbuka di [ringkasan review #204](https://github.com/2013tib-droid/Xauusd/pull/204#issuecomment-7935423221).

## 1. Masalah

1. **V1b sebagaimana tertulis** ([checklist](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md)): seri ≥ 24 jam, *setiap* sampel tersinkron dengan offset terukur dan |offset| < 0,1 s, minimal satu reboot, dan setiap gap antarsampel > 0 dan ≤ 600 s termasuk melintasi reboot. Aturan gap 600 s masuk pada 17 Des (`6e33e47`), **sebelum** B22b dan B22c.
2. **B22c, 21 Des.** T0 (sampel terakhir sebelum reboot) jatuh pada 11:31:02.8989017Z. Sampel pertama sesudah boot (T0 + 137,8 s) mencatat +0,978997 s. Dua peer independen juga melihat sekitar +0,978 s sebelum W32Time menerima sumber, dan sekitar 5 menit kemudian offset −0,0637 s. Jam guest sudah meleset sekitar 1 s sebelum disiplin dimulai ([#204 PEMULIHAN §1](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)).
3. **Batas fisik.** Koreksi bertahap W32Time paling cepat 0,5 s/s, dan penyesuaian 262 pertama baru terjadi sesudah sampel itu. Dengan selisih awal sekitar 1 s, sampel yang diambil segera setelah sync pasti di atas 0,1 s, apa pun parameter guest-nya. Sampel itu hanya bisa lolos bila **selisih awalnya sudah kecil**, dan itu urusan penyedia.

**Akibatnya,** B22d dengan V1b sebagaimana tertulis dan tanpa perubahan di sisi penyedia hampir pasti mengulang kegagalan B22c. Biayanya sekitar 30 jam tanpa informasi keputusan baru.

## 2. Inkonsistensi ukur pada V1b sekarang

V1b sudah mengizinkan seri **tanpa sampel sama sekali** sampai 600 s sesudah T0. Seandainya sampel pertama pascaboot jatuh pada T0 + 590 s, transien awal tidak akan pernah teramati. B22c gagal karena peluncur kebetulan sudah siap mencatat pada T0 + 138 s. Artinya, lulus atau gagalnya V1b sekarang ikut ditentukan oleh **kapan peluncur siap**, bukan hanya oleh keadaan jam. Variasi itu bukan sifat jam.

Desain operasionalnya juga mengandaikan ada masa pemulihan. Sesudah boot, [`Start-QuantLabCollector.ps1`](../../deployment/vps/scripts/Start-QuantLabCollector.ps1) (L115) menolak start sampai jam tersinkron dan |offset| ≤ `TargetOffsetS`. Ia menunggu paling lama `ClockWaitMinutes` (60), lalu gagal dengan `CLOCK_NOT_READY` (CLK-BOOT-01: tunggu sinkron, bukan resync paksa). Gerbang ini baru terbukti di kode dan tes, belum di VPS (S15 HOLD). Selama aplikasi berjalan, Health hanya memberi WARN bila offset melampaui batas, tanpa menghentikan apa pun.

Inkonsistensi ini **tidak membenarkan** pelonggaran diam-diam. Ia hanya menunjukkan bahwa pertanyaan metodenya sah dan harus diputuskan secara terbuka.

## 3. Pilihan metode

| | Metode | Ambang 0,1 s | Bergantung Helipod | Sifat | Saran |
|---|---|---|---|---|---|
| **M-A** | V1b tidak berubah, jam awal guest diperbaiki penyedia | tetap untuk semua sampel | ya | perbaikan teknis | **jalur utama** |
| **M-B** | Jendela pemulihan tetap (T0, T0 + 600 s], memakai toleransi gap yang sudah ada | tetap di luar jendela | tidak | **definisi ulang penerimaan, keputusan owner** | cadangan, siap diputuskan sekarang |
| M-C | Jadwal sampel formal tetap (mis. T0 + 480 s) | sampel sebelumnya tidak dinilai | tidak | pelonggaran | tolak |
| M-D | Peluncur menunggu offset < 0,1 s sebelum mencatat | — | tidak | seleksi berdasarkan hasil | tolak |
| M-E | Mengubah ambang, `MaxAllowedPhaseOffset`, memaksa step atau resync | dilonggarkan | tidak | pelonggaran atau merusak kronologi | tolak |
| M-0 | Jalankan B22d sekarang dengan V1b lama tanpa perubahan penyedia | tetap | tidak | sah, tetapi hasilnya hampir pasti gagal | jangan dijalankan |

### M-A · V1b tidak berubah, jam awal guest diperbaiki penyedia

- **Dasar.** Ini menghilangkan penyebab fisik di §1 butir 3. Seluruh kriteria tetap, termasuk sampel pertama pascaboot.
- **Risiko.** Penyedia bisa saja tidak sanggup atau tidak memberi jadwal. Perubahan node atau image juga dapat membatalkan kesetaraan host, sehingga perlu kualifikasi ulang. Satu reboot yang kebetulan baik pun tidak membuktikan perbaikan.
- **Kriteria sebelum data.** V1b dan guard #195 apa adanya. Sebelum Pasang harus ada bukti tertulis dari penyedia tentang apa yang diubah, beserta penilaian kesetaraan host. Satu seri, satu reboot terjadwal, semua sampel dinilai.
- **Pelonggaran?** Tidak. Tidak ada kriteria yang berubah.

### M-B · Jendela pemulihan tetap yang dijangkarkan ke T0

**Definisi.** T0 adalah stempel UTC sampel terakhir sebelum reboot terjadwal, yang sudah dipakai guard #195. Setiap sampel dengan `utc` ∈ (T0, T0 + 600 s] adalah **sampel pemulihan**. Sampel pemulihan wajib tersinkron, bersumber peer sah, punya offset terukur dan berhingga, serta konsisten dengan Event 12 dan urutan boot. Semua nilainya dicatat dan dilaporkan, tetapi tidak diuji terhadap 0,1 s. **Setiap** sampel dengan `utc` > T0 + 600 s wajib |offset| < min(0,1; `TargetOffsetS`). Semua syarat V1b lain tetap, termasuk gap ≤ 600 s, sehingga sampel sesudah jendela pasti ada. Jendela tidak diperpanjang dari waktu boot atau sync, karena jangkar yang ikut bergeser dengan sync yang terlambat akan bergantung pada hasil. Hanya ada satu jendela, yaitu reboot terjadwal. Reboot lain tetap gagal lewat guard.

- **Dasar.**
  1. Panjang jendela tidak dipilih baru. Ia sama dengan toleransi gap V1b yang ditetapkan 17 Des sebelum ada kegagalan B22, jadi metode ini tidak memberi waktu lebih dari yang sudah diizinkan V1b untuk tidak mengamati jam.
  2. Klasifikasi sampel bergantung hanya pada stempel waktunya, tidak pada nilai offset, sehingga tidak ada pemilihan sampel berdasarkan hasil.
  3. Tidak ada sampel yang dibuang. Semua tetap di CSV dan laporan.
  4. Metode ini menyamakan V1b dengan desain CLK-BOOT-01: sesudah reboot sistem menunggu jam, dan yang diuji adalah apakah jam kembali dan bertahan.
- **Risiko.**
  1. Sampai 600 s sesudah setiap reboot, galat jam hingga sekitar 1 s diterima tanpa kegagalan. Ini hanya aman bila tidak ada yang beroperasi sebelum gerbang jam terbuka. Gerbang itu belum terbukti di VPS, dan Health tidak menghentikan apa pun saat berjalan.
  2. Usulan ini ditulis **sesudah** melihat B22c, jadi ada risiko bias. Mitigasinya: tidak ada parameter yang diturunkan dari data B22c, angka 600 sudah ada sebelumnya, dan B22c tidak dinilai ulang.
  3. Validator V1b dan guard #195 perlu perubahan kecil beserta regresinya, dan itu perlu review terpisah.
  4. Bila selisih awal sesudah reboot lebih besar atau pulihnya lebih lambat, seri tetap gagal. Itu memang dikehendaki.
- **Kriteria sebelum data.** Definisi di atas, T0 dan 600 s dibekukan dalam dokumen yang hash-nya disetujui tertulis oleh IQA dan owner sebelum baris pertama. Validator dan guard yang menerapkannya di-review dan dipatok SHA-nya. Seluruh nilai offset di dalam jendela dilaporkan.
- **Pelonggaran? Ya, terhadap teks V1b.** Metode ini meluluskan lintasan yang ditolak oleh "setiap sampel < 0,1 s", misalnya sampel seperti baris 23 B22c bila jam pulih sebelum T0 + 600 s. Nilai ambangnya tidak diubah, dan di luar jendela tidak ada yang berubah. Karena itu M-B adalah **keputusan owner** untuk mendefinisikan ulang penerimaan menjadi "jam kembali < 0,1 s paling lambat 600 s sesudah sampel terakhir sebelum reboot, lalu bertahan selama sisa seri". **Ini bukan perbaikan teknis** dan tidak boleh dicatat sebagai perbaikan teknis.

### M-C · Jadwal sampel formal tetap (kandidat F)

- **Dasar.** Waktu sampel ditetapkan sebelum reboot, jadi tidak bergantung pada hasil.
- **Masalahnya.** Sampel yang sudah terukur sebelum jadwal dikeluarkan dari penilaian. Jadi M-C lebih lemah daripada M-B, yang tetap mencatat dan melaporkan semua sampel. Angka 480 juga muncul sesudah B22c pulih dalam sekitar 5 menit, sehingga patut dicurigai sebagai hasil penyetelan.
- **Pelonggaran?** Ya, dan lebih besar daripada M-B. Tetap sebagai penanda diagnostik saja.

### M-D · Peluncur menunggu offset di bawah ambang

Peluncur baru mencatat sampel pertama setelah offset < 0,1 s, sehingga nilai yang gagal tidak pernah masuk CSV. Itu **seleksi berdasarkan hasil**, dan IQA sudah menahannya ([RUNBOOK_B22D](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/RUNBOOK_B22D.md)). Ditolak.

### M-E · Mengubah ambang atau disiplin jam

Contohnya ambang 1 s, mengubah `MaxAllowedPhaseOffset`, memaksa step atau resync. Ambang yang lebih besar adalah pelonggaran terang-terangan, dan hanya owner yang bisa memutuskannya sebagai penerimaan risiko. Step dan resync merusak urutan UTC dan dilarang owner. Ditolak, dan tidak disarankan.

### M-0 · Jalankan sekarang tanpa perubahan

Metode ini sah, tetapi menurut §1 hasilnya hampir pasti gagal. Data replikasi selisih awal pun tidak memerlukan seri baru, karena event historis bisa dibaca ([#204 PEMULIHAN §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/PEMULIHAN_JAM_B22D.md)). Jangan dijalankan.

**Saran.** Jadikan M-A jalur utama. Putuskan M-B **sekarang** secara bersyarat, supaya B22d bisa dimulai begitu jawaban Helipod datang. Bila penyedia memperbaiki jam awal, pakai M-A. Bila penyedia menolak, tidak memberi jadwal, atau perbaikannya tidak dapat dibuktikan, owner memilih secara tertulis antara M-B dan menunggu. Jangan menggabungkan M-A dan M-B dalam satu seri tanpa keputusan tertulis yang menyebutkan metode mana yang menilai.

## 4. Butir terbuka dari review #204

| Butir | Usulan | Dasar | Risiko | Kriteria sebelum data | Pengaruh pada 0,1 s |
|---|---|---|---|---|---|
| 1. Batas otomatis vs manual | Daftar manual di [B22D_BLOCKER §3](https://github.com/2013tib-droid/Xauusd/blob/5d2230c84432af8d7384d5969613e8b23db14f7b/reports/fase6_20261219/B22D_BLOCKER_20261222.md) diterima dengan **prinsip veto**: pemeriksaan manual hanya bisa menggagalkan, tidak pernah meluluskan. Semua yang menentukan PASS dihitung otomatis dari salinan berhash, termasuk klasifikasi jendela M-B dari T0. | Penilaian manual tidak boleh memasukkan pilihan berdasarkan hasil. | Manual yang terlewat tidak bisa menghasilkan PASS palsu, hanya membuat bukti tidak lengkap. | Daftar manual dibekukan, dan setiap butirnya punya bukti yang dicatat sebelum hasil dipakai. | Tidak ada. |
| 2. Batas 360 s dari jadwal reboot | Diterima: Event 1074/12 harus ≤ jadwal + 360 s (inklusif). | Ini kepatuhan prosedur, yaitu reboot terjadi seperti dijadwalkan, bukan akurasi jam. Jadwal ditetapkan sebelum data, sedangkan waktu mulai skrip tidak tercatat. Menghitung dari jadwal lebih ketat, karena setiap keterlambatan ikut terhitung. | FAIL palsu bila shutdown tertunda, misalnya oleh update. Risiko ini fail-closed, dan pemeriksaan P7 atas pending reboot sudah ada. | 360 s dan jadwal UTC dibekukan sebelum Pasang dan tidak diubah sesudahnya. | Tidak ada. Gap ≤ 600 s dan ambang tetap. |
| 3. Cek silang tertinggal > 600 s | Diterima sebagai FAIL integritas. Offset cek silang tidak dinilai. | Cek silang ke server independen bersifat diagnostik. Batas ini hanya memastikan proses kedua hidup: dua kali intervalnya (300 s), sama dengan gap V1b. | FAIL palsu bila stripchart ke dua server tertahan timeout. Risiko ini fail-closed. | Baris cek silang terakhir ≥ baris utama terakhir − 600 s, dengan kedua server ada sebelum dan sesudah boot. | Tidak ada. Pada M-B, nilainya di dalam jendela menjadi pembanding independen bahwa selisih awal adalah keadaan jam, bukan artefak ukur. |
| 4. Jam awal guest sesudah reboot | Lihat §3: M-A utama, M-B cadangan sebagai keputusan owner, M-C/M-D/M-E/M-0 ditolak. | §1 dan §2. | §3. | §3 dan §6. | M-A tidak melonggarkan. M-B melonggarkan terhadap teks dan dinyatakan terbuka sebagai keputusan owner. |

## 5. Bisa diputuskan sekarang vs menunggu Helipod

| Sekarang, tanpa data baru | Menunggu jawaban Helipod |
|---|---|
| Butir 1–3 di §4 | Apakah selisih awal guest bisa diperbaiki, kapan, dan buktinya |
| Penolakan M-C, M-D, M-E dan M-0 | Apakah perubahan node atau image memerlukan kualifikasi ulang host (penilaian kesetaraan) |
| M-B diterima atau ditolak secara prinsip, beserta definisi dan syaratnya | Pilihan akhir untuk B22d: M-A atau M-B |
| Aturan pra-registrasi di §6 | Bukti sebelum dan sesudah perbaikan dari penyedia, sebagai syarat masuk M-A |
| Perubahan validator dan guard untuk M-B masuk cakupan perbaikan blocker dalam feature freeze | — |

Kalau M-B diputuskan sekarang dan Helipod tidak menjawab, owner dapat memutuskan B22d di bawah M-B tanpa siklus review metode baru. Izin operasi, SHA alat, dan peluncur serta langkah Pasang/Tugas/Salin/Nilai/Tutup yang belum ada tetap memerlukan izin terpisah.

## 6. Pra-registrasi, berlaku untuk metode apa pun

1. Sebelum Pasang, label metode (M-A atau M-B), SHA dokumen metode, SHA validator dan guard, jadwal reboot UTC, dan nilai 360 s, 600 s serta 0,1 s dicatat dalam bukti B22d dan disetujui tertulis oleh IQA dan owner.
2. Tidak ada perubahan apa pun sesudah baris pertama. Penyimpangan membuat seri tidak sah. Seri itu tidak dinilai ulang dengan aturan lain dan tidak diganti diam-diam.
3. Semua baris disimpan. Tidak ada pemangkasan, penggabungan, retry di luar retry bawaan, resync atau reboot tambahan. Nilai dijalankan sekali.
4. B22b dan B22c tidak dinilai ulang dengan metode baru, termasuk untuk "informasi" sekalipun.
5. AUTO-PASS bukan penerimaan native. Gerbang jam collector tetap harus dibuktikan di VPS sebelum pilot.

## 7. Pertanyaan untuk IQA (terima / tolak)

1. **Prinsip veto.** Pemeriksaan manual hanya bisa menggagalkan, tidak pernah meluluskan, dan daftar manual B22D_BLOCKER §3 cukup.
2. **360 s.** Batas reboot dihitung dari jadwal reboot UTC, inklusif, dan dibekukan sebelum seri.
3. **Cek silang 600 s.** Ketertinggalan > 600 s dari CSV utama adalah FAIL integritas, dan offset cek silang tidak dinilai.
4. **M-A sebagai jalur utama.** V1b dan guard #195 tidak berubah, dengan syarat masuk berupa bukti tertulis perubahan jam awal dari penyedia dan penilaian kesetaraan host.
5. **M-0 tidak dijalankan.** B22d dengan V1b tidak berubah tidak dimulai sebelum ada bukti perubahan dari penyedia.
6. **M-B sah secara metodologis** sebagai definisi ulang penerimaan, bila owner memutuskannya tertulis dan mencatatnya sebagai penerimaan risiko, bukan perbaikan teknis.
7. **Jangkar dan panjang jendela M-B.** Jangkarnya T0 (sampel terakhir sebelum reboot) dengan panjang 600 s, tanpa perpanjangan dari boot atau sync.
8. **Isi jendela M-B.** Di dalam jendela tidak ada ambang offset, hanya syarat tersinkron, terukur dan bersumber sah. Bila ditolak, IQA menetapkan plafonnya sebelum data.
9. **Syarat keselamatan M-B.** M-B hanya boleh dipakai untuk pilot bila gerbang jam collector (CLOCK_NOT_READY) terbukti di VPS sebelum pilot.
10. **Penolakan M-C, M-D dan M-E.**
11. **Aturan pra-registrasi §6.**
12. **Cakupan feature freeze.** Perubahan validator V1b dan guard #195 untuk M-B, beserta regresinya, termasuk perbaikan blocker yang dibutuhkan B22d dan memerlukan review terpisah sebelum dipakai.
