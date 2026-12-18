# Resource Optimization Sprint · 18 Desember 2026

Basis main 29c9f44 (#141). NO-GO tetap berlaku. Angka berikut untuk keputusan biaya sebelum sewa. Belum ada profil produksi VPS atau izin operasi.

## Pilihan VPS

Mulai dengan Windows Server x64 4 dedicated vCPU non-burstable, RAM 8 GB, SSD NTFS C bebas ≥40 GiB dan D bebas ≥100 GiB setelah instalasi. Pesan misalnya C 100 GiB dan D 120 GiB lalu cek ruang aktual. Ideal hemat untuk 14 hari plus gangguan 7 hari adalah 4 dedicated, 16 GB, C 100 GiB dan D 160 GiB (target bebas ≥150). Kelas ideal 6–8/16 Paket C tetap opsi bila bukti native menunjukkan kontensi. Tidak ada jaminan L8 lulus dengan menambah CPU.

[Runbook VPS](../deployment/vps/docs/INSTALL_RUNBOOK.md) §5–10 menetapkan S02 ≥4 CPU logis dan ≥7,5 GiB RAM serta S03 disk. Dua dedicated tetap gagal S02. Pada [L8](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md), 2 CPU logis memberi 1/1 burner L1/L2, sedangkan 4 memberi 2/3. Prioritas BelowNormal/Idle tetap berbeda. Kontrak 150 ms dengan baca sintetis 130 ms menyisakan sekitar 20 ms untuk dispatch dan overhead. [Laptop 15 Des](native_delivery_20261215/bukti/l8_ringkasan.txt) gagal 3 run idle DC-IQA termasuk run 21 dengan sampel CPU 22%. Rata-rata CPU rendah tak menjamin latensi ekor. Tidak ada pembandingan langsung dua SKU. Pertahankan preflight CPU ≤25%, RAM bebas ≥2 GiB, lifecycle/spawn, idle 0/30 gagal tanpa timeout, keselamatan saat beban dan nol yatim. L1/L2 mengukur ketersediaan di bawah beban secara terpisah.

## Ruang D bebas awal (GiB)

[Model Drive](XAUUSD_DRIVE_BACKUP_ACCELERATION_20261214.md) memakai estimasi 1,1 GiB/hari (simulasi 4/20 tick per detik 0,30/1,08). Untuk n = hari lokal + hari gangguan tambahan, raw dan staging masing-masing 1,1n, temp 10% keduanya, restore sehari 1,1 dan cadangan 20. Minimum model M = 21,1 + 2,42n. Setiap sel menunjukkan **M / target bebas awal**. Target = pembulatan ke atas max(100, M + 40) agar tersisa ≥60 saat puncak sesuai WARN. Tambahkan pertumbuhan lain, ruang filesystem dan data lama yang belum masuk n. C terpisah selalu ≥40 bebas.

| Lokal | Normal | Drive +3 hari | +7 hari | +14 hari |
|---:|---:|---:|---:|---:|
| 3 | 28,36 / 100 | 35,62 / 100 | 45,30 / 100 | 62,24 / 103 |
| 7 | 38,04 / 100 | 45,30 / 100 | 54,98 / 100 | 71,92 / 112 |
| 14 | 54,98 / 100 | 62,24 / 103 | 71,92 / 112 | 88,86 / 129 |
| 30 | 93,70 / 134 | 100,96 / 141 | 110,64 / 151 | 127,58 / 168 |

3 hari memperpendek jendela pemulihan tanpa penghematan SKU dibanding 7. Pilih 7+7 untuk perencanaan awal, 14 untuk investigasi dua minggu, 30 hanya bila akses lokal sebulan perlu. D 100 GiB bebas memberi 16 hari penuh sebelum WARN ruang menurut model. Proyeksi penuh <14 hari atau alarm lain bisa menghentikan lebih dini. Batas journal 60 GiB dan minimum bebas 20 GiB tetap berlaku. Restore seluruh n menambah 1,1(n−1) GiB. Replay terpisah perlu ≥2× journal.

**Eviction mati.** Hitung n kumulatif sejak awal, termasuk setelah Drive pulih. Tidak ada retensi bergulir otomatis atau kapasitas tetap yang cukup selamanya. Saat gangguan pertahankan semua sumber, ukur sisa harian, hentikan capture baru sesuai alarm runbook, eskalasi ke owner untuk perluasan sebelum batas. Backlog 7 hari = 7,7 GiB raw. Jika throughput terverifikasi 2,2 GiB/hari dan masuk 1,1, perlu 7 hari lagi untuk mengejar, tambahkan hari itu ke n. Drive sebagai arsip utama perlu 33 GiB per 30 hari per salinan sebelum versi dan overhead. Pertahankan salinan independen, kontrol akses, verifikasi hash dan restore. Tidak ada kredit ruang dari upload.

## Pisahkan beban

Anggaran awal di luar gate VPS adalah estimasi untuk validasi kelak.

| Beban | CPU / RAM | Penempatan |
|---|---|---|
| Collector + MT5 | 4 / 8 GB minimum | VPS khusus, satu instans, tanpa komputasi riset |
| Generator M5/M15 | 1–2 / 2–4 GB tambahan | satu proses read-only untuk kedua timeframe setelah izin, isolasi jika mengganggu latensi, host VPS tetap tunduk S02/S03 |
| Backtest historis | 4–8 / 16–32 GB | mesin sementara, SSD 200 GiB awal untuk ≤60 GB input dan ruang kerja, cek kebutuhan replay |
| Optimasi strategi | 8–16 / 32–64 GB | mesin sementara, input bersama read-only, output per trial, batasi worker menurut RAM puncak per trial dan CPU, satu thread BLAS per worker |

Hindari cluster permanen dan dua terminal per timeframe. Bandingkan tarif riset × jam aktif plus disk dan transfer dengan 730 × selisih tarif VPS per jam. [Contoh lama Paket C](DELIVERY_C_VPS_20261216.md) memberi selisih 4 ke 8 vCPU Windows on-demand USD 277,40/bulan sebelum disk. Ini ilustrasi, bukan penawaran dedicated.

## Penghematan aman

- Implementasi sekarang hanya pada pembaca log L8 offline. Dekode per baris, pertahankan BOM, pemisah Unicode, urutan dan statistik. Python 3.12 tracemalloc untuk analyse atas satu log UTF-16 berisi 50.000 baris 78 huruf x + CRLF tanpa event, dibanding basis, hasil sama dan puncak 12.002.083 → 367.862 byte. Memori event dan panjang baris masih berpengaruh. Angka ini tidak mengukur RSS collector.
- Untuk evaluasi terpisah gunakan journal tertutup dan immutable saja. Bandingkan gzip cepat dan zstd level rendah satu batch harian serial di luar jam kritis. Ukur CPU, ukuran dan waktu restore, wajib SHA-256 sama setelah dekompresi. Pertahankan durability per transaksi, jangan batch commit realtime. Jangan ubah protokol Drive sebelum bukti restore dan persetujuan.
- [Fixture sintetis 480 ribu tick](xauusd_low_storage_iqa/evidence/measure_20k.json) menghasilkan Parquet 5.323.958 B dari CSV 19.316.880 B (27,56%). Gunakan Parquet hanya sebagai turunan riset tervalidasi terhadap skema, presisi, urutan, timestamp dan jumlah baris. Simpan raw dan manifest. Jangan deduplikasi tick berulang. Hindari ekspor ulang identik dengan indeks hash sumber + versi transformasi + konfigurasi dan verifikasi hash output sebelum reuse. Jangan gabungkan salinan custody atau backup independen.
