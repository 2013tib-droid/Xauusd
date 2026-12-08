# Checklist owner — satu putaran (log v1.21, 7 Desember 2026)

> **v1.23 (8 Des):** kode riset 03B/03C, termasuk perbaikan CR-IQA-01, sudah masuk `main` lewat PR #31. Cabang
> integrasinya disiapkan dengan catatan "menunggu D5". Tolong tegaskan: apakah merge itu memang keputusan D5-mu?
> Jawab "D5 ya" atau "D5 tidak, kembalikan". Untuk D1, paket review B1/B16 sudah siap di
> [handoff gabungan](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md). Cari peninjau yang memenuhi syarat, atau catat
> bahwa kamu menerima verifikasi lintas-agen beserta risikonya.

> **v1.21:** keputusanmu "pakai akun cent, kalau tidak bisa tambah modal" sudah dicatat sebagai
> [amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md). Yang berubah di checklist ini: langkah B4b, C2, dan D6.

Dokumen ini menggantikan urutan kerja di [tindakan owner v1.17](XAUUSD_OWNER_ACTIONS_RELEASE_READINESS.md). Isi
dokumen lama tetap berlaku sebagai rujukan rinci. Semua yang bisa dikerjakan di cloud sudah dikerjakan; yang
tersisa di sini memang butuh akun GitHub admin, laptop Windows + MT5, akun Google, atau keputusanmu.

**Jangan kirim** token, `client.oauth.json`, login/nama/server MT5, email, ID Drive, atau isi folder privat ke
GitHub atau ke AI mana pun. Yang dikirim cukup kode keluaran, hash, dan JSON spesifikasi yang sudah disaring skrip.

## A. GitHub di browser (± 15 menit)

