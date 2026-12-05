# Phase 02B-ALT2-Q · Sepaul Research

**Verdict: NOT VERIFIED.** Arsip v1.0.0 dari commit `8a133f5bf704babc4633ed76afb4e9a85aa184ae` berhasil diunduh dan cocok dengan checksum ALT2 serta publisher. M1 berisi 2.032.041 candle dari 3 Januari 2021 23:05 hingga 1 Oktober 2026 14:56 pada basis waktu yang dinyatakan publisher. Audit mendapati nol timestamp invalid, misaligned, tidak berurutan, duplikat identik, konflik OHLC dan OHLC invalid. [S1 dan S2](phase_02b_alt2q/evidence.md) · [Ringkasan audit](phase_02b_alt2q/diagnostic_summary.json)

Riwayat publik hanya berisi satu commit di `main`. API publik mengembalikan daftar kosong untuk issues, pull requests dan Releases. Tidak ada tag atau skrip akuisisi dalam tree. Repositori organisasi satunya, `.github`, memuat profil dan aset. Portal menautkan satu laporan metodologis yang memberi HTTP 410 saat diminta. Metadata ZIP/CSV dan CFF mengidentifikasi produk publikasi, skema dan publisher. Broker, server, sumber quote asli, transformasi ekspor, dan izin redistribusi upstream tetap **NOT VERIFIED**. Inventaris resmi hanya menunjukkan arsip XAUUSD ini dan CSV H1. Rilis M1 resmi untuk 2020 dan November 2026 **NOT VERIFIED**. [S1–S4](phase_02b_alt2q/evidence.md)

Publisher menyatakan bar-open UTC, XAU/USD Spot Gold CFD OTC raw-spread ECN/STP, bid OHLC dalam USD, tick volume sebagai jumlah pembaruan quote, spread dalam points dan real volume nol. CSV menyimpan timestamp tanpa offset. Audit memakai UTC sebagaimana dinyatakan publisher. Konversi server asal, DST, point size, contract size, tick size dan pembentukan candle belum diverifikasi terhadap dokumen broker. Harga teramati memiliki hingga tiga desimal. [S1](phase_02b_alt2q/evidence.md)

## Return ekstrem dan candle datar

Satu absolute simple return di atas 2% pada 29 Januari 2026 15:27 UTC deklaratif, dengan interval 1 menit. Close-to-close −2,3261%, log return −2,3536%, open terhadap close sebelumnya +0,0132%, dan close terhadap open −2,3390%. Bar memiliki 2.940 tick yang dilaporkan. Agregasi OHLC lima M1 pada 15:25–15:29 cocok tepat dengan M5 native 15:25. Penjumlahan tick volume juga cocok pada 12.104. Reuters melaporkan penurunan emas tajam dari rekor pada tanggal itu. Validitas harga dan menit tepat pada feed asli tetap **NOT VERIFIED**. [Return ekstrem](phase_02b_alt2q/extreme_returns.json) · [Reuters](https://www.reuters.com/world/india/gold-extends-record-run-races-past-5400oz-2026-01-28/)

Dari 46 candle datar, nol candle datar menyamai close bar M1 yang tepat satu menit sebelumnya. Tidak ditemukan tick volume nol atau negatif, spread negatif atau real volume nonnol. Heuristik tersebut tidak memerlukan penandaan kandidat carry-forward pada snapshot ini. Aturan pengisian dan gate zero synthetic tetap **NOT VERIFIED** sampai tersedia log transformasi atau tick sumber. [Ringkasan audit](phase_02b_alt2q/diagnostic_summary.json)

## Draf pertanyaan kepada publisher

Kepada kontak pada CITATION.cff. Draf ini belum dikirim.

> Could you identify the original broker, server, symbol and account/feed tier for the XAUUSD v1.0.0 archive? If confidentiality applies, can you provide equivalent auditable evidence for an independent reviewer? Can you share the dated instrument specification, source timestamp convention and UTC/DST conversion, bar-open semantics, and extraction and aggregation code or a description?
>
> Could you provide the applicable broker agreement or a redacted authorization covering your CC BY 4.0 publication and downstream research and redistribution? Please identify any upstream conditions.
>
> Could you share the broker's effective-dated sessions, rollovers and holidays for January 2020 through November 2026, plus any feed incident log or gap reconciliation? How do you handle minutes without ticks and missing history? Is any interpolation, fill-forward, or reconstruction applied?
>
> Are there official January–December 2020 and November 2026 XAUUSD M1 releases? Can you provide pinned URLs and checksums and, if available, source quote evidence around 2026-01-29 15:25–15:30 UTC?
