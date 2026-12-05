# Phase 02B INT-CAL — paket QA independen

Kandidat yang diaudit: `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9` (`codex/phase-02b-int-cal`).
Laporan: [`reports/PHASE_02B_INT_CAL_IQA_REPORT.md`](../../reports/PHASE_02B_INT_CAL_IQA_REPORT.md).

Tes di folder ini **bukan** bagian dari `tests/` repo dan tidak ikut `pytest tests/`:
mereka mengimpor `tools.phase02b_int_cal`, yang tidak ada di `main`. Tes dijalankan
terhadap checkout kandidat yang ditunjuk `INTCAL_CANDIDATE_ROOT`.

| Berkas | Isi |
|---|---|
| `iqa_support.py` | Pembangun fixture sintetis dan replay dua engine, ditulis untuk audit ini |
| `js_replay.mjs` | Menjalankan `web/js` kandidat (tidak diubah) pada CSV handoff |
| `test_iqa_calendar_evidence.py` | Pemalsuan status, hash, identitas, cakupan, konflik, DST, libur, penyamaran sintetis |
| `test_iqa_gaps_aggregation.py` | Klasifikasi gap, duplikat/urutan, M1→M5/M15 vs referensi pandas, look-ahead, prefix |
| `test_iqa_engine_compat.py` | Python & JS lewat handoff asli: carry lintas closure, gap, gate risiko, pending exit, prefix, determinisme, strategi resmi |
| `test_iqa_safety_integration.py` | CLI tanpa jalur produksi, tanpa tulis berkas, namespace, impor, gate tidak berubah |
| `mutate.py` | 21 mutasi sementara, tiap mutasi di worktree buangan |
| `run_iqa.sh` | Reproduksi lengkap (regresi + IQA; `MUTATE=1` untuk mutasi) |
| `evidence/` | Keluaran mentah yang dirujuk laporan |

```bash
python3.12 -m venv /tmp/iqa && /tmp/iqa/bin/pip install -r requirements-data.txt
bash qa/phase02b_int_cal_iqa/run_iqa.sh /tmp/iqa/bin/python /tmp/iqa-work        # ±2 menit
MUTATE=1 bash qa/phase02b_int_cal_iqa/run_iqa.sh /tmp/iqa/bin/python /tmp/iqa-mut  # ±25 menit
```

Semua data sintetis, dibangkitkan di direktori sementara. Tidak ada data broker, dan
tidak ada klaim profitabilitas.
