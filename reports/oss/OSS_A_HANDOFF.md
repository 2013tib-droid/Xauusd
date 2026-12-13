# OSS-A · Serah terima kepada OSS-D · 13 Desember 2026

**PARTIAL.** Kandidat dokumentasi pada cabang codex/oss-a-legal-security. Baseline main 47928d126b9087c3d09d9e6e60a381a1edfa472a, Master Log v1.50, sesudah merge #80. Belum ada dasar menyatakan seluruh repositori siap dilisensikan atau didistribusikan. Rekomendasi Apache-2.0 terbatas pada kode yang haknya terbukti. Tidak ada aktivasi lisensi, keputusan pemilik, perubahan status operasional atau penutupan blocker.

## Matriks bukti

| Area | Kelas | Bukti dan batas |
|---|---|---|
| Tata kelola | VERIFIED | CLAUDE.md, Master Log §6 dan §9, README.md, web/progres.html dan reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md ditinjau. Log, dasbor dan matriks menunjuk v1.50. Bahasa dokumentasi mengikuti CLAUDE.md. |
| Hak kode dan komponen salinan | UNKNOWN | Tidak ditemukan lisensi akar standar. Empat nama penulis Git tidak membuktikan rantai hak. Inventaris aset berbasis nama belum membuktikan asal konten. |
| Dependensi | PARTIAL | 21 nama Python, 8 metadata lokal cocok pin, 5 berbeda, 8 tidak tersedia. Lock npm memuat 29 entri di luar akar. Lisensi transitif Python, isi wheel, bundle, integritas rantai pasok dan status advisori belum dipastikan. |
| Data historis dan vendor | BLOCKED | Lima kajian lisensi Phase 02B tidak membuktikan izin redistribusi menyeluruh. Tidak ada penilaian baru atas kelayakan data. |
| Sintetis | PARTIAL | Generator paritas dan seed teridentifikasi. Tidak ada regenerasi, perbandingan byte atau sertifikasi seluruh fixture. |
| Kredensial, API dan OAuth | PARTIAL | Pemeriksaan bawaan atas berkas terlacak selesai tanpa penolakan. Pola terbatas, tidak memvalidasi kredensial dan tidak menjamin seluruh konten aman. Runbook OAuth tetap berlaku. |
| Akun MT5, Drive, identitas, jalur lokal dan riset privat | UNKNOWN | Dampak potensial tinggi. Inventaris tidak menentukan apakah pengenal riil terlihat. Perlu peninjauan privat per artefak sebelum publikasi ulang. |
| Log, gambar, riwayat | PARTIAL | Pada main ada 42 log, 23 PNG dan 8 CSV menurut ekstensi. Riwayat 382 commit dari HEAD menunjukkan 42 jalur log, 23 PNG dan 12 CSV unik. Tidak ada jalur berakhiran zip, bi5, parquet atau duckdb pada kueri tersebut. Isi blob lama, pesan, piksel, metadata gambar, fork dan cache belum disertifikasi. |
| CI dan Pages | VERIFIED | 28 workflow menyatakan contents read. pages.yml menyatakan pages write dan id-token write pada tingkat workflow, deploy bersyarat cabang default. web/build.sh menyalin docs/ secara rekursif. Ini bukti konfigurasi, bukan bukti penerapan atau kebocoran. |
| Izin efektif, situs aktif dan jalur laporan privat | UNKNOWN | Pengaturan GitHub, cakupan efektif token tiap acara, isi situs aktif dan ketersediaan pelaporan privat belum diverifikasi. |
| Pengujian strategi dan operasi | NOT APPLICABLE | Tidak ada perubahan produksi. Tidak menjalankan backtest, pilot, transaksi, OAuth, Drive, koneksi broker, MT5 atau akses holdout. |

## Prioritas dan keputusan pemilik

