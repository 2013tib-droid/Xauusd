# Memo keputusan owner: arah riset strategi

25 Des 2026 · Tahap: [TRADING_PLAN §8](../../docs/TRADING_PLAN.md) langkah 1 · Sumber: [hasil run ulangan, #217 `fd20185`](https://github.com/2013tib-droid/Xauusd/blob/fd20185a7da0f7f603ca97e463b901404a01a33f/reports/riset_diagnostik_m15_20261223/HASIL_RUN_ULANGAN_20261225.md), **masih menunggu review independen**

## 1. Fakta

Tidak ada strategi yang lolos §8 di `biaya_stress`:

| Strategi | Trade ≥ 200 | PF ≥ 1,3 | DD ≤ 15% | E > 0,15R |
|---|---|---|---|---|
| breakout | 49 ✗ | 0,47 ✗ | 7,2% ✓ | −0,201R ✗ |
| trend | 152 ✗ | 0,50 ✗ | 19,7% ✗ | −0,282R ✗ |
| smc | 51 ✗ | 0,39 ✗ | 11,0% ✓ | −0,262R ✗ |

Di trend, 235 setup dilewati karena lot minimum. Data 2020–2022 sudah dipakai dua kali (#208, #217).

## 2. Dampak

- Forward test demo strategi (§8 langkah 2) **tidak terbuka**.
- [Pilot 05C](../../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md) hanya merekam tick, tanpa sinyal atau order, jadi secara teknis tidak bergantung pada strategi yang lolos. Namun owner [menahannya 24 Des](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-8037611695) sampai pertanyaan strategi terjawab. Memilih A atau B tidak otomatis membukanya.

## 3. Opsi A: berhenti riset strategi

- **Untung:** waktu riset bisa dialihkan ke pilot, dan peluang lolos karena kebetulan tidak bertambah.
- **Rugi:** §8 berhenti di langkah 1. Tidak ada jalur ke demo strategi atau live.

## 4. Opsi B: catat tiga ide untuk backlog pasca-freeze

Belum ada bukti satu pun ide ini menguntungkan. Ketiganya di luar S01–S05.

| Hipotesis | Data | Mengapa bukan setelan ulang |
|---|---|---|
| **Pascarilis:** arah reaksi berita berlanjut setelah blackout §7 | Kalender historis terverifikasi (B3, belum ada), M15 | Pemicunya jadwal rilis, bukan pola harga. Sampel mungkin di bawah 200 |
| **Antarpasar:** emas terlambat mengikuti gerak DXY/US10Y | M15 DXY dan US10Y yang sinkron, belum ada | Sinyal dari pasar lain |
| **Jam tetap:** ada arah berulang di sekitar London PM fix | M15 dengan zona waktu terbukti | Pemicunya jam, tanpa range (beda dari S04) |

- **Untung:** menguji sumber informasi baru.
- **Rugi:** perlu data baru, dan makin banyak ide diuji, makin besar peluang lolos karena kebetulan. Lot minimum tetap membatasi.

## 5. Rekomendasi: B, terbatas

Hasil ini menolak tiga setup, bukan semua hipotesis, dan mencatat ide tidak membuka data atau pekerjaan selama freeze. Usulan batasnya: satu uji per ide, dengan aturan ditulis sebelum data dibuka. Bila semuanya gagal, pilih A.

**Jawaban owner:** ☐ A, berhenti · ☐ B, catat tiga ide di backlog
