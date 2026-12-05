# Phase 02B-ALT2 · Handoff untuk Independent Qualification QA

Branch `codex/phase-02b-alt2-public-datasets` berangkat dari `133ed6bd81b0cd3b5fabdf02aef5acf4ea172d50`. Runtime referensi `6410c619bb7219bf0172dfec108078dfc139a9c1`. Gunakan commit ALT2 yang memuat laporan ini sebagai candidate dan report SHA, lalu cocokkan dengan `head_sha` pada run workflow ALT2.

```bash
git clone --branch codex/phase-02b-alt2-public-datasets https://github.com/2013tib-droid/Xauusd.git
cd Xauusd
git rev-parse HEAD
git diff --name-status 133ed6bd81b0cd3b5fabdf02aef5acf4ea172d50 HEAD
python3.12 -m venv ../alt2-venv
source ../alt2-venv/bin/activate
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py
```

Untuk auditor yang memiliki hak penggunaan file eligible, jalankan perintah berikut dari checkout. Manifest mematok snapshot A/C dan SHA-256 B M5. Downloader memverifikasi hash sebelum memublikasikan file privat secara atomik, dengan cache berdasarkan checksum. M1 B dan probe D dikecualikan dari replay otomatis karena syarat akses. Gunakan direktori baru 0700 di luar Git.

```bash
umask 077
mkdir -p ../alt2-private ../alt2-replayed
python scripts/download_phase_02b_alt2.py ../alt2-private --budget-mib 500
PYTHONPATH=. python scripts/audit_phase_02b_alt2.py ../alt2-private ../alt2-replayed
for evidence in data_quality gaps consistency resampling actual_months; do
  diff -u "reports/phase_02b_alt2/$evidence.json" "../alt2-replayed/$evidence.json"
done
```

Status **NO QUALIFIED PROVIDER**. Prioritas QA adalah memverifikasi otoritas lisensi, menelusuri transformasi flat bar A dan broker sumber C, memperoleh kalender feed historis yang dapat ditanggal, mengklasifikasikan gap ≥5 menit, serta memperoleh sampel November 2026 yang sah. Perbandingan HistData perlu arsip yang sah dan kompatibel. Eksekusi tick memerlukan feed paired yang dapat diperoleh secara resmi. Tidak ada full target backfill, accepted export, merge atau perubahan engine. [Laporan akuisisi](PHASE_02B_ALT2_DOWNLOAD_REPORT.md) · [Kualitas raw](PHASE_02B_ALT2_DATA_QUALITY_REPORT.md) · [Rekomendasi](PHASE_02B_ALT2_RECOMMENDATION_REPORT.md) · [Workflow ALT2](../.github/workflows/phase-02b-alt2.yml)
