# Implementasi efisiensi sumber daya · v1.95 · NO-GO

Main `29c9f44` (#141), basis #143 `8c0b7de`. Uji integrasi lokal memasukkan #142 `87daeeb` dari `claude/pre-vps-acceptance-delta`. Tidak ada branch terpisah bernama VPS pada remote yang diperiksa. [Laporan §8](https://github.com/2013tib-droid/Xauusd/blob/87daeeb2e2e24d4b6b98044d37a1be9b607861c0/reports/DELIVERY_PRE_VPS_ACCEPTANCE_DELTA_20261218.md) menyerahkan kedua log kepada integrator tanpa mencantumkan nomor v1.94. Kami mencadangkan v1.94 untuk referensi laporan VPS dari owner dan mempertahankan riwayat v1.93. Kedua PR masih terbuka saat pengujian.

## Matriks biaya dan manfaat

Jalankan `python -m scripts.low_storage.bench_resources` dari root. Hasil lokal Linux Python 3.12, CPU proses median 7 pemindaian cache hangat, tracemalloc satu pemindaian terpisah. Urutan lama lalu baru, 4.096 file satu byte. Variasi host dan cache OS belum diukur.

| Perubahan | Biaya | Manfaat terukur | Batas pemakaian |
|---|---|---|---|
| Scan cache restore dengan scandir | 13,11 ms CPU dibanding 46,44 ms | puncak alokasi Python 1.669.024 → 1.752 B | tetap O(n) waktu, satu stat tanpa mengikuti link per entri, aturan admission dan fsync tetap |
| gzip level 1 untuk turunan riset | 27,70 ms CPU satu run termasuk verifikasi, perlu ruang salinan | 100.000 baris CSV sintetis 2.188.890 → 381.960 B, 82,55% lebih kecil | hemat 1.806.930 B hanya dibanding turunan polos. Raw tetap ada. Rasio data aktual belum terbukti |
| Cache restore sementara yang sudah tersedia | download ulang bila perlu | satu objek per giliran, tanpa akumulasi payload di 9 skenario | tidak mengurangi staging atau backlog |
| Pisahkan riset sementara | estimasi tarif per jam × jam aktif + disk + transfer | potensi menghindari kenaikan tetap 4 ke 8 vCPU [ilustrasi lama USD 277,40/bulan](RESOURCE_OPTIMIZATION.md) | estimasi belum terbukti, tidak ada harga terkini atau bukti penghematan VPS |

Gunakan `stage_gzip(source, target, expected_sha256)` hanya untuk sumber tertutup dengan hash tepercaya, direktori privat dan ruang cukup untuk salinan termasuk potensi ekspansi. Target baru wajib, hasil gagal dapat meninggalkan berkas tidak sah. Terima hanya hash hasil pemanggilan sukses. Protokol Drive produksi tetap sama.

## Bukti lifecycle

`python -m pytest -q scripts/low_storage/test_low_storage.py` menguji 3/7/14 hari × 0/7/14 hari gangguan. Setiap hari menghasilkan satu sumber, salinan pembanding lokal dan staging. Archive._put memakai MockDrive dengan readback dan versi terkunci. Gangguan menggagalkan permintaan, backlog 0/7/14 objek. Setelah koneksi kembali, unggah ulang serial dan cek SHA-256 hasil download serta dekompresi. Simulasi mengabaikan waktu mengejar backlog. Kandidat usia ≥ retensi setelah pemulihan berjumlah 1/8/15 termasuk batas tepat, nol selama gangguan atau tanpa bukti salinan. Semua sumber dan staging tetap ada. Salinan sintetis satu mesin tidak membuktikan backup independen. Eviction produksi mati, kredit ruang nol. Gunakan [model kapasitas kumulatif](RESOURCE_OPTIMIZATION.md).

## Profil dan metode pembuktian minimum

| Peran | Kandidat awal | Keputusan |
|---|---|---|
| Research compute | estimasi 4–8 vCPU, 16–32 GB sementara | ukur throughput per jam sewa dan RAM puncak per worker secara terpisah |
| Qualification host | Windows x64 dedicated 4/8 lalu 4/16, 6/16 bila perlu | S02 ≥4 logis dan ≥7,5 GiB, S03 C/D bebas ≥40/100 GiB, semua gate native tetap |
| Realtime operational host | mulai dari SKU terkecil yang lolos kualifikasi, minimum aktual belum terbukti | collector terisolasi, generator M5/M15 read-only satu proses. Uji terpisah dan bersama sebelum mempertimbangkan kolokasi |

Protokol berikut belum dijalankan. Bekukan SHA, Windows, disk, konfigurasi, hash fixture dan seed. Pada setiap SKU gunakan input sintetis identik 4 dan 20 tick/s plus burst, gap dan restart. Bandingkan baseline kosong, collector dengan SDK sintetis, generator sendiri dari stream sintetis tetap, lalu gabungan. Ulang 3 kali per sel selama 60 menit setelah pemanasan 5 menit, rotasi urutan. Untuk generator sendiri uji kuota proses 1/2 vCPU × 2/4 GiB pada host patuh S02. Semua angka desain ini usulan eksperimen.

Catat CPU per proses per detik, RSS puncak, paging, I/O, pertumbuhan disk, backlog, p50/p95/p99/maks latensi dispatch dan waktu close-to-signal M5/M15. Bandingkan urutan, jumlah dan hash output terhadap referensi tanpa batas. Tolak kandidat dengan kehilangan, duplikasi tambahan, drift, backlog tumbuh atau deadline terlewat. Bekukan SLA sinyal bersama owner sebelum pengujian, tanpa SLA minimum tetap belum terbukti. Pilih biaya terendah yang lolos semua pengulangan dan uji satu tingkat lebih kecil dalam batas gate. Laporkan hanya minimum di antara konfigurasi yang diuji.

Jalankan [L8 resmi](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) secara terpisah pada setiap kandidat native dengan izin. Preflight CPU ≤25%, RAM bebas ≥2 GiB, lifecycle/spawn, deadline 150 ms, idle 1c 0/30 gagal tanpa timeout, L1/L2 sesuai jumlah CPU, keselamatan dan nol yatim tetap wajib. Jangan menggabungkan hasil antar-run. Tetap perlu V0–V8, B22/V1b dan IQA manusia. Hasil mikrobenchmark tidak memberi izin operasi.
