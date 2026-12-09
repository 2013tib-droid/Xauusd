# Tugas owner yang benar-benar butuh laptop Windows + MT5 XM — v1.26

**Tanggal:** 9 Desember 2026. **Dasar:** [laporan engineering v1.26](XAUUSD_ENGINEERING_V126.md).

Hanya pekerjaan yang **tidak bisa** dikerjakan dari cloud. Semuanya baca-saja: tidak ada order, tidak ada sinyal,
dan tidak ada data mentah yang dikirim ke GitHub. Keputusan tertulis (D-…) dikumpulkan terpisah di lembar keputusan
owner (PR #47, belum di-merge). Urutan TRADING_PLAN §8 tetap: backtest → demo → live 0,25% → risiko penuh.

Siapkan dulu: `git pull` di folder repo (cabang `main` sesudah PR v1.26 di-merge), lalu
`py -3.12 -m pip install -r requirements-data.txt`.

## L1 — Publikasikan revisi `cekdata` lokalmu (DATA-01) · 5–10 menit

Revisi heuristik "puncak sesi New York" yang kamu jalankan belum ada di GitHub, jadi verdict BOLEH LANJUT-mu belum
bisa direproduksi. Push apa adanya ke cabang baru (jangan ke `main`):

```powershell
git checkout -b owner/cekdata-revisi
git add xauusd/cekdata.py tests/test_cekdata.py docs/DATA.md tests/mt5_palsu.py
git commit -m "cekdata: revisi heuristik sesi (versi yang dipakai owner 9 Des)"
git push -u origin owner/cekdata-revisi
```

v1.26 juga mengubah `xauusd/cekdata.py` (kandidat zona `NY+7`, tampilan jam server). Kalau Git melaporkan konflik,
**jangan diselesaikan sendiri**: push cabangmu dari commit sebelum `git pull`, dan engineering yang menggabungkan.

## L2 — Pilih zona waktu dengan bukti · 5 menit

```powershell
py -3.12 -m xauusd.cekdata --data data\XAUUSD_M15.csv | Tee-Object data\cek_zona.txt
```

Tanpa `--source-tz`, `cekdata` kini membandingkan `NY+7` (konvensi broker "NY close", DST tanggal AS) dengan
`Europe/Athens` dan zona lain. Kirim tabel "Perbandingan zona waktu". Kalau `NY+7` punya 0 minggu meleset dan
`Europe/Athens` ±4 per tahun, server XM mengikuti NY close dan `NY+7` lebih tepat. Keputusan tetap milikmu (D-TZ);
`Europe/Athens` yang sudah kamu pilih tetap sah dengan catatan ±4 minggu/tahun bergeser 1 jam.

## L3 — Verifikasi candle 29 Jan 2026 17:15 server (DATA-02) · 10–15 menit

Langkah tetap seperti [kesiapan historis](XAUUSD_HISTORICAL_VALIDATION_READINESS.md) §4: O/H/L/C bar itu dan dua bar
di kiri-kanan, M1 di jam yang sama, tangkapan layar, kalender berita hari itu. Jangan ubah atau hapus data.
Bar ini ada di periode holdout, jadi verifikasi ini hanya soal kualitas data, bukan hasil strategi.

## L4 — Export spesifikasi Standard dan Micro (B4, B4b, H4) · 15 menit

Login ke akun **demo** yang bersangkutan di MT5, lalu:

```powershell
py -3.12 -m pip install MetaTrader5
py -3.12 tools\owner\export_mt5_symbol_spec.py --out "$env:USERPROFILE\xauusd_evidence\ultralow" --all
# ganti login ke akun demo Micro, lalu:
py -3.12 tools\owner\export_mt5_symbol_spec.py --out "$env:USERPROFILE\xauusd_evidence\micro" --all
```

`--all` mengekspor setiap simbol emas yang terlihat (`GOLD.i#`, `GOLDmicro`, …) ke berkas terpisah. Berkasnya
tidak memuat login, nama, email, atau server. Kirim semua `mt5_symbol_spec_*.json` dan baris `SPEC_EXPORTED … checks=…`
dari layar. Perhatikan kode cek:

| Kode | Artinya |
|---|---|
| `ACCOUNT_CURRENCY_NOT_USD:USC` | Akun cent: angka terminal dalam sen. Simulator menghitung dalam USD, jadi perlu konversi ×0,01 yang ditinjau. |
| `MARGIN_MODEL_MISMATCH` | Margin terminal beda > 1% dari model simulator. Spec belum boleh dipakai sampai dijelaskan. |
| `TICK_VALUE_MISMATCH` | Tick value tidak sama dengan kontrak × tick size. |
| `*_UNCHECKED` | Data untuk cek itu tidak ada; bukan lolos. |

Komisi, slippage, dan swap tetap harus dari dokumen broker (C1). Tanpa itu spec tetap `qualified: false`.
Setelah ada export, cek kelayakan modal (aritmetika, bukan backtest):

```powershell
py -3.12 -m xauusd.smallcap.kelayakan --profile "$env:USERPROFILE\xauusd_evidence\ultralow\smallcap_spec_GOLD.i_.draft.json" --equity 100 --price 3750
```

## L5 — Backtest diagnostik reproducible 2020–2022 · 10 menit

Hanya setelah L2 dan L3. Satu perintah, jendela development saja (`--until` sesudah 2023-01-01 ditolak):

```powershell
py -3.12 -m xauusd.diagnostik --data data\XAUUSD_M15.csv --source-tz Europe/Athens
py -3.12 -m xauusd.diagnostik --data data\XAUUSD_M15.csv --verify data\diagnostics\<folder>\manifest.json
```

Pakai zona hasil keputusan L2. Kirim `manifest.json` dan `ringkasan.txt` dari `data\diagnostics\<folder>\`.
**Jangan kirim CSV-nya.** Hasilnya diagnostik: blackout berita tidak diterapkan, tidak boleh dipakai memilih
strategi atau mengubah parameter, dan bukan Phase 04. Kalau `cekdata` berkata JANGAN LANJUT, perintah ini berhenti
sendiri; itu hasil yang sah, laporkan apa adanya.

## L6 — Google Drive OAuth native · ± 1 jam

Ikuti [runbook OAuth](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md) dari awal. Yang dibuktikan: instalasi DPAPI native,
login sekali, unggah arsip uji kecil ke folder privat, lalu verifikasi baca-ulang. Kirim keluaran status (tanpa
token, tanpa `client_secret`). Credential dan data mentah **tidak pernah** masuk Git; sejak v1.26 check wajib `uji`
menolak berkas kredensial yang dilacak.

## L7 — Pilot realtime diagnostik 2 jam (05C) · hanya dengan izin tertulis

Runbook pilot disiapkan engineering (lihat laporan v1.26). **Jangan dijalankan** sebelum kamu menulis izin pilot
secara eksplisit. Akun demo saja, tanpa order, tanpa sinyal.

## Yang tidak perlu kamu kerjakan

- Menghubungi support XM: tidak perlu (keputusan owner 9 Des). C2/C3 tetap NOT VERIFIED sampai ada bukti dari
  export dan dokumen, dan itu dicatat apa adanya.
- Menulis ulang atau memperbaiki kode: semua perbaikan dikerjakan engineering dari cloud.
