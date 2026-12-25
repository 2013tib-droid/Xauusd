# Kode H1: peta aturan, tafsir, dan daftar periksa run

25 Des 2026 · Langkah 3 §6 dari [rencana yang TERKUNCI pada `5395e35`](RENCANA_RISET_STRATEGI_BARU.md) · Status: **DRAFT, menunggu review independen dan kalender U3** · Diuji dengan data sintetis saja. Tidak ada data harga asli yang dibuka, dan tidak ada run.

Dokumen ini tidak menambah atau mengubah aturan. Bila berbeda dengan rencana, rencana yang berlaku.

**Ada dua kode untuk langkah ini.** Sesi lain menulis [#222](https://github.com/2013tib-droid/Xauusd/pull/222) secara terpisah. Keduanya dijalankan pada data dan kalender acak yang sama, dan 2.628 trade di 16 kombinasi identik. Hanya satu yang boleh di-merge, dan owner yang memilih. #222 lebih lengkap: ia ikut memeriksa urutan run §4.2 dan mem-port aturan jam ke JS.

## 1. Letak aturan di kode

| Aturan rencana | Kode |
|---|---|
| Sinyal, arah, ambang \|M\|, SL, TP, bias, bar sinyal yang hilang (§2.1, §2.3) | `xauusd/riset_h1/strategi.py` |
| Entry hanya di bar 15.15 London | Kolom `entry_due`, diperiksa `xauusd/engine.py` |
| Tutup 23.45 WIB dan 16.45 London (H1-T6), termasuk bila bar-nya hilang | Kolom `exit_due`, alasan exit `jam_tutup` di `xauusd/engine.py` |
| Tanda `tutup_terlambat` | `tandai_terlambat` di `xauusd/riset_h1/uji.py` |
| Hari libur, 24 dan 31 Des, blackout §7 | `xauusd/riset_h1/kalender.py` |
| Periode tahap, larangan 2020–2022, pemanasan 30 hari (§3) | `xauusd/riset_h1/penjaga.py` |
| Risiko 0,5%, akun $10.000, `biaya_stress`, kriteria §8 (§4.1, §5) | `xauusd/riset_h1/uji.py` |
| Berhenti bila SHA tidak cocok atau `cekdata` memberi JANGAN LANJUT (§6) | `xauusd/riset_h1/cli.py` |

- Partial, breakeven, batas gap, rem risiko, sizing dan urutan exit memakai engine yang sudah ada.
- Perubahan di engine hanya dua kolom opsional itu. Strategi lama tidak mengisinya, dan fixture paritas tidak berubah.
- H1 **tidak** didaftarkan di `REGISTRY`, jadi tidak muncul di `xauusd.run`, `xauusd.diagnostik` atau situs web. Ketiganya tidak punya penjaga tahap yang baru. Karena itu kedua kolom tersebut belum ada di port `web/js`.

## 2. Menunggu U3

Kalender resmi belum diizinkan diunduh (§6 langkah 2b). Satu-satunya kalender di repo adalah `tests/fixtures_riset_h1/kalender_sintetis.json`, dan tanggalnya dikarang.

`KALENDER_SHA256` di `kalender.py` masih `None`. Selama begitu, perintah `run` berhenti sebelum membuka berkas data. Sesudah U3 disusun: isi SHA-256-nya, review isinya, lalu laporkan jumlah hari yang dilewati dengan perintah ini, yang tidak membaca data harga:

```bash
python3 -m xauusd.riset_h1 hari --kalender <berkas U3>
```

## 3. Tafsir yang perlu diperiksa reviewer

Rencana tidak menulis rinciannya, atau dua kalimatnya bisa dibaca berbeda. Yang dipilih:

| # | Hal | Yang ditulis di kode | Alasan |
|---|---|---|---|
| 1 | TP "1,5 × jarak SL" | 1,5 × (jarak SL + slippage), dari harga entry | Rumus `plan_entry` sejak #209. Di `biaya_stress` TP menjadi $0,15 lebih jauh. Tanpa slippage di rumus, RR selalu di bawah 1,5 dan semua setup tertolak. |
| 2 | Breakeven di 1R | SL pindah hanya bila bar itu menyentuh 1R **dan** tutup di sisi untung dari level breakeven (entry + komisi + slippage) | Perilaku engine di #217, yang diminta §2.1 |
| 3 | Blackout untuk H1-T6 | Jendelanya tetap sampai 23.45 WIB | §2.1 menulis satu jendela, dan §2.3 menulis H1-T6 "sama persis" selain jam tutup |
| 4 | Berkas berisi bar di luar tahap | Ditolak seluruhnya, bukan dipotong | §6, "Berhenti dan lapor" |
| 5 | Pemanasan 30 hari | Dihitung dari tanggal awal tahap, bukan dari bar pertama | §2.1, "pertama tiap tahap" |
| 6 | Acara Ketua Fed yang mendadak **dan** tanpa jam mulai | Dilewati | Dua kalimat §2.1 bertabrakan. Yang dipilih yang lebih ketat. **Di sini berbeda dengan #222**, yang tidak melewatinya. |
| 7 | `tutup_terlambat` bila bar pengganti dibuka di seberang SL atau TP | Tetap ditandai. Harganya mengikuti urutan exit. | Posisinya memang terbuka melewati jam tutup |
| 8 | "Tepat di ambang diterima" untuk \|M\| | Toleransi 1e-9 | Sama dengan batas gap. Hanya menutup pembulatan float. |

## 4. Daftar periksa sesudah run

Diminta §4.2, dan berlaku sama untuk hasil lolos dan gagal. Pemeriksanya bukan pelaksana run.

- [ ] Izin tertulis owner menyebut strategi, tahap, SHA kode dan SHA data yang sama dengan manifest.
- [ ] Urutannya sesuai §4.2: H1-T6 hanya sesudah H1 lolos, dan satu calon saja di validasi dan holdout. Kode tidak memeriksa urutan ini.
- [ ] `rencana_sha`, `kalender_sha256` dan `load_stats` di manifest benar, dan `xauusd_dirty` bernilai false.
- [ ] Bar pertama dan terakhir ada di dalam tahap.
- [ ] `verify` COCOK.
- [ ] Minimal 10 trade dihitung ulang dengan tangan dari data: jam entry, arah, SL, TP, harga dan alasan exit. Ambil BUY dan SELL, musim panas dan dingin, serta semua yang bertanda `tutup_terlambat`.
- [ ] Minimal 10 hari tanpa trade diperiksa alasannya, termasuk libur dan blackout.
- [ ] Jumlah sinyal sama dengan jumlah trade ditambah semua yang dilewati.
- [ ] Putusan diambil dari `biaya_stress` saja, dengan angka yang belum dibulatkan.
- [ ] Laporan memuat semua keterangan §4.1, jumlah `tutup_terlambat`, dan sisa celah §2.1.
- [ ] Baris catatan percobaan §4.3 diisi, termasuk bila run gagal atau berhenti di tengah.
