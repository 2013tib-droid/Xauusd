# Paket D · 16 Desember 2026

Branch `delivery/20261216-d-research` dari `origin/main` 963f084. Dasar keputusan adalah
[rekonsiliasi 7](https://github.com/2013tib-droid/Xauusd/blob/e475301/reports/native_delivery_20261215/REKONSILIASI_PROGRES_7.md),
[kesiapan 9](https://github.com/2013tib-droid/Xauusd/blob/e475301/reports/native_delivery_20261215/KESIAPAN_PROGRES_9_DATA.md)
dan [kesiapan 10](https://github.com/2013tib-droid/Xauusd/blob/e475301/reports/native_delivery_20261215/KESIAPAN_PROGRES_10_VALIDASI.md).
Pekerjaan ini tidak bergantung pada L8/B22 dan tidak mengubah status keduanya.

## Keputusan delivery

| Bagian | Siap digunakan | Batas |
|---|---|---|
| 7 · WIN-PIN-01 | Perbaikan checkout dan uji regresi dua OS | Review perubahan sebelum merge. Checkout lama perlu mengambil ulang tiga berkas dari indeks bersih. |
| 7 dan 9 · HIST-EXP-01 | Tahap Dev MT5, pemeriksaan sebelum SDK dan sebelum CSV, manifest serta resume | Hanya persiapan. Review independen, mandat tertulis dan bukti sumber masih diperlukan. |
| 8 | Tidak ada perubahan pilot | Tidak dijalankan. |
| 9 · R0 | Normalisasi bid M1 ke M5 dan M15 serta pembandingan dengan M15 referensi pada fixture | 0/16 VERIFIED. Alat kesiapan menghitung 15 gate Phase 04 karena L5 terpisah. |
| 10 · R1–R4 | Pemeriksaan prasyarat, masukan, seleksi beku dan gladi sintetis R2–R3 | 0/11 sel READY. Eksekusi historis dan R4 terkunci. |

### WIN-PIN-01

Aturan `-text` hanya untuk phase_03b.v1.json, phase_03c.v2.json dan research_execution_matrix.json
di configs. Tes membandingkan checkout Git dengan autocrlf true/false terhadap blob indeks dan
SHA-256 byte mentah. Pin dan ambang protokol tidak berubah. SHA matriks bawaan
`90a3d7809e4a968953a21ff3478c6f8e19baa71c6f78804dfff7aa82d95381a5`
mengikat jadwal gate. Berkas alternatif tidak boleh menghapus prasyarat, mengganti pin atau
memindahkan sel antarjendela. Mandat R4 harus cocok dengan hash seleksi R2 yang selesai
pada matriks yang sama. Gerbang kode holdout tetap tertutup.

### HIST-EXP-01

- Launcher akuisisi XM dan eksportir MT5 mendukung Dev untuk seluruh interval
  `[2020-01-01T00:00:00Z, 2023-01-01T00:00:00Z)` saja. Probe/Pilot terbatas
  pada dua tanggal development. Perencanaan Full campuran ditolak meski token lama diberikan.
- Persetujuan teknis Dev memakai `ACQUIRE-DEV-2020-01-TO-2022-12` serta MandateId,
  RetentionRef, SourceZone dan Evidence. Referensi diinput operator. Keaslian dan masa
  berlaku keputusan tertulis harus diperiksa owner dan reviewer sebelum akuisisi.
  Token sendiri tidak memberikan izin. Hanya akun demo sesuai identitas yang diikat.
- Bukti jam sumber dan offset permintaan harus mencakup setiap chunk yang akan dibaca.
  Penutupan bertanggal tidak memanggil SDK. Batas akhir inklusif SDK dimundurkan satu
  detik. Seluruh batch diperiksa dalam UTC sebelum penulisan. Pelanggaran menggagalkan
  batch tanpa CSV, termasuk .part. Checkpoint sah sebelumnya dipertahankan.
- plan.json mengikat provenance, SHA alat, bukti, tujuan dan identitas. Checkpoint
  mengikat setiap snapshot. acquisition_summary.json memuat SHA rencana, jenis,
  rentang, waktu ekspor, nama file, ukuran, hash, jumlah dan stempel UTC pertama/terakhir.
  M1 membawa harga chart dan tick membawa bid/ask. Status qualified tetap false.
  Resume menolak mandat, bukti atau rencana yang berubah.

### Normalisasi dan simulasi

`xauusd.riset.normalisasi.normalisasi_dev(m1, mulai, akhir, m15=...)` menerima Bar UTC
yang sudah dipetakan secara terpisah dengan zona sumber masing-masing. Fungsi memakai
periksa_m1 dan agregasi yang ada. Keluaran memuat BarAgregat M5/M15, hash kanonik,
jumlah LENGKAP/PARSIAL/TERPOTONG, gap dan selisih OHLC terhadap referensi M15
untuk bucket lengkap. Tanpa referensi, pembandingan tetap PENDING. Bar bid saja tidak
menjadi masukan eksekusi. Adaptor menolak ask hilang, flag tick bermasalah, urutan negatif
dan spread yang bertentangan dengan bid/ask.

[Bukti native 14 Desember](XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md)
tidak menemukan GOLDmicro pada akun demo owner. Profil xm_micro_goldmicro.template.json
memisahkan observasi ini dari asumsi ilustratif. Kontrak, min lot, step, max lot, leverage,
margin, stop-out, spread, komisi, swap kedua arah dan slippage GOLDmicro tetap UNKNOWN.
Loader menolak nilai kosong, duplikasi kunci dan swap yang tidak dicantumkan.
Angka GOLD Standard tidak dipindahkan ke Micro.

Gladi menggunakan ILLUSTRATIVE_SPEC yang tidak qualified. Asumsi sintetis mencakup
100 oz/lot, min dan step 0,01 lot, leverage 500, stop-out 20%, slippage 0,05 USD/oz,
komisi dan pembiayaan nol. Spread mengikuti fixture. Tangga modal USD 100, 250, 500,
1.000 dan 2.000, enam risiko × dua kebijakan serta baseline dan lima stress tetap.
Pada USD 100, empat arm per timeframe melewatkan seluruh 12 peluang karena MIN_LOT.
Tidak ada pembulatan paksa ke atas atau kesimpulan kelayakan.

## Verifikasi sintetis

- Linux Python 3.12 pada 9a6d062 lulus 265 tes. Cakupan meliputi scripts/test_phase_02b_hdr2*.py,
  scripts/windows/test_winprep.py, tests/test_smallcap*.py, tests/test_riset*.py,
  tests/test_delivery_d.py dan tests/test_kualifikasi_bar.py.

- [CI Windows dan Ubuntu](https://github.com/2013tib-droid/Xauusd/actions/runs/49705604866)
  pada dfbf87c lulus 163 tes per OS. [Regresi lanjutan 9a6d062](https://github.com/2013tib-droid/Xauusd/actions/runs/49705886354)
  lulus 164 tes per OS termasuk pengujian manifest dan perubahan mandat.
- `python -m xauusd.riset sintetis --jalur 200 --reps 2 --out <direktori-baru>`
  dijalankan dua kali. Kedua timeframe menghasilkan masing-masing 12 unit × 5 sel R3
  × 12 arm. Bagian timeframe kedua manifest identik. Hash byte 10 laporan cocok.
  SHA unit M5 berawalan 11c10d07fc697b41 dan M15 4b7c2aae8137d129.
- `python -m xauusd.riset matriks` dan `python -m xauusd.kualifikasi kesiapan`
  mengembalikan exit 3 sesuai kondisi BLOCKED. Tidak ada SDK asli, pilot, ekspor data,
  backtest historis, optimasi, akses holdout, pembukaan gate atau trading.

## Keputusan yang masih diperlukan

1. Review independen Dev, persetujuan akuisisi tertulis, hak simpan, cakupan sumber
   tick 2020–2021, dan bukti pemetaan waktu. Owner menentukan D-TZ M15 serta
   penggunaan turunan M1 atau ekspor langsung M5.
2. Kustodian menyelesaikan B2, B3, B18, D-01/D-02, PROV, XSRC dan bukti data
   M5/M15. B19 tetap pada jalur penerimaan terpisah. Holdout tetap tersegel.
3. B17/P5 membutuhkan ekspor spesifikasi GOLDmicro dari akun yang relevan dan bukti
   biaya termasuk komisi, margin efektif serta aturan swap. P1–P4 dan P6 tetap
   mengikuti prasyarat Phase 04. L5 diperlukan untuk diagnostik, B5 untuk validasi.
4. R4 memerlukan hasil R2 dan R3-100 yang sah, seluruh gate data terkait, mandat
   sekali pakai yang terikat ke seleksi beku dan perubahan kode terpisah.

## Integrasi PR #117

[CI low-storage](https://github.com/2013tib-droid/Xauusd/actions/runs/49706208588)
berhenti di langkah Verify pin and protected paths pada sembilan job. Workflow
phase-02b-low-storage.yml mewajibkan kesamaan terhadap 3eb7bd9 untuk eksportir MT5,
launcher XM dan tes terkait. Enam berkas tersebut berubah untuk HIST-EXP-01.
Suite low-storage tidak mencapai tahap eksekusi. Owner kemudian mengizinkan pembaruan terbatas di bawah ini.

Parser Python lama tetap mengenali token Full agar pemanggil lama menerima penolakan
eksplisit di plans sebelum akses provider. Launcher PowerShell tidak menawarkannya.
Regresi offline winprep_iqa/test_adversarial.py, winprep_r2, winprep_r3 dan
windows/test_winprep.py lulus 91 tes lokal, sebagian tumpang tindih dengan suite 265.

### Baseline CI low-storage sebelum dan sesudah HIST-EXP-01

Sebelum perubahan, seluruh jalur akuisisi dibandingkan dengan
`3eb7bd9a3f6eb6c228287c0b916f04819af2755b`. Sesudah perubahan, workflow membangun
indeks Git sementara dari commit yang sama dan mengganti tepat enam entri berikut
dengan ID blob Git yang dibekukan dari `cf4073b083812d5d13dfbdd3c332409a91e61f9d`.
Mode tetap 100644. Tidak ada pengecualian path. Setiap perubahan lanjutan harus
lolos pemeriksaan kesamaan terhadap baseline gabungan.

| Berkas | Blob lama | Blob baru |
|---|---|---|
| `scripts/mt5_history_export.py` | `5f3c4da37285fa898e9102ce814e6252c8c5bfe8` | `71ee9b50681c70805e680c50c1c01004b468744f` |
| `scripts/test_phase_02b_hdr2.py` | `d9927ec09dcb386e7711305e48716ff0f26bb575` | `642c58ec0a30b2fe677a823dd49a34bead7ae996` |
| `scripts/test_phase_02b_hdr2_r1.py` | `87a81b3a2c3a72ad2462df528e6f15338daf232f` | `ab1cda58d7e6aa175aa3aba53637ade974f1870e` |
| `scripts/windows/02_xm_acquire.ps1` | `8370999d6b5053bec90075e1ab5afdc3fa2e72a9` | `e28ac4976797106a9e8e0a6eadd1708880482d0d` |
| `scripts/windows/test_winprep.py` | `fb2834d8791218b5f8164b71ac0418f4416da207` | `5939e3b51dc89847483f64132cd969ecdfcd6079` |
| `scripts/windows/winprep.py` | `bd2e192cefcaa77fbab7ac4fa12d7093a2e32208` | `d0fe70de0c18b7f82edcabc664374d347fcd08e6` |

Eksportir mengunci waktu UTC, mandat dan provenance Dev. Kedua fixture HDR2
memindahkan permintaan SDK sintetis ke tanggal development yang diizinkan.
Launcher PowerShell dan winprep meneruskan parameter Dev dan menolak Full.
Tes winprep memeriksa penolakan Full dan dua tanggal development.
Pin canonical, pemeriksaan ancestry, daftar path, tahap pengujian, protokol,
ambang risiko dan semua gate riset tetap berlaku. Keputusan ini tidak mengizinkan
akuisisi data. Paket A mengelola pembaruan Master Log dan progres.html melalui
koordinasi di PR #119.

Regresi independen di scripts/low_storage_iqa/test_a_storage.py juga membandingkan
jalur akuisisi dengan 3eb7bd9. Pada run 49744598123 semua job melewati pin workflow,
lalu tes tersebut menemukan nama tahap Full yang sudah diganti pada jalur akuisisi.
Pembanding independen kini menuntut tepat empat blob baru dari tabel dalam cakupan
aslinya. Dua fixture HDR2 berada di luar cakupan pembanding ini dan tetap dipatok
di workflow. Tes memeriksa ekspresi 250/8 GiB di Full lama dan Dev sekarang, batas
250 GiB JForex, serta penolakan Full meskipun token lama benar. Riwayat baseline
wajib tersedia. Tidak ada perubahan kode operasional atau nilai anggaran disk.
