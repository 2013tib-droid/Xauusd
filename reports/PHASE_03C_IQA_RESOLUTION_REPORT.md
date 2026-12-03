# Phase 03C-IQA — Resolution report

Defect di bawah direproduksi dengan assertion sintetis sebelum patch. Reproduksi awal mencakup 35 kasus dengan 26 kegagalan. Beberapa kasus menguji domain berbeda dari defect yang sama. [Log original](phase_03c_iqa/reproduction-original.log).

| ID | Confirmed defect atau kekurangan pelaporan | Resolusi terverifikasi |
|---|---|---|
| IQA-01 | Angka sintetis yang lolos batas keluar sebagai `QUALIFIED`. Payload dapat membawa SHA, lineage, dan flag qualification buatan tanpa bukti. | Evaluator hanya menerbitkan `THRESHOLDS MET` atau `THRESHOLDS NOT MET`. Field eksternal tidak memberi otoritas. Verdict formal terpisah dan selalu tertutup pada fase ini. |
| IQA-02 | DSR di luar [0,1], drawdown negatif, count pecahan, dan boolean berpotensi meloloskan threshold. Threshold non-finite dan threshold di luar domain perlu ditolak. | Domain dievaluasi per metrik. Count non-negatif harus integer. PF positif tak terbatas dapat direpresentasikan untuk hasil all-win. Nilai observed drawdown di atas 100% tetap dapat merepresentasikan equity negatif dan gagal terhadap batas default. |
| IQA-03 | Arbitrary Fold atau config tanggal yang memindahkan awal holdout memperlebar rentang pemrosesan adapter in-memory. | Awal holdout terikat 2025-01-01 UTC. Kedua jalur konsumsi memeriksa kesetaraan dengan salah satu dari delapan fold default sebelum iterasi. Tidak ada loader holdout yang dijalankan. |
| IQA-04 | M1 menerima quote pembuka kedua yang menggunakan native sequence berbeda dan dapat langsung menutup transaksi berdasarkan quote konflik. Non-grid opening quote memajukan clock sebelum error. Native sequence NaN dapat masuk ke ordering key. | Validasi grid, uniqueness M1 dan sequence dilakukan sebelum mutasi. Tick yang sah pada timestamp sama masih dibedakan dengan sequence. |
| IQA-05 | Pembatalan float pada equity 0.03 + (-0.02) menolak planned risk tepat 0.000025. Boolean diterima sebagai komponen mark. | Aritmetika cap dan loss anchor memakai rasional eksak dari nilai desimal input. Mark invalid ditolak sebelum state berubah. |
| IQA-06 | Risk denominator invalid, PnL tak hingga, biaya tak rekonsiliasi, timestamp terbalik, MAE positif, dan rekaman duplikat dapat lolos atau menghasilkan exception yang tidak sesuai. Return daily bisa overflow. | Validasi trade, timestamp, biaya, identitas, dan hasil finite. Replay menyimpan ID trade per akun. Identitas record yang sama dipakai untuk mendeteksi duplikat pada input lama tanpa ID. Data lama dengan dua record identik memerlukan ID eksplisit agar dapat dibedakan. |
| IQA-07 | DSR mencampur trial Sharpe tahunan dengan Sharpe per observasi jika caller memasukkan skala berbeda. PBO bisa meranking jumlah blok infinity dan menghasilkan angka semu. | Basis annualisasi eksplisit, konversi ke unit per observasi, dan `NOT COMPUTABLE` bila basis hilang. PBO menolak jumlah partisi yang overflow. |
| IQA-08 | Fixed-fill cost stress dengan commission yang hilang bisa menghasilkan TypeError. Keluaran registry belum menamai model stress. | Semua komponen wajib finite. Nilai yang hilang menghasilkan `NOT COMPUTABLE`. Registry mencantumkan `FIXED_FILL_SENSITIVITY`. |
| IQA-09 | Registry original hanya menyimpan daily drawdown. Definisi daily sudah tertulis dengan benar. | Registry menamai scope `DAILY_UTC`, menambah observed intraday berbasis event, dan mempertahankan field sebelumnya. Contoh oracle memberi 0% daily dan 40% observed intraday. |

## Dugaan yang tidak terkonfirmasi

- Dua tick dengan timestamp sama sah jika sequence naik. Native sequence yang berulang atau mundur ditolak. Timestamp sendiri tidak cukup untuk menentukan tick duplikat.
- Quote tepat 60 detik sudah berada di luar window pada original. Pengujian 59.999999, 60, dan 60.000001 detik mengonfirmasi batas eksklusif.
- Besarnya M1 excursion bisa mencakup ekstrem sesudah exit laten. Keluaran diberi label `M1_BOUNDS` sesuai spesifikasi. Tick berhenti mengakumulasi excursion setelah posisi ditutup.
- Frozen fill untuk limit target dan pencatatan ekstrem tick pemicu adalah bagian dari model yang didokumentasikan. Oracle terpisah menggunakan limit untuk PnL dan quote pemicu untuk excursion.
- Aggregate reservation dengan cap satu posisi tidak dapat melampaui satu risk ticket lewat order kedua. Pengujian denominator, pending reservation dan cap tetap relevan meskipun scale-in selalu ditolak.
- Kandidat original tidak memiliki loader historis atau ekspor trade holdout. Reproduksi arbitrary fold hanya memakai iterator sintetis yang melempar exception.
- Perbandingan entry, exit, alasan, fallback, trade metrics lama dan biaya 210 row original/revisi identik setelah mempertimbangkan SHA dan field baru. Tidak ditemukan perubahan hasil standalone melalui portfolio.

## Sisa pembatas freeze

Walk-forward masih berupa adapter callback. Pemanggilan ganda dengan callback yang sengaja memakai ulang state memberi skor 1 lalu 2. Callback training juga dapat memilih ID `external` yang tidak berasal dari registry. Fresh test account, binding ke kandidat terdaftar, dan isolasi callback dari state eksternal belum dapat disertifikasi. Perbaikan membutuhkan runner terintegrasi dengan lifecycle akun dan registry yang eksplisit. [Batasan](PHASE_03C_IQA_LIMITATIONS.md).
