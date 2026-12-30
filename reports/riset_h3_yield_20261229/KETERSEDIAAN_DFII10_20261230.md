# Ketersediaan DFII10 2010–2019: pemuat menolak

30 Des 2026 · Langkah 4 di [§9 rencana](RENCANA_RISET_H3.md#9-urutan-izin) · **Hasil: DITOLAK pemuat. Ketersediaan belum terhitung.** · Bukan izin run, demo atau live

## Hasil

| Hal | Hasil |
|---|---|
| Izin | [Izin owner 30 Des](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8206800831), hanya 2010–2019 |
| Kode | Checkout persis `da8912850f8e4e20a115187ad4e2eb92b71a5998`, tidak diubah. Tree `xauusd/` `dcefe42ad930bf997f7a5dbf7f6b8b75397097b4`, sama dengan `main` `7ae1ec9`. |
| **T6, bentuk berkas** | **Cocok.** CSV, kolom pertama `observation_date`, dan semua 2.449 judul lain berbentuk `DFII10_TTTTBBHH`. |
| **Pemuat** | **Menolak karena T5:** pengamatan 2015-04-01 sudah ada di versi 2015-04-01, tidak sesudah tanggalnya |
| Ketersediaan per tahun | **Tidak ada.** Pemuat berhenti sebelum menghitungnya. |
| Batas 10% (§2.2 butir 5) | **Belum diketahui,** bukan terpenuhi dan bukan gagal |

### Tanggal yang terkena T5

Diperiksa atas permintaan owner 30 Des 2026 ("Periksa tanggal T5"), dengan skrip di luar repo yang hanya mengecek apakah sel terisi. **Ada 2 dari 2.500 pengamatan:**

| Pengamatan | Versi pertama |
|---|---|
| Rabu 2015-04-01 | 2015-04-01 |
| Kamis 2015-04-02 | 2015-04-02 |

- Tidak ada pengamatan yang versinya lebih awal dari tanggalnya sendiri.
- Pengamatan di sekitarnya normal: 30 dan 31 Mar serta 6 dan 7 Apr muncul sehari kemudian, dan 3 Apr (Jumat Agung) muncul Senin 6 Apr.
- **Penyebabnya belum diketahui.** Angkanya bisa memang terbit di hari yang sama, atau tanggal versi ALFRED keliru.
- T5 adalah penjaga di kode. Rencana §2.2 tidak menyebut kasus ini. Butir 1 memakai waktu yang lebih lambat antara jadwal H.15 dan tanggal versi, jadi menurut jadwal kedua angka tetap baru boleh dipakai pada hari kerja berikutnya.

## Berkas

- **Sumber:** [formulir unduhan ALFRED](https://alfred.stlouisfed.org/series/downloaddata?seid=DFII10), seri DFII10, diunduh 30 Des 2026 sekitar 02.02 UTC.
- **Pilihan:** satuan *Levels*, pengamatan 2010-01-01 s.d. 2019-12-31, *Observations by Vintage Date, All Observations*, CSV dalam zip.
- **Versi:** semua 2.449 tanggal versi dari 2010-01-04 s.d. 2019-12-31, sama dengan jumlah di §2.2. Situs membatasi 450 versi per unduhan, jadi berkasnya enam. Pemuat memang menerima beberapa berkas.

| Berkas CSV | Versi | Jumlah versi | SHA-256 |
|---|---|---|---|
| `vintages_starting_2010-01-04.csv` | 2010-01-04 s.d. 2011-10-27 | 450 | `61ed4f364ad0873fcc685f6bd3a3f2d98284b63308d647fbb4c31d5e7927f6d2` |
| `vintages_starting_2011-10-28.csv` | 2011-10-28 s.d. 2013-09-05 | 450 | `c5f5c8fa97c6b829cabd12dc2ad4e6d00845afb2fb3ae6b4591211ead750403e` |
| `vintages_starting_2013-09-06.csv` | 2013-09-06 s.d. 2015-07-16 | 450 | `cd85ec3aba40d993fcb6331b82b04e8e4e582b7aabd3de61e0ec88177c6379d7` |
| `vintages_starting_2015-07-17.csv` | 2015-07-17 s.d. 2017-05-15 | 450 | `ce578529390fe5a4aed9932e4d1fc0a1e35ebe02eed2f4da464ceb7be057ce0e` |
| `vintages_starting_2017-05-16.csv` | 2017-05-16 s.d. 2019-03-14 | 450 | `7ceea219b244ab069f5baee5729bb2730bb9baf8c3ca590957fadc0ddea6af82` |
| `vintages_starting_2019-03-15.csv` | 2019-03-15 s.d. 2019-12-31 | 199 | `47b252955f801259411998b24538e9ce733ba9992df2567e3ac15f1eae5fda7f` |

**Berkasnya tidak di-commit** dan hanya ada di sesi kerja, yang akan hilang. Bila diunduh ulang, SHA-256 harus dicocokkan dengan tabel ini. Apakah unduhan ulang menghasilkan byte yang sama belum diuji.

## Yang tidak dilakukan

- Angka imbal hasil dan arahnya tidak ditampilkan, dibaca penyusun atau dicatat. Yang dilihat hanya judul kolom, jumlah baris dan pesan pemuat.
- Kode tidak diperbaiki, dan berkas tidak diubah supaya lolos.
- Tidak ada data harga yang dibuka atau diunduh. Tidak ada run, dan **tidak ada jatah percobaan yang terpakai**.

## Langkah berikutnya

H3-A tidak bisa dijalankan dengan kode terkunci ini. Pilihan untuk owner:

1. **Anggap versi kedua tanggal itu tidak diketahui,** sehingga angkanya tidak pernah dipakai, juga sebagai pembanding. Ini usulan penyusun, karena paling ketat bila tanggal versi ALFRED keliru. Keduanya ikut dihitung dalam batas 10%.
2. Pakai jadwal H.15 untuk kedua tanggal itu, menurut §2.2 butir 1.
3. Tahan H3.

Pilihan 1 dan 2 mengubah kode, jadi butuh izin, review dan penguncian ulang. Aturan §2.2 dan batas 10% tidak boleh dilonggarkan.