| Prioritas | Keputusan yang masih terbuka | Bukti untuk melanjutkan |
|---|---|---|
| P0 bersyarat | Tidak ada insiden kritis terkonfirmasi dalam bukti terbatas. Jika ada dugaan paparan riil, hentikan penyebaran terkait dan eskalasi privat segera. | Pemilik menentukan penanganan, otorisasi dan verifikasi pembatasan dampak. Jangan menaruh detail di PR. |
| P1 · D1 | Pilih lisensi dan cakupan kode setelah verifikasi pemegang hak. | Persetujuan tertulis, pengecualian, teks dan atribusi komponen final. |
| P1 · D2 | Tentukan keluaran yang boleh dibagikan per sumber. | Bukti hak upstream, izin tujuan dan tinjauan asal fixture. Tahan materi meragukan. |
| P1 · D3 | Konfirmasi kanal privat dan materi yang boleh dipublikasikan. | Kanal terverifikasi dan tinjauan privat riwayat, gambar, log serta daftar keluaran Pages. |
| P2 · D4 | Tugaskan pemeriksaan per platform dan izin CI kepada pengelola terkait. | Inventaris transitif, pemberitahuan distribusi, tinjauan advisori dan pembuktian hak minimum per job. |
| P3 · D5 | Pertimbangkan padanan bahasa Inggris bersama OSS-B setelah persetujuan bahasa. | Satu sumber kebijakan yang konsisten. |

## Reproduksi dan batas validasi

Linux x86_64, Git 2.56.1, Python 3.12.14 pustaka standar. Kode keluar 0 untuk perintah berikut pada pemeriksaan yang dicatat. Pencarian tanpa kecocokan tidak berarti bebas risiko.

- git clone --single-branch -b main https://github.com/2013tib-droid/Xauusd.git work, git rev-parse HEAD dan git ls-remote origin refs/heads/main menghasilkan baseline di atas. git switch -c codex/oss-a-legal-security membuat cabang lokal.
- GitHub search_prs dengan is:open pada repositori ini (respons API, tanpa kode shell), git fetch origin untuk pull/N/head ke refs/remotes/origin/prN dan git diff --name-only HEAD...origin/prN sebelum commit. #81 isolasi (6), #82 Drive (8), #84 transfer (152), #85 Windows (147), #86 modal kecil dan QA (15 berkas). Semuanya menyentuh log, matriks dan dasbor. Tidak ada irisan langsung dengan lima jalur OSS-A.
- git ls-files, git rev-list --count HEAD, git log --format=%aN | sort -u | wc -l dan git log --format= --name-only --no-renames HEAD dengan filter ekstensi dan deduplikasi. Python json membaca packages dari web/quantlab/package-lock.json, importlib.metadata.distribution membaca paket lokal dari requirements*.txt. Tidak memasang paket atau menghubungi penyedia data.
- python3 scripts/check_dataset_commit.py dan python3 -B scripts/check_secrets_tracked.py pada baseline dan kandidat, keluaran mentah disembunyikan. Tidak ada penolakan. git diff --cached --check tanpa masalah spasi. Pemeriksaan Python atas daftar perubahan dan tautan Markdown relatif pada lima berkas tidak menemukan jalur tambahan atau target hilang. Tidak menguji URL eksternal, build situs atau CI penuh.

## Inventaris perubahan dan integrasi

- SECURITY.md mengatur pelaporan dan batas dukungan.
- docs/oss/LEGAL_AND_LICENSING.md mencatat hak dan kewajiban paket.
- docs/oss/DATA_DISTRIBUTION_POLICY.md memisahkan kelas data.
- docs/oss/PUBLIC_EXPOSURE_POLICY.md mengatur pemeriksaan publikasi.
- reports/oss/OSS_A_HANDOFF.md memuat bukti dan keputusan terbuka.

OSS-D mengambil SHA kandidat dari git rev-parse origin/codex/oss-a-legal-security setelah fetch dan mencocokkannya dengan serah terima pemilik. Periksa ulang main, PR dan versi yang sedang dipakai. Integrasikan lima berkas saja. Dalam PR integrasi yang sama, ikuti §6, catat tanggal, SHA kandidat dan QA, lingkup, hasil, keterbatasan, register fase, keputusan, blocker dan tindak lanjut. Pertahankan riwayat, naikkan versi dan sinkronkan dasbor serta matriks sesuai dampak. Ulangi pemeriksaan pada hasil integrasi. Jangan gabungkan kandidat ini secara mandiri.

OSS-B tetap memegang README dan onboarding, OSS-C memegang komunitas dan kesiapan rilis. Tidak ada perubahan tujuan USD 100, parameter risiko, target tingkat kemenangan, cakupan historis atau gerbang riset dan keamanan. Pekerjaan ini tidak menjadi prasyarat baru untuk jalur utama riset.
