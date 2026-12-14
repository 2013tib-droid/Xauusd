# Review independen F0 (B1) dan review ulang perbaikan B16

**Tanggal:** 9 Desember 2026. **Peninjau:** sesi Claude `016CYgmzg3ThuQuYrG1ULpz7`. Sesi ini **tidak** menulis
perbaikan F0 (`9515ce1`, sesi `…QFrQNP`) maupun perbaikan B16 (`02d3dc6`, sesi `…sra8i`).
**Objek:** `main` `d439f64`. **Lingkungan:** Linux cloud, Python 3.12.

Review ini memeriksa kode. Review ini tidak mengotorisasi akuisisi historis, Phase 04, pilot, atau trading apa pun.
Urutan TRADING_PLAN §8 tetap berlaku.

## Ringkasan

| Butir | Verdict peninjau | Sisa |
|---|---|---|
| F0 (B1) | **DITERIMA.** Perbaikan benar, setara dengan 03C M1, dan tidak membuka jalan pintas di celah yang tidak terjadwal. | — |
| B1 keseluruhan | Syarat terakhir terpenuhi → **CLOSED WITH LIMITATIONS** (F1, F2, INFO-1, INFO-2) | Disposisi akhir dicatat owner/engineering di log master |
| B16 MED-A, MED-B, MED-4, LOW | **DITERIMA.** Angka penulis terreproduksi. Probe independen 21/21 lolos dan membunuh 8/8 mutan peninjau. | Keputusan owner D-B16-1, D-B16-2, D-B16-3 (bukan cacat kode) |

## 1. F0 — 03B melanjutkan bukti stop sesudah penutupan terjadwal

**Perubahan** (`xauusd/research/replay.py`, `Execution.on_quote`): quote valid yang tidak memicu exit sekarang
memajukan `covered_until` dan `stop_covered_until` ke `stamp`.

**Analisis:**

- Cabang `else` hanya tercapai kalau `covered_until == stamp`, atau kalau interval `[covered_until, stamp]`
  **seluruhnya** tertutup penutupan yang sudah diketahui pada `stamp` (`MarketCalendar.covers` mewajibkan cakupan
  penuh dan `known_at <= as_of`).
- Pada kasus pertama, assignment ini no-op. Alasannya: `stop_covered_until >= covered_until`, dan bar yang
  berakhir sesudah `stamp` baru tersedia sesudah quote `stamp` (urutan close-sebelum-open di `Replay.feed`).
  Kursor juga tidak pernah mundur.
- Pada kasus kedua, perilakunya sama dengan `phase03c/execution.py` (M1: `p.covered = now`,
  `p.stop_covered_until = now`).
- STOP_GAP, TARGET_GAP, dan TIME_STOP tetap diperiksa lebih dulu, jadi quote buka kembali yang sudah melewati SL
  tetap keluar di harga quote.

**Uji:**

| Pemeriksaan | Hasil |
|---|---|
| `tests/test_phase_03bc_stop_remediation.py` + `scripts/b1_review` | 7984 passed, 13 xfailed |
| Mutan: perbaikan dicabut | 8 gagal (tertangkap) |
| Mutan: hanya `covered_until` dimajukan | 8 gagal (tertangkap) |
| Mutan: hanya `stop_covered_until` dimajukan | 6 gagal (tertangkap) |
| Probe baru: bar hilang tepat sebelum penutupan | `DATA_GAP` — tidak dilanjutkan diam-diam |
| Probe baru: penutupan baru diketahui sesudah buka kembali | `DATA_GAP` — point-in-time dihormati |
| Probe baru: kontrol (penutupan diketahui, bukti kontigu) | posisi lanjut, kedua kursor = waktu buka kembali |

Probe ada di `scripts/rereview_b1_b16/test_f0_rereview.py`.

## 2. B16 — review ulang perbaikan simulator akun USD 100

### Reproduksi angka penulis

| Perintah | Laporan penulis | Peninjau |
|---|---|---|
| `pytest tests/test_smallcap.py` | 96 passed | 96 passed |
| `SMALLCAP_QA_ROOT=$PWD pytest scripts/b16_review` | 124 passed | 124 passed |
| `pytest scripts/smallcap_qa` | 82 passed, 3 failed (usang) | 82 passed, 3 failed — tiga tes yang sama (P1 fuzz, P4, karakterisasi MED-5) |

