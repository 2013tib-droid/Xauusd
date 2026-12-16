# Progres 9 · Kesiapan akuisisi data historis berkualifikasi

Disusun 15 Des 2026 di laptop owner, kandidat `963f084573564c11e21d97a2a9579061353c1d53`. **Tidak ada
akuisisi, unduhan, ekspor, hash ulang, penghapusan cache, atau pembukaan holdout.** Inventaris
dicocokkan hanya lewat metadata berkas (nama, ukuran, waktu ubah).

## Status: BLOCKED · 0 dari 16 item checklist VERIFIED

Sumber status adalah `configs/historical_readiness.json` (Phase 04 historis BLOCKED): 2 REPORTED, 6 PENDING,
4 NOT_QUALIFIED, 4 BLOCKED.

## 1. Rekonsiliasi inventaris development (metadata, 15 Des 21:0x WIB)

| Berkas di `data/` | Ukuran 15 Des | Ukuran di laporan | Waktu ubah | Jendela | Status |
|---|---:|---:|---|---|---|
| `XAUUSD_M1_2020_2022.csv` | 64.954.883 | 64.954.883 (v1.75 T3) | 9 Des 23:05 | development | cocok; SHA `a5d935ee…` dari log, tidak di-hash ulang; D-TZ Athens DECIDED |
| `XAUUSD_M15_2020_2022.csv` | 8.843.658 | 8.843.658 (v1.75 T3) | 9 Des 23:05 | development | cocok; SHA `335d2db9…` dari log; **D-TZ M15 PENDING** |
| `XAUUSD_M15.csv` | 5.832.983 | — | 8 Des 22:19 | campuran validasi + holdout | **tersegel**, tidak dibuka |
| M5 | — | tidak ada | — | — | NOT_QUALIFIED; turunan M1 atau ekspor perlu keputusan |
| Tick GOLD cache MT5 | — | 1,34 GB biner, 2022-01…2026-12 (v1.75 T2) | — | campuran | hanya lewat API; Januari 2022 = batas cache teramati |

Tidak ada perubahan ukuran atau waktu ubah sejak 9 Des. Ini bukan bukti integritas isi.

## 2. Kesiapan ekspor development dengan batas tanggal eksplisit

`scripts/mt5_history_export.py` pada kandidat hanya mengenal tiga tahap persetujuan:

| Tahap | Kode persetujuan | Rentang | Masalah |
|---|---|---|---|
| Probe | `ACQUIRE-HISTORICAL-PROBE` | 5 menit pada `PILOT_DAYS` | `PILOT_DAYS` memuat 2023-03-13 (validasi), serta 2026-03-09 dan 2026-11-30 (**holdout**) |
| Pilot | `ACQUIRE-BOUNDED-PILOT` | 60 menit pada `PILOT_DAYS` | sama |
| Full | `ACQUIRE-2020-01-TO-2026-11` | seluruh 2020-01…2026-11 | mencampur validasi dan holdout (temuan v1.75 T3) |

**Temuan HIST-EXP-01 (baru, MEDIUM):** tahap Probe/Pilot menerima hari di jendela holdout. Alat ini tidak
boleh dipakai untuk akuisisi development sampai ada tahap `Dev` yang mengunci
`[2020-01-01T00:00Z, 2023-01-01T00:00Z)` di kode. Usulan spesifikasi untuk engineering cloud:

1. Kode persetujuan sendiri (mis. `ACQUIRE-DEV-2020-01-TO-2022-12`) dan `(start, end)` wajib sama persis
   dengan batas di atas. Zona harus UTC.
2. Pemeriksaan sesudah unduh: tidak ada stempel waktu ≥ 2023-01-01T00:00Z. Satu pelanggaran = gagal tanpa
   artefak.
3. Tes sintetis: rentang yang melewati batas satu milidetik ditolak, `PILOT_DAYS` di luar development ditolak
   untuk tahap Dev.
4. Review independen sebelum laptop menjalankannya.

## 3. Jalur legal provider independen untuk B19-2021

Ringkasan dari [PAKET-13B](../XAUUSD_B19_2021_PRICE_EVIDENCE_20261214.md) §2–3, tanpa pemeriksaan baru:

