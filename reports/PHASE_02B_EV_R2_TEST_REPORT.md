# Phase 02B-ALT2-R2 · Regresi dan reproduksi

**Engineering kontrol lulus secara lokal. Agregasi EV M1: NOT VERIFIED.**

| Pemeriksaan | Hasil |
|---|---|
| `bash scripts/test_phase_02b_sq.sh` | 161 pytest lulus. Subset 12, 6, dan 14 lulus. Dataset guard, paritas Python/JS, rebuild fixture byte-identik dan Pages build lulus. |
| `python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py` | 50 pytest lulus, termasuk 3 regresi R2. |
| Rebuild diagnostik publik pada dua direktori privat | JSON identik, SHA-256 `2e52c2e618f20cd5ba0f87e19b4b0d919405e7f4cc7f5a4ecacd31a33b82d0f8`. |
| Snapshot kontrol | Sepaul M1 2023 bid dan kontrol lintas sumber pada native M5. Gate M1 EV belum diuji dengan input EV. |

Dependensi Python mengikuti `requirements-data.txt` dalam venv terpisah. Runtime lokal Python 3.12.14, pandas 3.1.2, NumPy 2.5.5 dan Node 24.22.3. Workflow repo menggunakan Python 3.12 dan Node 22. Peringatan deprecation pandas berasal dari baseline. Perubahan terbatas pada tooling diagnostik, tes, laporan dan penambahan tes/checksum pada workflow yang sudah ada. [Workflow](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-alt2q.yml)

| Bucket UTC | Lengkap, kontrol Sepaul bid | Incomplete yang dikecualikan oleh as-of |
|---|---:|---:|
| M5 | 70.062 | 478 |
| M15 | 23.004 | 527 |
| H1 | 5.363 | 526 |
| H4 | 1.270 | 323 |

Pemeriksaan mencakup timestamp ketersediaan sama dengan close bucket, pengulangan rebuild exact, prefix bulanan dan satu menit sebelum tutup bucket awal, serta lookup as-of yang hanya mengambil candle lengkap. Fixture dua sisi menguji satu menit hilang untuk tiap timeframe. Pengujian baseline juga mengecek ketersediaan sebelum/pada close dan pemilihan filter saat bucket berikutnya incomplete. Aggregator diagnostik menandai bucket incomplete untuk inspeksi, sedangkan join mengecualikannya dari fitur. Jumlah bucket di tabel memakai seluruh menit UTC per bucket dan merupakan kontrol konservatif tanpa pengecualian kalender EV. [Resampler baseline](../scripts/audit_phase_02b_alt2.py) · [Tes R2](../scripts/test_phase_02b_ev_r2.py)

## Reproduksi

Simpan raw di luar pohon Git. Untuk mereproduksi kontrol aktual, blok di bawah menggunakan arsip Sepaul pinned dan produk M5 publik. Untuk menjalankan audit M1, tambahkan `--ev-zip /path/private/evtradelabs-data-2026-12-02.zip`. Hasil privat mencakup diagnostik, ledger gap berstatus UNKNOWN hingga direkonsiliasi dengan bukti, serta kandidat sampel tick. [Register bukti](phase_02b_ev_r2/evidence.md)

```bash
python -m scripts.audit_phase_02b_ev_r2 \
  --sepaul /path/private/C.zip \
  --ev-public-m5 /path/private/ev-public-m5-2023.json.gz \
  --output /path/private/ev-r2-diagnostics
python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py
```
