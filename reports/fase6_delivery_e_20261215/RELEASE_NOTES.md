# Catatan rilis kandidat Fase 6 · DRAF, tanpa tag

**Kandidat (RC) engineering:** main `5f17bab10745c31713286f3233167ffc75d9c3b6` (merge #110, 15 Des 2026 02:18 UTC).
**Rentang:** `1499640` (#104) → `5f17bab` (#110). **Tag:** tidak dibuat. **Rilis GitHub:** tidak dibuat.

Kandidat ini adalah titik integrasi engineering untuk Fase 6, bukan rilis produk. Ia **tidak** menyatakan
kesiapan trading, keuntungan, kelayakan data, izin pilot, izin backtest historis atau izin akses holdout.
[Usulan kebijakan rilis](../../docs/oss/RELEASE_POLICY.md) mensyaratkan persetujuan owner terpisah untuk tag,
catatan dan setiap artefak, serta QA independen pada SHA yang sama. Keduanya belum ada, jadi dokumen ini
berhenti di draf. Versi log (v1.7x) bukan versi produk.

## Isi kandidat

| PR | Merge | Isi | Status penerimaan |
|---|---|---|---|
| [#105](https://github.com/2013tib-droid/Xauusd/pull/105) | `3b24fc2` | Remediasi Q25 F1–F9 alat kualifikasi data (`xauusd/kualifikasi/`) | IQA sintetis PASS (#106, dipulihkan oleh #109). Terbatas pada fixture sintetis |
| [#107](https://github.com/2013tib-droid/Xauusd/pull/107) | `bc2d4f5` | P1-01 (READY terlambat ditolak) dan P1-02 (fase timeout dinilai pada deadline), kode `e9d430e` | FIX IMPLEMENTED / **PENDING INDEPENDENT REVIEW** |
| [#108](https://github.com/2013tib-droid/Xauusd/pull/108) | `60e6bd9` | MAS-A: OA-NAT-03 settle-before-pin, C1-11 restore lewat `.RESTORE_INCOMPLETE`, kode `2217108` | FIX IMPLEMENTED (sintetis) / **PENDING INDEPENDENT REVIEW + NATIVE** |
| [#109](https://github.com/2013tib-droid/Xauusd/pull/109) | `040ff55` | MAS-B: pemulihan IQA #106, bukti laptop 14 Des, pembungkus `tools/owner/l8_tanpa_agen.ps1` | Integrasi dokumen. Pembungkus baru uji kering, **belum native** |
| [#110](https://github.com/2013tib-droid/Xauusd/pull/110) | `5f17bab` | MAS-D: `python -m xauusd.riset` fail-closed, adaptor walk-forward `xauusd/riset/masukan.py`, matriks `configs/research_execution_matrix.json` | Sintetis. **PENDING IQA** isolasi holdout dan paritas adaptor. 0/11 sel riset READY |

## Perubahan perilaku yang perlu diketahui pengguna

- **Drive (low-storage):** objek baru kini menunggu metadata tenang (≥ 10 baca, ±5 dtk) sebelum pin pertama.
  Satu langkah versi `v→v+1` sebelum pin diterima, selain itu fail-closed. Restore menulis ke
  `<target>.RESTORE_INCOMPLETE` lalu rename. Sisa restore tak lengkap memblokir nama target yang sama.
- **Realtime L8:** READY yang tiba pada atau sesudah deadline startup ditolak `SDK_STARTUP_TIMEOUT`.
  Konstanta 150 ms, empat slot dan startup 10 dtk tidak berubah.
- **Riset historis:** entrypoint baru `python -m xauusd.riset` menolak berjalan selama gate terbuka.
  Tidak ada strategi, engine, sizing atau ambang yang berubah.
- Backtester M15 (`xauusd/engine.py`, strategi, metrik) dan port `web/` **tidak berubah** dalam rentang ini.
  Fixture paritas dibangkitkan ulang tanpa diff (lihat CHECKLIST).

## Batasan yang diketahui

- Semua bukti kode di atas berasal dari Linux cloud dan CI hosted (Linux + `windows-latest`). Runner Windows
  GitHub bukan laptop owner dan bukan bukti native.
- 8 dari 17 kriteria Fase 6 masih terbuka. Lihat [laporan delivery](../XAUUSD_FASE6_DELIVERY_E_20261215.md).
- Data historis NOT QUALIFIED. Phase 04 BLOCKED. Pilot NO-GO. Backup independen (B7) NOT ESTABLISHED.
  Profitabilitas UNKNOWN. Sinyal, paper, demo dan live trading tidak diotorisasi.

## Cara kembali

Kandidat tidak dideploy ke mana pun selain Pages (yang sudah mengikuti main). Kembali ke `bc2d4f5` atau
`1499640` cukup dengan worktree terpisah pada SHA itu. Jangan memindahkan atau menghapus apa pun di laptop owner.