| Jalur | Hak penggunaan | Yang dibutuhkan | Status |
|---|---|---|---|
| Dukascopy JForex `IHistory` (resmi, bid/ask) | Paling jelas identitas sumbernya; TCU perlu dibaca owner | Akun demo Dukascopy milik owner, keputusan tertulis owner | Kandidat utama, PENDING owner |
| Dukascopy Historical Data Export manual, jendela 2 jam | Mungkin penggunaan pribadi non-komersial | Owner membaca TCU, unduhan manual tanpa otomasi | Kandidat cadangan, PENDING owner |
| Dukascopy datafeed otomatis | Dilarang tanpa izin tertulis Dukascopy | — | TIDAK SAH |
| Market Data Lab, mirror GitHub | Tanpa LICENSE | — | DITOLAK |
| Sepaul Research | CC BY 4.0, tapi broker hulu anonim | — | Tidak independen |
| EV Trading Labs, HistData | UNRESOLVED | akun / jawaban lisensi tertulis | BERHENTI |

Protokol pembandingan `configs/b19_2021_comparison_protocol.json` masih PROPOSED. Comparator masih HOLD
dan menunggu review independen delta v1.78.

## 4. Kapasitas lokal dan Google Drive

| Kebutuhan | Estimasi | Tersedia | Catatan |
|---|---|---|---|
| Historis lengkap 2020–2026 (tick + M1 + layer) | ≤ 60 GB (v1.75 T2) | C: 150 GiB bebas (15 Des) | cukup |
| Development saja (M1 + tick 2020–2022) | ±0,4–0,7 GB biner + CSV | sama | cukup |
| Google Drive | idem untuk cadangan | `free_bytes` lane A dari `inspect` malam ini, lihat [laporan eksekusi](README.md) §4 | Drive utama (Paket 8 B2). B7 NOT ESTABLISHED |
| OAuth Drive | grant asli ±17 Des 22:0x WIB, lane A ±21 Des (mode Testing, v1.75 T4) | — | **reauthorize sebelum 17 Des malam** bila grant asli masih dipakai |

## 5. Acquisition manifest (templat)

Setiap akuisisi berizin menghasilkan satu manifest di luar repo, di-hash, dan dicatat di log:

```json
{
  "mandat_id": "<kode mandat owner>",
  "tahap": "Dev",
  "jendela_utc": ["2020-01-01T00:00:00Z", "2023-01-01T00:00:00Z"],
  "sumber": {"provider": "XM MT5 | Dukascopy JForex", "server": "<tersamar>", "akun": "demo", "versi_alat": "<sha>"},
  "jenis": ["m1", "tick"],
  "sisi": ["bid", "ask"],
  "zona_sumber": "<D-TZ>",
  "berkas": [{"nama": "...", "byte": 0, "sha256": "...", "baris": 0, "awal_utc": "...", "akhir_utc": "..."}],
  "waktu_ekspor_utc": "...",
  "operator": "owner",
  "hak_simpan": "<keputusan tertulis>",
  "cek_batas": {"stempel_ge_2023": 0, "stempel_lt_2020": 0}
}
```

## 6. Prosedur kualifikasi (urutan, tidak dijalankan)

1. Manifest akuisisi + hash. Holdout tidak ikut.
2. `python -m xauusd.kualifikasi periksa-m1 --data <M1 dev> --zona <D-TZ> --mulai 2020-01-01T00:00:00Z --akhir 2023-01-01T00:00:00Z`.
3. `python3 -m xauusd.cekdata --data <M15 dev> --source-tz <D-TZ>` (R0-M15).
4. Agregasi M1→M5/M15 dengan status LENGKAP/PARSIAL/TERPOTONG, lalu bandingkan dengan M15 `335d2db9`.
5. Kalender §7 point-in-time (B3), tri-state BLACKOUT/CLEAR/UNKNOWN.
6. B19-2021 dibandingkan dengan protokol yang sudah APPROVED.
7. Perbarui `configs/historical_readiness.json` hanya dengan bukti yang direview.

## 7. Keputusan owner yang benar-benar dibutuhkan

1. D-TZ untuk M15 `335d2db9` (M1 sudah DECIDED).
2. M5: diturunkan dari M1 atau diekspor terpisah.
3. Tick 2020–2021: jalur sumber (tabel §3) dan hak simpannya, atau menerima bahwa tick development hanya 2022.
4. B19-2021: akun demo Dukascopy atau unduhan manual, plus persetujuan protokol dan toleransi.
5. Mandat tertulis akuisisi development sesudah tahap Dev direview.
6. Reauthorize OAuth Drive sebelum grant asli kedaluwarsa (±17 Des).
