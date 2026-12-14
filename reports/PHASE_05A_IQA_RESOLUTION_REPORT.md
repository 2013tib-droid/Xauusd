# Phase 05A IQA Resolution Report

Kandidat yang direproduksi adalah 683fff5f110711e3f5650255bc272f48b9320c80. Reproduksi menjalankan route, journal, dan adapter sintetis/stub lewat entry point aplikasi. Perubahan kode ditujukan pada kegagalan yang terbukti. [Output kandidat asli](phase_05a_iqa/reproduction-original.log)

| Klasifikasi | Reproduksi | Resolusi |
| --- | --- | --- |
| Confirmed defect | BUY dan SELL tetap actionable saat spread melampaui batas, executable price bergeser, atau SL/TP tersentuh. Quote yang kembali ke harga sebelumnya masih menampilkan keputusan lama actionable. | Validasi quote terhadap spread/ATR v1, bracket, dan anchor entry. Persist hasil invalidasi dalam checkpoint yang direkonstruksi dari event. |
| Confirmed defect | Heartbeat di boundary, spread boundary terlalu besar, atau quote masih di bracket dengan planned loss di atas budget tetap mengizinkan aksi. | Wajib quote pasar dan penerimaan di boundary, lalu validasi bracket, spread dan loss dari stop, lot, slippage dan komisi yang sudah disetujui. |
| Confirmed defect | Sequence desimal 2, 5, 10 di timestamp yang sama memakai urutan leksikal, sehingga open/close dan quote terakhir keliru. | Urutkan sequence desimal secara numerik dan pertahankan string asli untuk identitas/dedup. |
| Confirmed defect | Jam mundur meninggalkan quote fresh yang tetap usable. Heartbeat setelah reopen dapat memanfaatkan quote dari sebelum atau selama closure. | Fault menurunkan trust pada quote. Reopen memerlukan quote dari interval open yang berkesinambungan. |
| Confirmed defect | Checkpoint JSON rusak/berbentuk salah dan projection rusak menghasilkan 500 atau membiarkan route koleksi tetap 200. | Validasi checkpoint pada semua route data. Kembalikan 503 untuk storage/schema rusak, tanpa nilai internal pada error. |
| Confirmed defect | Projection dengan ID yang diubah lolos startup reconciliation meski cursor API bergeser. | Bandingkan ID projection berurutan saat replay. |
| Confirmed defect | Salah ketik filter dan nilai filter berulang diam-diam dipakai sebagai query yang lebih luas atau memakai nilai terakhir. | Tolak parameter koleksi tak dikenal atau berulang dengan 422. |
| Confirmed defect | Stub metadata MT5 tanpa field, metadata boolean, XAG atau quote currency salah, serta tick malformed menghasilkan exception tidak terkontrol atau instrumen salah diterima. | Validasi XAU/USD, tipe data broker, dan timestamp. Konversi tick malformed menjadi fault operasional yang aman. |

## False positive dan perilaku yang sesuai

- Market time di masa depan terhadap received time sudah ditolak kandidat asli. Quote late lintas watermark dan quote delay transport lebih dari 5 detik sudah ditolak. Retest mempertahankan perilaku tersebut.
- Quote berbeda dengan sequence asli berbeda tetap diproses saat market timestamp sama. Konflik harga untuk identitas yang sama sudah memicu audit fault pada kandidat asli.
- Availability lewat boundary dan ENTRY_BOUNDARY_MISSED merupakan semantik v1. Angka rasio penolakan fixture adalah bukti batas kontrak riset.
- BUY yang bertentangan dengan SELL dari strategi lain merupakan dua keputusan penelitian. S05 memakai arbiter v1 pada series sendiri. Kedua arah dapat muncul pada waktu yang sama.

## Kompatibilitas dan diff

Freeze berbasis baseline tetap melarang perubahan pada tree yang disetujui. Phase 02B guards, strategi v1, file riset, dan fixture golden diuji kembali. Seluruh 434 kasus regresi dipertahankan. Satu stub MT5 lama menambahkan field currency_base agar menyerupai respons broker, dengan assertion awal tetap berlaku.

Manifest jurnal v2 menandai perubahan cara replay merekonsiliasi sequence dan eligibility. Jurnal original tetap dapat dibaca sebagai arsip. Writer v2 memerlukan database baru. History menyimpan record publikasi dari jurnal masing-masing. OpenAPI 1.1.0 menambah eligibility_reason dan validated_entry_price pada latest saja. [Kontrak API](../docs/PHASE_05A_API_SPEC.md)

Workflow memublikasikan exact diff binary/full-index dari kandidat asli ke SHA yang diuji beserta kedua SHA. [Diff di GitHub](https://github.com/2013tib-droid/Xauusd/compare/683fff5f110711e3f5650255bc272f48b9320c80...codex/phase-05a-iqa.diff) · [Actions branch IQA](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-iqa)
