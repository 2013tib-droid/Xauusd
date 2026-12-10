# Review independen Q9 — perbaikan `cekdata` C6 (Q1-F1/F2/F3)

> **Pembaruan v1.38 (C7).** Temuan Q9-F1 dan Q9-F2 sudah diperbaiki di `xauusd/cekdata.py` (log v1.38). Tanda xfail di `tests/test_cekdata_q9_review.py` sudah dihapus. Perbaikan itu ditulis oleh sesi yang sama dengan review ini, jadi perlu review independen terpisah (log §2a Q10). Isi laporan di bawah ini tetap seperti saat review, pada basis `a5a0c91`.

**Tanggal:** 10 Desember 2026. **Basis:** `main` = `a5a0c91` (merge PR #63, C6, log v1.34). **Branch review:**
`claude/sleepy-heisenberg-j2usv9`. **Lingkup:** log §2a Q9, yaitu perbandingan kandidat di mode `--source-tz` eksplisit,
aturan seri, kunci hitungan minggu meleset, dan jalur data tanpa celah. **Kode produksi tidak diubah.** Yang ditambahkan
hanya laporan ini, satu berkas tes (`tests/test_cekdata_q9_review.py`), dan pembaruan catatan proyek (log v1.35, blocker
matrix B18, `web/progres.html`).

**Independensi.** Peninjau adalah sesi Claude Code cloud terpisah (`session_016CYgmz8JkoNXecxvfFWGCb`). Sesi ini tidak
menulis C6 (`session_016CYgmyNdh2XvXzApuSJobX`) dan tidak menulis review Q1. Peninjau **bukan manusia** dan berasal dari
keluarga model yang sama, jadi independensinya hanya independensi sesi dan bukti. Semua data **sintetis**
(`tests/mt5_palsu.py`, dibangkitkan ulang oleh peninjau untuk 2021–2022). Data pasar owner tidak ada di repo dan tidak
dipakai. Tidak ada backtest atas data nyata, pilot, akuisisi, atau holdout. Review ini tidak mengotorisasi apa pun.

## 1. Ringkasan

| Item | Verdict |
|---|---|
| **C6** | **DITERIMA DENGAN TEMUAN.** Ketiga perbaikan bekerja sesuai klaim di data sintetis 2021–2022 yang dibangkitkan peninjau sendiri: pasangan zona yang salah (Athens ↔ NY+7) **STOP** di mode eksplisit dan **DITOLAK_CEKDATA** di `xauusd.diagnostik`, zona yang benar dipilih di mode otomatis, seri dilaporkan ambigu (exit 1), dan data tanpa celah tetap melalui cek jam puncak. Mode otomatis tidak bertentangan dengan mode eksplisit di kasus normal. |
| **Q9-F1** | **MEDIUM.** Jalur gagal-terbuka kelas Q1-F2 masih ada dengan satu syarat: jam tersibuk di zona yang **benar** jatuh tepat di luar jendela 08–10 NY, sementara pembacaan zona pasangannya menggesernya ke dalam. Akibatnya zona yang salah dipilih otomatis, lolos BOLEH LANJUT di mode eksplisit, dan backtest `diagnostik` **berjalan**, sementara zona yang benar ditolak dengan pesan bahwa zona yang salah "lebih cocok". |
| **Q9-F2** | **LOW.** Pesan ambigu di mode otomatis selalu berbunyi "tidak ada celah pasar untuk membedakannya". Di data yang hanya mencakup musim panas, celahnya ada; yang tidak ada adalah minggu beda-DST. Perilakunya benar (exit 1), hanya teksnya yang salah. |
| **Q9-I1** | **INFO.** Zona di luar daftar kandidat yang aturannya identik (mis. `Europe/Helsinki` untuk data Athens) dilaporkan "ambigu" dengan CATATAN. Ini tidak salah, karena keduanya memang tak bisa dibedakan, dan tidak memengaruhi gerbang. |

Gerbang tidak berubah: Phase 04 **BLOCKED / NOT AUTHORIZED**, backtest diagnostik **BLOCKED** (D-TZ, L5), data historis
**NOT QUALIFIED**, pilot **NO-GO**, profitabilitas **UNKNOWN**. **BOLEH LANJUT dari `cekdata` tetap bukan berarti data qualified.**

## 2. Apa yang diperiksa

1. Diff C6: `git show c57eca8 -- xauusd/cekdata.py` (`_skor` → `_kunci`, `bandingkan_zona`, `zona_seri`, `pilih_zona`,
   `periksa`, `temuan_zona`) dan perubahan tes.
2. Gerbang `xauusd/diagnostik.py:166-177`: hanya level **STOP** yang menghentikan run. CATATAN = backtest jalan.
3. Probe peninjau (berkas sementara, lalu dikunci di `tests/test_cekdata_q9_review.py`):
   - kebenaran `NY+7` dan `Europe/Athens`, 2021-01-04 s.d. 2022-12-23, mode otomatis, eksplisit, dan `diagnose`;
   - jam puncak di tepi jendela (jam 11 vs 10 NY, dan jam 7 vs 8 NY) dengan selisih range 0–15%;
   - data Mei–September saja (tidak ada minggu beda-DST);
   - zona di luar `KANDIDAT` (`Europe/Helsinki`, `Europe/Bucharest`).

## 3. Klaim C6 yang dikonfirmasi

| Klaim C6 | Hasil peninjau |
|---|---|
| Q1-F2: zona eksplisit dibandingkan dengan semua kandidat; yang kalah → STOP | **Terkonfirmasi** untuk kedua kebenaran di 2021–2022. `diagnose(..., "NY+7")` di data Athens dan sebaliknya → `DITOLAK_CEKDATA`. |
| Catatan DST menyebut zona yang dipakai | **Terkonfirmasi** ("zona NY+7 dan jam server berganti DST di tanggal berbeda"). |
| Q1-F3: seri → ambigu; mode otomatis exit 1 | **Terkonfirmasi**, juga untuk data yang punya celah tetapi tanpa minggu beda-DST (Mei–Sep: NY+7, Athens, `Etc/GMT-3` seri). |
| Q1-F1: tanpa celah, cek jam puncak tetap jalan | **Terkonfirmasi** oleh tes C6. Pergeseran ±1 j tanpa celah tetap tak terdeteksi (CATATAN, sesuai dokumentasi). Export MT5 nyata selalu punya celah akhir pekan. |
| Kunci hitungan minggu mentah (bukan per tahun) | Wajar. Perbandingan di satu berkas yang sama, dan rentang tahun antarzona hanya beda jam. |
| Otomatis dan eksplisit konsisten | **Terkonfirmasi** di kasus normal: zona pilihan otomatis tidak pernah mendapat "Zona lain lebih cocok" atau "Ambigu" di mode eksplisit. |

## 4. Temuan

### Q9-F1 (MEDIUM) — cek jam puncak mengalahkan hitungan minggu meleset

`_kunci` = `(offset salah, puncak tidak sesuai, jumlah minggu meleset)`. Urutan ini **sudah ada sebelum C6** (`_skor`),
tetapi C6 kini juga memakainya untuk memutuskan STOP di mode eksplisit. Cek jam puncak itu kasar: jendelanya 3 jam dan,
menurut Q1-F4, tidak membedakan salah zona ±1 j. Hitungan minggu meleset justru satu-satunya pembeda Athens dari NY+7.
Karena itu, begitu jam puncak zona yang benar jatuh sedikit di luar jendela, pasangannya menang.

Reproduksi (`test_q9_f1_*`): kebenaran Athens, range jam 11:00 NY 10% di atas jam 10:00.

| Jalur | Hasil | Seharusnya |
|---|---|---|
| Otomatis | `Paling cocok: NY+7`, BOLEH LANJUT, exit 0 | tidak memilih NY+7 (exit 1) |
| `--source-tz NY+7` | CATATAN (minggu meleset + "jam puncak … sesuai") | STOP |
| `diagnose(..., "NY+7")` | `SELESAI_DIAGNOSTIK`, backtest **jalan** | `DITOLAK_CEKDATA` |
| `--source-tz Europe/Athens` | STOP: "Zona lain lebih cocok: NY+7 (6 minggu meleset) dibanding Europe/Athens (0)" | STOP karena puncak gagal, tanpa menyarankan NY+7 |

Sapuan probe: di tepi atas (11 vs 10 NY), pembalikan terjadi pada selisih ≥ 8% dan bertahan sampai 15%. Di tepi bawah
(7 vs 8 NY), arah pergeseran pembacaan NY+7 membuat **zona yang salah** gagal duluan, jadi hasilnya gagal-tertutup.

**Kemungkinan di data owner.** Ini butuh jam tersibuk sebenarnya di 07:00 atau 11:00 NY, dengan jam di dalam jendela
hampir sama ramainya. Laporan owner (v1.28) menyebut Athens 1 minggu meleset dan NY+7 11 di 2020–2022, tanpa menyebut
jam puncak masing-masing. Peninjau tidak bisa memastikan kondisi ini terpenuhi atau tidak. **Owner cukup melihat baris
perbandingan zona di keluaran `cekdata` mode otomatis:** kalau Athens dan NY+7 sama-sama "puncak … NY" tanpa "TIDAK sesuai",
temuan ini tidak berlaku untuk berkas itu.

**Usulan perbaikan (untuk tugas terpisah, bukan oleh peninjau).**
1. Urutkan bukti celah lebih dulu: `(offset salah, jumlah minggu meleset, puncak tidak sesuai)`.
2. `pilih_zona` dan `zona_seri` saat ini memeriksa `_kunci(...)[:2] == (False, False)`. Setelah urutan ditukar, potongan
   itu menjadi `(False, 0)`, dan `0 == False` bernilai benar di Python, sehingga zona dengan puncak gagal ikut "dipilih".
   Dicoba peninjau lewat monkeypatch: dengan urutan baru saja, mode otomatis memilih Athens walau puncaknya gagal (lalu
   `periksa` STOP). Periksa `benar` dan `puncak_sesuai` **secara eksplisit**, bukan lewat potongan tuple.
3. Pesan STOP "Zona lain lebih cocok" perlu menyebut alasannya (minggu meleset atau jam puncak).

Dengan urutan baru (monkeypatch), mode eksplisit NY+7 di berkas reproduksi menjadi STOP, dan data Athens normal tetap OK.
Tes xfail ketat di `tests/test_cekdata_q9_review.py` akan lulus begitu perbaikan benar, dan tanda xfail-nya dihapus di PR
perbaikan.

### Q9-F2 (LOW) — teks ambigu menyebut "tidak ada celah"

`main()` mencetak "(tidak ada celah pasar untuk membedakannya)" untuk setiap seri. Di data Mei–September celah harian dan
akhir pekan lengkap; seri terjadi karena tidak ada minggu beda-DST. Usulan: bedakan dua sebab itu, misalnya "tidak ada
minggu di antara pergantian DST AS dan Eropa di rentang ini — export ulang dengan rentang yang mencakup Maret atau
Oktober–November". Perilaku (exit 1) sudah benar.

### Q9-I1 (INFO) — zona beraturan identik disebut ambigu

`--source-tz Europe/Helsinki` di data Athens → CATATAN "Ambigu … Europe/Athens". Benar secara teknis dan tidak mengubah
gerbang. Tidak perlu tindakan.

## 5. Bukti

- `tests/test_cekdata_q9_review.py`: **8 passed, 5 xfailed (strict)** (lokal, Linux, Python 3.13, ±26 s).
- `tests/test_cekdata.py` + `tests/test_cekdata_q1_kontrol_negatif.py` + `tests/test_diagnostik.py`: 55 passed di basis
  `a5a0c91` sebelum berkas review ditambahkan.
- Suite penuh di `a5a0c91`: 1821 passed, 4 failed, 5 skipped, 4 xfailed. Keempat kegagalan (API dashboard di
  `tests/realtime`) terjadi karena `web/quantlab/dist` belum dibangun di container baru, dan lulus setelah `npm run build`.
  Penyebabnya lingkungan, bukan C6.
- Paritas JS ↔ Python: 9 kasus, 420 trade. `check_secrets_tracked.py` OK, `check_dataset_commit.py` exit 0.
- Tidak ada perubahan di `xauusd/`, jadi fixture paritas web tidak perlu dibangkitkan ulang.

## 6. Dampak ke rencana

- **D-TZ (L2) tetap keputusan owner.** C6 membuat `cekdata` menolak zona yang jelas kalah. Q9-F1 menunjukkan penolakan
  itu masih bergantung pada cek jam puncak yang kasar, jadi keputusan D-TZ tertulis tetap penjaga utamanya.
- Usulan tugas baru **C7**: perbaiki Q9-F1 (dan Q9-F2), lalu review independen **Q10** oleh sesi lain dari penulis C7.
- Backtest diagnostik tetap **BLOCKED** (D-TZ, L5). Review ini tidak menambah atau mengurangi gerbang.