| # | Tindakan | Hasil yang diharapkan | Bukti yang dikirim |
|---|---|---|---|
| A1 | Buka [PR #18](https://github.com/2013tib-droid/Xauusd/pull/18) → **Update branch**. PR ini tertinggal 2 commit dari `main` (merge #17). | Check `uji` dan `Main INT-CAL provenance` jalan ulang dan hijau. | Tangkapan layar daftar check, atau tulis "A1 hijau". |
| A2 | Kalau A1 hijau dan kamu setuju: **merge PR #18**. Lalu Settings → Rules → *Protect main* → tambahkan `Main INT-CAL provenance` ke required checks. | Ruleset menampilkan dua required check. | "A2 selesai". |
| A3 | Tutup PR #13 (digantikan #18) dan PR #14 (bukti RC sudah tercatat). PR #16 biarkan terbuka; itu berisi implementasi low-storage yang menunggu keputusan integrasi. | — | "A3 selesai". |
| A4 | Buka https://2013tib-droid.github.io/Xauusd/progres.html → cari teks "versi 1.19". Container cloud tidak bisa membuka github.io, jadi cek publik ini harus dari kamu. | Teks "Per log versi 1.19". | Ketik versi yang terlihat. |
| A5 | Putuskan apakah cabang `claude/xauusd-quantlab-takeover-eb6z1c` dibuatkan PR ke `main`. Saya tidak membuka PR tanpa permintaanmu. | — | "Buka PR" / "Tahan". |

Verifikasi cloud yang sudah dilakukan: ruleset *Protect main* **aktif** (PR wajib, check `uji` wajib, force-push
dan penghapusan diblokir). `main` = `997f378`. CI `Situs & Uji` dan deployment Pages untuk `997f378` **success**
menurut API GitHub. Isi halaman publik belum bisa diverifikasi dari cloud.

## B. Laptop Windows — satu sesi PowerShell (± 20 menit, baca saja)

Prasyarat: MT5 XM **demo** terbuka dan sudah login, Python 3.12 terpasang (`py -3.12`), Git terpasang.
Tidak ada order yang dikirim. Skrip hanya membaca spesifikasi simbol dan aturan margin.

```powershell
# 1) Ambil cabang kerja di folder terpisah
$root = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\takeover-v120'
git clone --branch claude/xauusd-quantlab-takeover-eb6z1c https://github.com/2013tib-droid/Xauusd.git "$root"
Set-Location -LiteralPath "$root"
git rev-parse HEAD                      # kirim SHA ini

# 2) Lingkungan Python bersih
py -3.12 -m venv .venv
$py = Join-Path $root '.venv\Scripts\python.exe'
& $py -m pip install -q -r requirements-data.txt MetaTrader5
& $py -c "import sys,platform; print(sys.version.split()[0], platform.platform())"

# 3) Uji regresi native Windows (bukti N1 untuk modul yang tidak butuh jaringan)
& $py -m pytest tests/ -q -p no:cacheprovider 2>&1 | Select-Object -Last 3

# 4) Ekspor spesifikasi GOLD dan aturan margin (BACA SAJA, tanpa identitas akun)
$ev = Join-Path $env:USERPROFILE 'xauusd_evidence'
& $py tools\owner\export_mt5_symbol_spec.py --out "$ev"
Get-Content (Join-Path $ev 'mt5_symbol_spec.json')

# 4b) HANYA jika XM punya akun Micro/cent untuk GOLD (C2): login ke akun DEMO jenis itu di MT5,
#     lalu ekspor sekali lagi ke folder terpisah.
& $py tools\owner\export_mt5_symbol_spec.py --out (Join-Path $ev 'cent')
Get-Content (Join-Path $ev 'cent\mt5_symbol_spec.json')

# 5) Simulator dengan spec ilustratif (mekanika saja, berlabel SYNTHETIC)
& $py -m xauusd.smallcap.run --synthetic --paths 2000 --out (Join-Path $ev 'smallcap_synthetic') |
    Select-Object -First 8
```

| Langkah | Keluaran yang diharapkan |
|---|---|
| 1 | SHA 40 karakter. Harus sama dengan SHA terbaru cabang di GitHub. |
| 2 | `3.12.x Windows-…` |
| 3 | `… passed, 3 xfailed`. Kalau ada yang gagal, kirim 30 baris terakhir. |
| 4 | Dua baris `… sha256=…`, lalu `SPEC_EXPORTED symbol=GOLD mode=DEMO` (nama simbol bisa `XAUUSD`). Kalau keluar `SYMBOL_NOT_FOUND`, ulangi dengan `--symbol <nama di Market Watch>`. |
| 4b | Sama seperti langkah 4. Nilai `trade_contract_size` dan `volume_min` di sini yang menentukan apakah varian cent layak. |
| 5 | Header tabel dengan baris `SYNTHETIC — mekanika saja…`. |

**Kirim:** SHA langkah 1, versi langkah 2, 3 baris terakhir langkah 3, seluruh isi `mt5_symbol_spec.json` (dan
versi `cent` bila ada), serta hash langkah 4/4b. File itu berisi spesifikasi instrumen dan aturan margin, **tanpa** login, nama, server atau email.
Periksa sendiri sebelum mengirim.

**Google Drive OAuth (N1/N4/N5).** Tetap ikuti
[runbook OAuth](https://github.com/2013tib-droid/Xauusd/blob/ae3790121505b0145058cde668469467e99c4b08/reports/XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md)
pada SHA engineering `81fde6ff7127bb13fc64e1e1db4a994ae5b09e01`. Langkahnya panjang dan setiap tahap butuh
persetujuanmu sendiri, jadi sengaja tidak digabung ke blok di atas. Kirim hanya kode keluaran
(`OFFLINE_PREFLIGHT_OK`, `AUTHORIZATION_BOUND`, `SYNTHETIC_SHA256_VERIFIED`, `REFRESH_VERIFIED`).

## C. Akun/konfigurasi eksternal (± 30 menit membaca)

| # | Pertanyaan | Kenapa penting | Bukti |
|---|---|---|---|
| C1 | Halaman spesifikasi kontrak XM untuk GOLD di jenis akunmu: komisi per lot, swap long/short, jam trading. | Spec simulator tidak bisa `qualified` tanpa biaya. Skrip MT5 tidak bisa membaca komisi. | URL halaman + tanggal akses, atau tangkapan layar. |
| C2 | Apakah XM menyediakan akun **Micro/cent** untuk GOLD, berapa oz per lot-nya, dan apakah ada akun **demo**-nya? Kalau ada, buka demo itu untuk langkah B4b. | Ini varian utama keputusanmu. Di akun standar, tidak ada arm 0,5–7% yang bisa menjaga risikonya di USD 100 dengan SL wajar (lihat amandemen 01, tabel bagian 2). | Ya/tidak + sumber + spesifikasi kontrak. |
| C3 | Apakah syarat XM atau Dukascopy mengizinkan ekspor riwayat tick untuk riset pribadi? (O-H1) | Tanpa ini kualifikasi provider tetap BLOCKED. | Ya/tidak + sumber. |

## D. Keputusan tertulis (cukup satu pesan)

1. **CR-IQA-01:** terima [verifikasi lintas-agen](XAUUSD_CR_IQA_01_CROSS_AGENT_VERIFICATION.md) sebagai penutupan,
   **atau** minta peninjau independen terpisah.
2. **S3:** setuju menunda AWS S3? Kalau ya, apakah gerbang N6 untuk pilot historis tetap dipertahankan atau
   diubah? (Sumber data lokal tetap tidak dihapus apa pun keputusanmu.)
3. **Kalender (O-H3):** setujui satu sumber dari [rekomendasi kalender](XAUUSD_HISTORICAL_NEWS_CALENDAR_RECOMMENDATION.md),
   atau minta evaluasi ulang.
4. **Pilot historis (O-H2):** hanya kalau C3 = boleh. Sebutkan rentang tanggal (mis. satu bulan) dan batas
   penyimpanan.
5. **Integrasi kode riset:** kode 03B/03C (termasuk perbaikan CR-IQA-01) belum ada di `main`. Boleh saya siapkan
   cabang integrasi ke `main` untuk kamu tinjau?
6. **Amandemen 01 (D6):** setujui atau ubah ambang "varian cent gugur bila > 20% peluang development ter-skip di arm 1%" dan tangga modal 100 → 250 → 500 → 1.000 → 2.000.

## Yang tetap tidak boleh

Tidak ada trading live atau demo berbasis sinyal sistem ini. Tidak ada penghapusan data sumber. Phase 04 dan
akuisisi historis penuh belum diotorisasi. Urutan TRADING_PLAN §8 tetap: backtest → demo → live 0,25% → risiko
penuh. Risiko 5–7% hanya skenario riset.