### Probe independen (`scripts/rereview_b1_b16/test_b16_rereview.py`)

Oracle akun skalar ditulis ulang dari docstring `simulate.py` (kebijakan fixed, stress base), bukan disalin dari
kode vektornya.

| Probe | Yang dibuktikan |
|---|---|
| Oracle skalar per fold | Ekuitas akhir, jumlah eksekusi, dan streak per fold sama dengan akun baru USD 100. Kontinuitas sama dengan oracle atas seluruh aliran. |
| Independensi fold | Mengganti fold 0 dari semua menang menjadi semua kalah tidak mengubah **apa pun** di skor fold 1, termasuk bootstrap, untuk ke-12 arm. Kontinuitas berubah (kontrol). |
| Ruin tidak terbawa | Fold 1 tidak punya skip `RUINED` walau fold 0 ruin. Di kontinuitas, ruin terbawa. |
| Setara evaluasi terpisah | `fold_scoring[f]` identik dengan mengevaluasi unit fold `f` saja (3 fold, generator sintetis). |
| Skip hulu (3 alasan) | Disisipkan di tengah streak kalah dan di awal fold: ekuitas, eksekusi, streak, skip akun, DD, dan bootstrap tidak berubah. Penyebut naik tepat sebanyak unit skip. `fold_summary` konsisten. |
| Fold berisi skip saja | `NOT EVALUABLE`, 0 eksekusi, laporan Markdown tetap terbentuk (tidak crash). |
| CSV sel kosong | Round-trip `write_csv` → `load_csv` menghasilkan digest identik dan lolos validasi. |
| Validasi | 10 variasi unit skip cacat ditolak. Fold mundur dan segmen yang menyeberang fold ditolak. Skip `EXPOSURE_CAP` di dalam posisi terbuka diterima, tetapi trade yang tumpang-tindih tetap ditolak. |

**Mutan peninjau** (ditulis peninjau, dijalankan terhadap probe di atas):

| Mutan | Probe peninjau |
|---|---|
| G1 skor fold tanpa reset (seluruh aliran) | DIBUNUH (8) |
| G2 penyebut skip tanpa skip hulu | DIBUNUH (4) |
| G3 unit skip boleh membawa nights/censored | DIBUNUH (2) |
| G4 segmen boleh menyeberang fold | DIBUNUH (1) |
| G5 fold boleh mundur | DIBUNUH (1) |
| G6 `fold_summary.opportunities` dihitung dari eksekusi | DIBUNUH (3) sesudah probe ditambah. Tes penulis juga menangkap (1); probe B16 lama **tidak** |
| G7 unit skip dianggap menutup posisi | DIBUNUH (1) |
| G8 fold berikutnya mulai dari ekuitas akhir fold sebelumnya | DIBUNUH (4) |

### Catatan (bukan cacat)

- **N1.** `scripts/b16_review` tidak menangkap G6 (ringkasan lintas fold). Celahnya ada di probe lama, bukan di
  kode. Probe di direktori ini menutupnya.
- **N2.** Tiga tafsiran tetap menunggu owner, dan kode sudah menandainya dengan jujur: D-B16-1 (aturan agregasi
  probabilitas lintas fold — saat ini `TIDAK DIHITUNG`), D-B16-2 (pemetaan alasan 03C ke tiga kategori skip),
  dan D-B16-3 (urutan skip hulu → RUINED → MIN_LOT → MARGIN). Ketiganya keputusan spesifikasi, bukan bug.
- **N3.** Semua angka simulator tetap SINTETIS. Review ini tidak menghasilkan dan tidak menilai probabilitas
  profit atau risk of ruin.

## Cara mengulang

```bash
python3 -m pytest -q -p no:cacheprovider scripts/rereview_b1_b16          # 24 passed
IQA_CANDIDATE_ROOT=$PWD python3 -m pytest -q -p no:cacheprovider \
    tests/test_phase_03bc_stop_remediation.py scripts/b1_review           # 7984 passed, 13 xfailed
```
