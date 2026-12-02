# Phase 02B-ALT2 · Verifikasi

Baseline laporan `133ed6bd81b0cd3b5fabdf02aef5acf4ea172d50`. Runtime referensi `6410c619bb7219bf0172dfec108078dfc139a9c1` digunakan untuk pemeriksaan diff di script regresi. Verifikasi lokal mencakup 161 tes Python baseline, 68 kasus JavaScript, 9 parity cases, 420 trade, 487 fill, 30.000 bar M15 sintetis, golden regeneration byte-identical, dataset commit guard dan build Pages. Tes ALT2 mencakup file ZIP malformed, budget, cache, checksum mismatch, interrupted download, duplicate conflict dan boundary/incomplete resampling. Workflow push ALT2 memverifikasi exact head dan mengunggah arsip tracked source-only setelah tes.

```bash
python3.12 -m venv ../alt2-venv
source ../alt2-venv/bin/activate
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py
git diff --exit-code -- web/tests/
```

Script regresi yang sudah ada dipakai untuk menjalankan ulang tes pada ALT2. Halaman Actions ALT2 menyediakan status eksekusi dan paket untuk commit yang dipilih. [Workflow ALT2](../.github/workflows/phase-02b-alt2.yml)
