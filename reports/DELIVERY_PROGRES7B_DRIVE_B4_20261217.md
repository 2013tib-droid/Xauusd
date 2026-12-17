# Progres 7B · Pelengkapan bukti penerimaan B4/OA-NAT-03 · 17 Desember 2026

Basis main `be94aa3cd70bc5d05bf5d1777e92eaea295dcf47` (#133), PR #134 (7A) masih terbuka saat mulai. Agar Master Log tidak bentrok, kandidat dokumen ini ditumpuk di atas head #134 `feb92ec5b7fdd81188c89c734b8042cb660a6d63`; integrasikan #134 dahulu. Ini **pelengkapan bukti penerimaan yang telah diwajibkan**, bukan audit baru atau pengulangan lane. Status **PARTIAL / PENDING OWNER EVIDENCE AND DECISION; B4 OPEN**.

## 1. Bukti yang sudah diterima atau dilaporkan

Gunakan [Paket A #116](PAKET_A_20261216.md) dan [review Finalization C](XAUUSD_FASE6_DELIVERY_E_20261215.md), tanpa mengulang review atau upload. Bukti eksekusi kandidat `963f084573564c11e21d97a2a9579061353c1d53`, arsip mentah tetap pada perangkat owner. Pemeriksaan delta dari repo: SHA256SUMS `54/54` cocok (SHA-256 daftar `4c7c075d6383c36566e5da4be5a7a180cb676932b4ae0d83e75976d68afbafc1`), tujuh blob dari `finalization_c_20261215/hash_kandidat.txt` identik dengan main, sehingga tidak ada delta kode yang membatalkan bukti ini. Paket A sudah memeriksa 721 event trace; tidak diulang. V1–v2 settle, recovery offset, 75/76/75/0 dan F0/F1 serta tiga restore agregat tetap evidence native yang dilaporkan.

| Kriteria tetap | Bukti | Disposisi 7B |
|---|---|---|
| N-C1 / A6–A9 | A6 ditahan, A7 PASS, A8 PASS segera dan +10 menit, A9 4 file/26.215.254 byte, exit 0, marker absent | A9 masih kurang output per-file independen |
| N-C2–N-C4 | publikasi/anchor, B recovery, C recovery sesuai review Paket A | Pertahankan penerimaan sebelumnya, tidak diulang |
| N-C5 | restore B/C 4/4 kecocokan dilaporkan dalam output per file (prefiks hash) | Pertahankan bukti sebelumnya |
| N-C6–N-C7 | settle trace dan pemindaian rahasia Paket A | Pertahankan bukti sebelumnya |
| N-C8 | A status 15:58:06.077443Z dan 16:08:29.277895Z (selisih 623,200452 s), kedua PUBLISHED. B/C status tertunda PUBLISHED tanpa timestamp | A lengkap; B/C masih perlu waktu asli |
| N-C9 | NTFS rename, fsync direktori no-op di Windows | Keputusan owner tertulis belum diperoleh; tidak dianggap diterima |
| N-C10 | host target lain bila dibutuhkan | Bersyarat, bukan bukti VPS/native saat ini |

B4 tetap OPEN, baseline 13/22 PASS Progres 7 dan 13/17 Fase 6 tidak berubah. B7/C1-25 NOT ESTABLISHED.

## 2. Tiga item penutupan konkret

### A9 — lampirkan hash individu tanpa mengulang restore

Cari dahulu transkrip `Get-FileHash` asli pada arsip `%USERPROFILE%\xauusd_evidence\final-963f084573564c11e21d97a2a9579061353c1d53` (juga arsip lokal khusus sesi 15 Des). Jangan buka store OAuth, data MT5 atau data pasar. Bila ditemukan, simpan hanya empat baris nama SHA-256, SHA-256 aktual, byte, kecocokan, sumber berkas dan SHA-256 log mentah, disanitasi. Hash 4/4 harus cocok; total 26.215.254 byte. Jangan mengklaim hash yang belum dibaca.

Bila output lama tidak ditemukan tetapi folder `restore-mas-a-a` masih utuh, helper baru berikut dapat menghitung ulang file **yang sudah ada**, tanpa jaringan dan tanpa tulis ke folder target:

```powershell
python tools/owner/collect_drive_a9_evidence.py
```

Jalankan di host owner dari checkout berisi helper ini. Tidak menerima path argumen; target hanya `%LOCALAPPDATA%\QuantLab\restore-mas-a-a`. Menolak marker incomplete, nama di luar hash hex, ukuran/count tak cocok, reparse/symlink, file berubah saat membaca. `.capture.lock` 1 byte dikecualikan seperti bukti asli. Exit 0 = 4/4 match, 1 = mismatch, 2 = bukti tidak tersedia/ditolak. JSON tidak mencantumkan path pengguna; waktu UTC host diberi `UNVERIFIED_B22` dan `original_transcript=false`. Hasil rehash sekarang adalah **bukti tambahan**, bukan output Get-FileHash tanggal 15 Des; reviewer harus menerima disposisi ini secara eksplisit bila output asli tidak ada. Tidak menyentuh backup, Drive, OAuth, MT5 atau market data. Lokal Linux: 5 tes helper lulus (match, mismatch, extra, incomplete, symlink), bukan eksekusi Windows.

### N-C8 B/C — ekstrak waktu status dari transkrip asli

Cari hanya arsip bukti sesi yang sama. Untuk masing-masing B/C, ambil rekaman publikasi sukses dan rekaman `LANE_STATUS ... PUBLISHED` tertunda, yang keduanya memiliki timestamp eksplisit pada transkrip asli, atau log waktu yang mengikat secara tidak ambigu event status tersebut. Trace B4 mulai `2026-12-15T16:04:14Z`, hasil pada t_ms=65343; C1 selesai `2026-12-15T16:19:18.9438710Z` menurut `drive_c1.txt`. Keduanya bukan timestamp status tertunda. Bukti A8 memiliki timestamp lengkap, tetapi B/C `drive_b_status_10mnt.txt` dan `drive_c_status_10mnt.txt` tidak. Jangan gunakan mtime file checkout/arsip, hash log identik atau jam saat ini sebagai waktu observasi masa lalu. Hitung selisih dari dua rekaman terikat tersebut (≥600 s), catat basis jam yang sama dan keterbatasan B22; jika bukti tidak ada, tulis NOT RECOVERABLE dan jangan mengarang timestamp. Tidak menjalankan `status` baru.

### N-C9 — keputusan tertulis owner

Owner diminta memutuskan apakah menerima keterbatasan rename NTFS tanpa flush direktori untuk B4 sintetis atau menolak dan meminta remediasi. Tidak ada keputusan tercatat saat kandidat ini ditulis. Ketahanan rename setelah kehilangan daya tidak terbukti. Keputusan terbatas tidak mengubah B7, larangan eviction, pilot, holdout atau trading. Lanjutkan hanya setelah disposisi tertulis.

## 3. Handoff satu kali

Pelaksana laptop: kerjakan A9 dan N-C8 B/C saja, keluarkan satu laporan tersamar hasil lama atau `NOT RECOVERABLE`, checksum bukti dan status N-C9 yang berasal dari owner; jangan mengulang lane, upload, status Drive, restore, authorize, pilot atau backtest. Jangan memindahkan fixture, store, data akun atau data pasar. Pelaksana cloud kemudian mencatat penerimaan atas bukti tambahan, dan tidak menutup B4 sebelum ketiga item diterima. Jika arsip tidak lengkap, ajukan keputusan berikutnya kepada owner; tidak melakukan uji ulang otomatis.

CI #134 `VPS Python lock (Windows)` dilaporkan success pada head `feb92ec`; review independen 7A masih perlu. Tidak ada izin baru untuk S13 atau kegiatan native/operasional.
