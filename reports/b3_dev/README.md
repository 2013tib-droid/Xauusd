# B3 Dev · 18 Desember 2026 · NOT_QUALIFIED

Basis main c8b21da (#153), indeks #154 f761b6b. Cakupan berdasarkan **bulan publikasi UTC**, Januari 2020–Desember 2022. [Matriks 288 sel](matrix.csv) memuat kedua daftar dengan filter status. Tidak ada bulan dengan delapan keluarga lengkap. UNKNOWN tetap memblokir. Tidak ada instalasi kalender operasional atau perubahan readiness.

| Keluarga | Referensi rilis | Jadwal sebelumnya cocok | LENGKAP | UNKNOWN |
|---|---:|---:|---:|---:|
| CPI |36|35|35|1|
| NFP |36|35|35|1|
| PPI |36|35|35|1|
| Retail Sales |36|28|0|36|
| PCE |36|34|0|36|
| Fed Chair |36|0|0|36|
| FOMC |29|0|0|36|
| Jobless Claims |0|0|0|36|
| Total |245|167|105|183|

## Bukti yang masih kurang per bulan publikasi

Replay metadata main `44b41c8` mempertahankan **183/288 UNKNOWN**. Perintah di bawah mencetak keluarga dan bulan untuk setiap kelompok. Label menunjukkan kekurangan yang terlihat dalam manifest Dev. Pemeriksaan revisi, klasifikasi event dan IQA tetap diperlukan.

| Label | Sel | Temuan |
|---|---:|---|
| sensus | 59 | 28 Retail Sales dan 31 PCE sudah memiliki pasangan untuk setiap referensi. PCE Oktober 2020, Oktober 2021 dan Desember 2022 masing-masing memuat dua pasangan. Perlu sensus otoritas independen per bulan. |
| jadwal | 3 | CPI, NFP dan PPI Januari 2020 memiliki sensus, tanpa bukti jadwal yang diketahui sebelum jendela. |
| sensus+jadwal | 58 | Referensi belum seluruhnya berpasangan, termasuk konflik PCE November 2021. Jadwal untuk aksi mendadak tidak boleh direkonstruksi dari waktu rilis. |
| sensus+referensi | 63 | Tidak ada referensi di bulan itu. Jumlah nol membutuhkan bukti otoritas eksplisit. |

Indeks [#154](../DATA_QUALIFICATION_DEV_EVIDENCE_20261218.md) dan URL sumber tidak menjamin sensus nol. Tidak ada perubahan status atau berkas CSV.

## Cara verifikasi

Dari root dengan Python 3.12 dan tzdata, jalankan `python -m tools.b3_dev`, lalu `git diff --exit-code -- reports/b3_dev` dan `python -m pytest -q tests/test_b3_dev.py tests/test_kualifikasi_kalender.py`. Tidak perlu jaringan untuk replay. Fungsi build juga mengembalikan 334 record versi 1 dan 2 dalam skema normalisasi yang ada. Hanya pasangan cocok masuk ke validator. Artefak ini tidak boleh digunakan untuk menilai CLEAR.

- [Manifest rilis](releases.csv) berisi URL langsung, SHA-256 byte respons, waktu selesai unduh UTC, kutipan header dan jadwal berikut yang dapat dibaca. Spasi dan markup disederhanakan. Untuk cek independen, ambil dokumen pada URL, bandingkan SHA-256, lalu cocokkan kutipan dengan HTML atau teks PDF. HTML dinamis bisa berubah sehingga perbedaan hash membutuhkan review. Dokumen lengkap tidak didistribusikan. Hak penggunaan lanjutan masih perlu review.
- [Indeks UTC](index.csv) memakai event_id keluarga + tanda hubung + waktu lokal America/New_York. Referensi jadwal menunjuk baris publikasi terdahulu. Kolom kosong berarti bukti belum tersedia. Jam embargo atau “for release” dipakai sebagai waktu publikasi resmi, tanpa klaim jam penerimaan feed. known_at jadwal adalah waktu publikasi yang mencantumkan jadwal itu, bukan estimasi pengumuman paling awal. Asumsi bahwa teks arsip sesuai edisi asli perlu IQA. Rilis aktual versi 2 baru diketahui saat publikasi. MATCH hanya menyatakan dua bukti cocok, riwayat revisi di antaranya belum dijamin.
- [Sensus BLS](census.csv) berasal dari 36 halaman bulanan Schedule of Selected Releases. Hitung hanya tanggal dalam bulan halaman, abaikan hari bulan tetangga. Satu Consumer Price Index, Employment Situation dan Producer Price Index per bulan. Hanya Februari 2020–Desember 2022 lulus cakupan lokal ketiganya. Januari tidak punya bukti jadwal sebelumnya dalam Dev. Last Modified tidak dipakai sebagai known_at.
- Census Bureau memakai Advance Monthly Retail, tanpa tanggal revisi tahunan. BEA memakai Personal Income and Outlays. Belum ada sensus terpisah yang divalidasi untuk keduanya. [BEA 29 Oktober 2021](https://www.bea.gov/news/2021/personal-income-and-outlays-september-2021) menyebut 24 November 15.00 UTC, [header November](https://www.bea.gov/news/2021/personal-income-and-outlays-october-2021) menunjukkan 13.30 UTC. CHANGE_REVIEW menunggu bukti waktu revisi atau koreksi header.
- Fed Chair mencakup 21 naskah pidato dan 15 kesaksian Powell. Sembilan bertanggal publikasi sebelum tanggal dokumen. Tanggal tampil ada di catatan. Jam tampil dan pengumuman awal belum diverifikasi. Sensus penampilan tidak dapat disimpulkan dari naskah.
- FOMC melengkapi 29 referensi #154 dengan hash, waktu ambil dan normalisasi. [Indeks Fed 2020](https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm) diambil 2026-12-18T13:48:22Z, SHA-256 `340a433b5dec3d5e2b54540e65d8d2be18c62ec78f7151a7054aa3c6af642e0c`. Pertemuan 17–18 Maret dibatalkan, waktu pengumuman pembatalan belum diketahui. Rilis 3 dan 15 Maret tak terjadwal, known_at saat publikasi saja. Empat notation vote dipisahkan termasuk pernyataan 23 Maret. Cakupan keputusan, SEP dan pengecualian 2021–22 belum lengkap.
- [Arsip DOL ETA](https://oui.doleta.gov/unemploy/claims_arch.asp) HTTP 403 termasuk percobaan ulang. [Contoh PDF](https://oui.doleta.gov/press/2022/010622.pdf) juga ditolak. Butuh arsip resmi mingguan termasuk pengecualian hari libur. Tidak mengisi tanggal dari pola hari Kamis.

## Paket C · delta terhadap #153 dan #154

Uji metadata B18 memeriksa enam waktu dari daftar acuan cek_penjajaran_fomc_nfp.py tanpa menjalankan skrip owner. Empat tanggal perbedaan DST dan dua kontrol cocok dengan header BLS/Fed. IQA masih harus mereproduksi 4/4 pada M1 a5d935ee. Owner masih perlu keputusan D-TZ pada M15 335d2db9, penjelasan 2020-W23 dan paritas.

| Gate | Bukti berikut dan penanggung jawab |
|---|---|
| PVA-01 OPEN | Provider dan kustodian memasok hak, identitas feed dan manifest independen per key lengkap sesuai [#153](../GATE_UNLOCK_PVA_B19.md). Tidak ada respons privat terverifikasi. |
| B19-2021 PENDING | Owner memutuskan [protokol](../../configs/b19_2021_comparison_protocol.json), toleransi dan disclosure sebelum akuisisi. Konfirmasi hak dan independensi feed dibutuhkan. OHLC BID M1 UTC dan disposisi kustodian belum tersedia. |
| B17 PENDING | XM perlu menjawab tertulis untuk entitas dan akun terkait, termasuk komisi dan slippage. Spesifikasi publik tidak menyelesaikannya. |

Tidak mengirim permintaan, membuka holdout, mengambil harga atau menjalankan backtest. Integrator #152 meninjau delta v2.01 setelah rekonsiliasi v2.00. Tidak ada klaim persetujuan atau merge.
