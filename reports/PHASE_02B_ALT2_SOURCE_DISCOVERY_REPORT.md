# Phase 02B-ALT2 · Penemuan sumber XAUUSD

Target penelitian mencakup 83 bulan dari 1 Januari 2020 sampai 1 Desember 2026 eksklusif, UTC. Pilot memprioritaskan Maret 2023, Maret 2020, November 2026 dan Desember 2022, kemudian November 2021, November 2024, Maret 2025 dan Maret 2026.

| Kandidat | Temuan yang dapat diuji |
|---|---|
| A · Market Data Lab | Git tree pada `9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7` berisi CSV M1 bulanan per sisi, Januari 2010–Oktober 2026. Tidak ada arsip November 2026 di tree tersebut. GET berhasil dan 16 blob cocok dengan Git tree. |
| B · EV Trading Labs | Katalog menyebut JSON gzip tahunan untuk M1/M5/M15/H1/H4/D1. M1 dan tahun berjalan ditetapkan sebagai akses akun. Sampel publik 2023 M5 berhasil. |
| C · Sepaul Research | Tree `8a133f5bf704babc4633ed76afb4e9a85aa184ae` memuat ZIP M1/M5/M10/M15/M30/H1 serta CSV H1 terpisah. ZIP beserta checksum yang dipublikasikan tersedia. |
| D · dukascopy-node | Tool akuisisi. Versi 1.46.4 memuat endpoint legacy; versi npm 1.51.1 membangun URL `jetta.dukascopy.com/v1` untuk candle dan tick. Kedua kanal diuji lewat GET. |

[Inventori sumber](phase_02b_alt2/source_inventory.json) · [Market Data Lab](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7) · [EV Trading Labs](https://evtradelabs.com/data) · [Sepaul Research](https://github.com/sepaulresearch/market-datasets/tree/8a133f5bf704babc4633ed76afb4e9a85aa184ae) · [dukascopy-node](https://www.dukascopy-node.app/instrument/xauusd)
