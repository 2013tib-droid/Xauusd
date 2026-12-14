# XAUUSD QuantLab — Paket 4: kelayakan modal kecil dan bukti broker

**Penanda:** PAKET-4-20261214. **Tanggal:** 14 Desember 2026. **Basis:** `main` `5644a43e89d02da526f4baac828788460df2dca2`
(merge #86). **Branch:** `claude/small-capital-research-20261214`. **Sesi:** cloud Linux. Tidak ada akses MT5, laptop owner,
data harga, holdout, maupun order.

> Rekonsiliasi v1.62 dengan #92–#95 pada main `3378ef6`. Uji ulang Linux Python 3.12 menghasilkan 134 tes smallcap lulus dan empat tes API dashboard lulus setelah build. Pemeriksaan keluaran `--check` dan paritas JS/Python lulus. Suite penuh tidak diulang. B17 tetap terbuka.

**Sifat dokumen.** Ini riset kelayakan **mekanis**: aritmetika spesifikasi kontrak dan modal. Dokumen ini **bukan**
rekomendasi investasi, bukan anjuran membuka akun atau memilih broker, bukan sinyal, dan bukan bukti profitabilitas.
Tidak ada backtest historis. Strategi, profil broker produksi (`configs/smallcap_profiles/`) dan sizing engine
(`xauusd/engine.py`, `xauusd/smallcap/`) **tidak diubah**. B17 tetap **OPEN**.

Berkas pendukung (semua reproducible):

| Berkas | Isi |
|---|---|
| [`small_capital_feasibility_20261214/broker_evidence.json`](small_capital_feasibility_20261214/broker_evidence.json) | Dataset bukti: 9 produk × 26 field, tiap field `[nilai, status, sumber]`, 19 sumber dengan URL dan waktu akses |
| [`scripts/smallcap_feasibility/feasibility_20261214.py`](../scripts/smallcap_feasibility/feasibility_20261214.py) | Skrip offline; `--check` membandingkan keluaran dengan berkas ter-commit |
| `feasibility_matrix.csv` | 5.880 baris: 7 produk × 4 skenario biaya × 5 modal × 6 SL × 7 rate |
| `capital_tiers.csv`, `adaptive_effective_rates.csv`, `swap_sensitivity.csv`, `breakeven_winrate.csv` | Tabel parametrik dan sensitivitas |
| `feasibility_summary.json` | Hitungan verdict, SHA-256 dataset bukti, hasil cek silang |

---

## 1. Ringkasan eksekutif

1. **Target USD 100 tidak layak secara mekanis di produk mana pun yang spesifikasinya terbukti.** Dua produk punya
   spesifikasi lot dari sumber yang benar-benar terbaca: XM Standard `GOLD` (ekspor MT5 demo owner, 11 Des) dan
   Dukascopy Bank SA XAU/USD (halaman resmi, dibaca 14 Des). Keduanya punya **exposure minimum 1 oz**. Dengan USD 100,
   tidak satu pun dari 7 rate baseline (0,25–7%) bisa menampung SL 10–30 USD/oz. Satu-satunya sel yang muat adalah
   SL 5 pada rate 7%. SL 5 di bawah kisaran wajar §3.2 (12–21), dan 7% hanya skenario riset.
2. **Ganti broker dengan kontrak standar tidak menolong.** Dukascopy (MT5 maupun JForex) juga minimum 1 oz. Karena
   ada komisi yang terbukti, modal minimumnya malah sedikit lebih besar dari XM: USD 1.276 vs 1.230 pada SL 12 dan
   rate 1%. Yang menentukan adalah **exposure minimum dalam oz USD-ekuivalen**, bukan merek broker.
3. **Jalur USD 100 hanya terbuka bila ada produk dengan exposure minimum ≤ 0,01 oz.** Pada tingkat ini, rate 1% dan
   SL 12–21 butuh modal USD 12,30–21,30. Semua rate baseline muat pada SL 5–21, termasuk 0,25%. Kandidatnya, yaitu XM
   Micro (lead 1 oz/lot) dan Exness Standard Cent `XAUUSDc` (lead 1 cent lot = 0,01 lot), **belum terverifikasi**. Akun
   demo yang diperiksa owner tidak punya `GOLDmicro`. Statusnya **INSUFFICIENT EVIDENCE**.
4. **Pada exposure minimum 0,1 oz** (lead RoboForex ProCent yang saling bertentangan), USD 100 hanya muat SL 12–15 di
   rate ≥ 2% dan SL 21 di rate ≥ 3%. Rate 1% dengan SL 12–21 butuh USD 123–213, jadi tangga modal amandemen 01 akan
   berhenti di anak tangga **250**.
5. **Tidak ada produk berstatus VERIFIED MECHANICALLY atau PROVISIONAL.** Komisi/slippage XM belum ada dalam bentuk
   tertulis. Ketersediaan layanan bagi warga Indonesia dan status regulasi belum terverifikasi untuk semua kandidat
   offshore. Lead regulasi (Bappebti memblokir domain PBK ilegal; derivatif PUVA dialihkan ke BI sejak 10 Jan 2025)
   belum terbaca dari sumber primer. Status regulasi ini perlu dijawab owner sebelum memilih broker mana pun.
6. **Win rate tinggi tidak sama dengan profit.** Pada RR 1,5, win rate impas dengan biaya 0,30 USD/oz adalah 40,4–42,4%.
   Dengan biaya 1,50 USD/oz naik ke 42,0–52,0% (SL 30 sampai SL 5). Target > 60% belum tervalidasi. Kelayakan lot
   minimum tidak mengatakan apa pun tentang edge.

## 2. Matriks bukti broker (URL dan waktu akses)

Metode: `curl` langsung dari kontainer, lalu pencarian web yang dibatasi ke domain resmi. Agen fetch dipakai untuk
Exness. Hanya `www.xm.com` dan `www.dukascopy.com` yang diizinkan jaringan kontainer.

| ID | Sumber | Waktu akses (UTC) | Hasil |
|---|---|---|---|
| S1 | `reports/owner_evidence_20261211/mt5/mt5_symbol_spec.json` (ekspor MT5 demo owner) | 2026-12-11 14:40:26 | Terbaca. `XM Global Limited`, XMGlobal-MT5 2, DEMO, USD, 1:1000 |
| S2 | [laporan native 12 Des §6](XAUUSD_NATIVE_EXECUTION_20261212.md) | 2026-12-12 | `GOLDmicro` tidak ada; Micro tidak ditawarkan di portal owner |
| S3–S5 | https://www.xm.com/account-types, https://www.xm.com/assets/pdf/new/terms/XM-Partner-Program.pdf, https://www.xm.com/assets/pdf/docs/XM_Order-Execution-Policy.pdf | 2026-12-14 02:10:10 | **HTTP 403** (Akamai, sama dengan 8 Des). Isi hanya dari ringkasan mesin pencari |
| S6 | https://www.dukascopy.com/swiss/english/forex/mt4-accounts/ | 2026-12-14 02:09:31 | **HTTP 200, terbaca** |
| S7 | https://www.dukascopy.com/swiss/english/cfd/range-of-markets/gold/ | 2026-12-14 02:09:29 | **HTTP 200, terbaca** |
| S8 | https://www.dukascopy.com/swiss/english/cfd/margin-requirements/ | 2026-12-14 02:09:31 | **HTTP 200, terbaca** (leverage per instrumen ada di widget yang tidak ikut terunduh) |
| S9 | https://www.dukascopy.com/swiss/english/about/fee-schedule/ | 2026-12-14 02:09:32 | **HTTP 200, terbaca** |
| S10 | https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/ | 2026-12-14 02:09:33 | **HTTP 200, terbaca** |
| S11 | https://www.dukascopy.com/media/pdf/KID/KID%20-%20Rolling%20Spot%20Metals.pdf?c=8 | 2026-12-14 02:09:35 | Terbaca, tetapi milik **Dukascopy Europe IBS AS** (Latvia), dibuat 2023. **Tidak dipakai** untuk Bank SA |
| S12–S13 | https://get.exness.help/hc/en-us/articles/17537782786588-Standard-Cent-account, https://get.exness.help/hc/en-us/articles/17854173039388-Commodities | 2026-12-14 | **Tidak terbaca** (host di luar jaringan kontainer). Lead saja |
| S14 | https://roboforex.com/forex-trading/trading/specifications/card/pro-cent/XAUUSD/ | 2026-12-14 | Tidak terbaca. Lead saja, **saling bertentangan** |
| S15 | https://market.bisnis.com/read/20261002/94/2009291/kvb-futures-bidik-lonjakan-transaksi-50-lewat-produk-emas-mikro | 2026-12-14 | Tidak terbaca. Lead berita |
| S16 | https://www.dupoin.co.id/product/metals?set_lang=id | 2026-12-14 | Tidak terbaca. Lead saja |
| S17 | https://bappebti.go.id/resources/docs/siaran_pers_2025_05_23_h57xb3k3_id.pdf | 2026-12-14 | Tidak terbaca. Lead: 225 domain PBK ilegal diblokir Jan–Mei 2025 |
| S18 | https://ojk.go.id/en/berita-dan-kegiatan/siaran-pers/Pages/Bappebti-Transfers-Regulation-and-Supervision-Duties-on-Digital-Financial-Assets-Crypto-Assets-and-Derivatives-to-OJK-BI.aspx | 2026-12-14 | Tidak terbaca. Lead: derivatif PUVA ke BI sejak 10 Jan 2025 (UU 4/2023) |
| S19 | https://ceklegalitas.bappebti.go.id | — | Tidak dicoba. Alat cek legalitas resmi, untuk owner |

Kode status per field: `OWNER_MT5_DEMO_EXPORT`, `OFFICIAL_PAGE_READ`, `DERIVED` (dihitung dari dua kode sebelumnya
dengan rumus tertulis), `SEARCH_LEAD` (bukan bukti), `NOT_VERIFIED` (nilai `null`). Tes
`test_evidence_nulls_are_never_presented_as_verified` mengunci aturan ini.

## 3. Perbandingan spesifikasi akun

Ringkasan dari dataset. Sel kosong berarti `NOT_VERIFIED`. Label *lead* berarti hanya ringkasan mesin pencari.
Spesifikasi dari entitas, akun, platform, atau simbol yang berbeda **tidak** dicampur dalam satu baris.

| Field | XM Standard `GOLD` (MT5 demo) | XM Micro (lead) | Dukascopy Bank SA MT5 XAU/USD | Dukascopy Bank SA JForex XAU/USD | Exness Standard Cent `XAUUSDc` (lead) | RoboForex ProCent (lead) |
|---|---|---|---|---|---|---|
| Entitas hukum | XM Global Limited (ekspor) | — | Dukascopy Bank SA | Dukascopy Bank SA | — | — |
| Yurisdiksi / regulator terverifikasi | — / — | — | Swiss / — (FINMA tidak dibuka) | Swiss / — | — | — |
| Layanan bagi warga Indonesia | — | tidak ditawarkan di portal owner (S2) | — (Indonesia tidak ada di daftar non-solicitation; itu **bukan** izin) | — | — | — |
| Simbol | `GOLD` | `GOLDmicro` tidak ada | XAU/USD | XAU/USD | `XAUUSDc` (lead) | XAUUSD (lead) |
| Mata uang akun | USD | — | USD dan lainnya | USD dan lainnya | USC (lead) | sen (lead) |
| Kontrak (oz/lot) | 100 | 1 (lead) | 100 | satuan oz | 100 dalam USC (lead) | 100 dalam sen (lead) |
| **Exposure min (oz USD-ekuivalen)** | **1** | **0,01 (lead)** | **1** | **1** | **0,01 (turunan lead)** | **0,1 (lead; halaman lain 0,01)** |
| Lot min / step / maks | 0,01 / 0,001 / 50 | 0,01 (lead) / — / — | 0,01 / 0,01 / 10 | 1 oz / — / 1.500 oz | 0,01 / — / — | 0,10 / 0,01 / — |
| Tick size / tick value | 0,01 / 1 USD per lot | — | — | — | — | — |
| Leverage emas | 1:1000 (akun) | — | 1:50 (default akun MT 1:100; akhir pekan 1:50) | — (widget) | — | — |
| Margin untuk lot minimum @3.718,10 | 3,72 USD | — | 74,36 USD (turunan) | — | — | — |
| Margin call / stop-out | 50% / 20% | — | ≤100% / ≤50% | use of leverage >100% / margin cut ≥200% (hak bank) | — | — |
| Spread | 0,55 USD/oz (1 kutipan Jumat) | — | — | — | — | lead tidak dipakai |
| Komisi | **tidak diketahui** | — | 23,24 USD/lot/sisi (**DERIVED**, lihat catatan) | 0,1952 USD/oz/sisi (**DERIVED**) | — | — |
| Swap long/short; triple | −74,75 / +16,53 USD/lot/malam; Rabu 3× | — | — ; Rabu→Kamis 3× | — | — | lead tidak dipakai |
| Demo | ya | tidak ada di akun owner | ya (registrasi error saat akses) | ya | — | — |
| Deposit minimum | — | — | 100 USD | 100 USD | — | — |
| Pembatasan eksekusi | stops/freeze level 0; kebijakan slippage/requote belum diketahui | — | market execution; minimum equity 20 CHF (posisi bisa ditutup, akun diblokir); SL/TP ditolak bila melanggar exposure maks; tanpa swap-free di MT; maintenance fee s.d. CHF 100/180 hari tanpa trade | minimum equity 20 CHF | — | — |

**Catatan komisi Dukascopy (DERIVED, tafsiran perlu dikonfirmasi).** Teks S6 menyebut tarif "Metals & CFD"
11,5 USD per 100.000 USD *round turn* untuk equity < 5.000, ditambah fee MT "$0.5 per 1 MT4/MT5 lot ($5 per $1
million)". Tafsiran yang dipakai adalah yang konservatif: fee MT dikenakan di **tiap sisi**, sehingga total 12,5 per
100.000 notional pulang-pergi. Pada 3.718,10 hasilnya 0,4648 USD/oz pulang-pergi, atau 23,24 USD per lot 100 oz per
sisi. JForex (S9): 52,5 USD per 1 juta USD per transaksi = 0,1952 USD/oz/sisi. Kedua angka naik turun mengikuti harga
emas, dan skrip merekonstruksinya dari teks (`derived_commission_matches_evidence: true`).

**Produk lain di dataset.** KVB Futures (lead berita: izin emas mikro 0,001 lot **sedang diproses**, ukuran kontrak
tidak diketahui) tidak dihitung. Dupoin Futures (lead: 100 oz, min 0,01) dihitung sebagai hipotesis dan jatuh ke
kelas 1 oz. Profil XM Ultra Low Standard `GOLD.i#` yang hanya dilaporkan lisan tidak dihitung, karena sudah digantikan
ekspor 11 Des.

## 4. Matriks modal × jarak stop

Isi sel adalah **rate baseline terkecil** yang memuat lot minimum, dengan skenario biaya **K1** (0,30 USD/oz
pulang-pergi, asumsi tabel preregistrasi, ditambah komisi yang terbukti). "—" berarti tidak ada rate baseline
(0,25/0,5/1/2/3/5/7%) yang muat, sehingga setup **dilewati** sesuai §3.2. Risiko tidak pernah dibesarkan ke lot
minimum.

Rate baseline yang dipakai: 0,25% (TRADING_PLAN §8, tahap live awal), 0,5% (§3.4 sesudah DD 10% dan arm
preregistrasi), 1% (§3.1 dan preregistrasi), 2/3/5/7% (arm preregistrasi; **5–7% hanya skenario riset**, bukan izin
live). Rate efektif kebijakan adaptive dipisah di §5.2.

**A. Exposure min 1 oz — XM Standard `GOLD` (bukti ekspor).** Dukascopy MT5 menghasilkan pola sel yang sama persis;
modal minimumnya berbeda di §5.

| Modal \ SL | 5 | 10 | 12 | 15 | 21 | 30 |
|---|---|---|---|---|---|---|
| 100 | 7% | — | — | — | — | — |
| 200 | 3% | 7% | 7% | — | — | — |
| 300 | 2% | 5% | 5% | 7% | — | — |
| 500 | 2% | 3% | 3% | 5% | 5% | 7% |
| 1000 | 1% | 2% | 2% | 2% | 3% | 5% |

**B. Exposure min 0,1 oz — HIPOTESIS (lead RoboForex ProCent).**

| Modal \ SL | 5 | 10 | 12 | 15 | 21 | 30 |
|---|---|---|---|---|---|---|
| 100 | 1% | 2% | 2% | 2% | 3% | 5% |
| 200 | 0,5% | 1% | 1% | 1% | 2% | 2% |
| 300 | 0,25% | 0,5% | 0,5% | 1% | 1% | 2% |
| 500 | 0,25% | 0,25% | 0,25% | 0,5% | 0,5% | 1% |
| 1000 | 0,25% | 0,25% | 0,25% | 0,25% | 0,25% | 0,5% |

**C. Exposure min 0,01 oz — HIPOTESIS (lead XM Micro / Exness Standard Cent).**

| Modal \ SL | 5 | 10 | 12 | 15 | 21 | 30 |
|---|---|---|---|---|---|---|
| 100 | 0,25% | 0,25% | 0,25% | 0,25% | 0,25% | 0,5% |
| 200–1000 | 0,25% | 0,25% | 0,25% | 0,25% | 0,25% | 0,25% |

Hitungan verdict K1 per produk ada di `feasibility_summary.json`. Untuk USD 100 hasilnya: XM Standard 41 TOLAK_MIN_LOT
dan 1 BERSYARAT dari 42 sel; Dukascopy MT5 dan JForex sama. Hipotesis 0,01 oz: 41 HIPOTESIS_BERSYARAT dan 1
TOLAK_MIN_LOT (SL 30 di 0,25%). Hipotesis 0,1 oz: 22 HIPOTESIS_BERSYARAT dan 20 TOLAK_MIN_LOT. **Tidak ada satu baris
pun yang LAYAK_ARITMETIKA**, karena slippage tidak diketahui di semua produk dan komisi tidak diketahui di semua
produk kecuali Dukascopy (dikunci tes `test_unknown_costs_never_yield_layak`).

Margin dan stop-out tidak membatasi pada lot minimum di XM (1:1000). Contohnya baris USD 100, SL 5, 7%: margin 3,72
USD, margin level sesudah SL 1.926%, jauh di atas stop-out 20%. Di Dukascopy MT5 (1:50), 1 oz memakan margin 74,36 USD
dari modal USD 100. Margin level sesudah SL masih 126,7%, di atas stop-out 50%. Aritmetika tambahan di luar CSV: pada
harga 5.000, margin 1 oz menjadi 100 USD, sama dengan seluruh modal. Leverage untuk 0,01 dan 0,1 oz belum diketahui.
Sebagai gambaran saja, pada 1:20 dan harga 5.000 margin hanya 2,50 dan 25 USD.

## 5. Modal minimum per skenario

Rumus `(SL + biaya_pp/oz) × exposure_min_oz ÷ rate`, dari `xauusd.smallcap.spec.required_equity`, skenario K1.

### 5.1 Per produk (USD)

**Exposure 1 oz — XM Standard `GOLD`** (cocok dengan tabel amandemen 01: 1.230 dan 2.130 pada 1%):

| SL \ rate | 0,25% | 0,5% | 1% | 2% | 3% | 5% | 7% |
|---|---|---|---|---|---|---|---|
| 5 | 2.120,00 | 1.060,00 | 530,00 | 265,00 | 176,67 | 106,00 | 75,71 |
| 10 | 4.120,00 | 2.060,00 | 1.030,00 | 515,00 | 343,33 | 206,00 | 147,14 |
| 12 | 4.920,00 | 2.460,00 | 1.230,00 | 615,00 | 410,00 | 246,00 | 175,71 |
| 15 | 6.120,00 | 3.060,00 | 1.530,00 | 765,00 | 510,00 | 306,00 | 218,57 |
| 21 | 8.520,00 | 4.260,00 | 2.130,00 | 1.065,00 | 710,00 | 426,00 | 304,29 |
| 30 | 12.120,00 | 6.060,00 | 3.030,00 | 1.515,00 | 1.010,00 | 606,00 | 432,86 |

**Exposure 1 oz — Dukascopy Bank SA MT5** (komisi turunan ikut dihitung, sehingga biaya 0,7648 USD/oz):

| SL \ rate | 0,25% | 0,5% | 1% | 2% | 3% | 5% | 7% |
|---|---|---|---|---|---|---|---|
| 12 | 5.105,92 | 2.552,96 | 1.276,48 | 638,24 | 425,49 | 255,30 | 182,35 |
| 21 | 8.705,92 | 4.352,96 | 2.176,48 | 1.088,24 | 725,49 | 435,30 | 310,93 |

**Exposure 0,1 oz — HIPOTESIS:**

| SL \ rate | 0,25% | 0,5% | 1% | 2% | 3% | 5% | 7% |
|---|---|---|---|---|---|---|---|
| 5 | 212,00 | 106,00 | 53,00 | 26,50 | 17,67 | 10,60 | 7,57 |
| 10 | 412,00 | 206,00 | 103,00 | 51,50 | 34,33 | 20,60 | 14,71 |
| 12 | 492,00 | 246,00 | 123,00 | 61,50 | 41,00 | 24,60 | 17,57 |
| 15 | 612,00 | 306,00 | 153,00 | 76,50 | 51,00 | 30,60 | 21,86 |
| 21 | 852,00 | 426,00 | 213,00 | 106,50 | 71,00 | 42,60 | 30,43 |
| 30 | 1.212,00 | 606,00 | 303,00 | 151,50 | 101,00 | 60,60 | 43,29 |

**Exposure 0,01 oz — HIPOTESIS:** sepersepuluh tabel 0,1 oz. Pada 1%, SL 12/21/30 butuh 12,30 / 21,30 / 30,30 USD.
Pada 0,25%, SL 21 butuh 85,20 dan SL 30 butuh 121,20 (karena itu satu sel USD 100 ditolak).

### 5.2 Rate efektif kebijakan adaptive (preregistrasi, bukan rate baru)

Kebijakan adaptive mengalikan base rate dengan 1,00 / 0,75 / 0,50 pada drawdown < 10% / 10–20% / ≥ 20%. Pengali ini
**menaikkan** modal minimum tepat saat modal sedang turun. Contoh SL 21, K1, dari `adaptive_effective_rates.csv`:

| Exposure min | Base 1% → efektif 1% / 0,75% / 0,5% | Base 0,5% → efektif 0,5% / 0,375% / 0,25% |
|---|---|---|
| 0,01 oz (hipotesis) | 21,30 / 28,40 / 42,60 | 42,60 / 56,80 / 85,20 |
| 0,1 oz (hipotesis) | 213 / 284 / 426 | 426 / 568 / 852 |
| 1 oz (bukti) | 2.130 / 2.840 / 4.260 | 4.260 / 5.680 / 8.520 |

Artinya, pada tingkat 0,1 oz, akun adaptive USD 100 yang sedang drawdown 20% (equity ±80) sudah melewati **semua**
setup SL 21 di arm 1%. Pada tingkat 0,01 oz, setup yang sama masih muat (anggaran 0,40 USD > risiko lot minimum
0,213 USD).

### 5.3 Pembulatan volume dan granularitas

- Pembulatan ke bawah ke `lot_step` (sama seperti simulator dan `engine.size_position`) selalu menghasilkan risiko
  **≤** anggaran. Tes `test_min_lot_skip_never_upsizes_risk` mengunci hal ini.
- Pada 0,01 oz dengan USD 100, rate 1% dan SL 21, lot ideal 0,0469 menjadi **0,04**, sehingga 14,8% anggaran tidak
  terpakai. Pada K3, SL 12 dan rate 0,25%, lot 0,0189 menjadi 0,01 dan 47,1% anggaran tidak terpakai. Pada USD 1.000
  sisa anggarannya turun ke ≤ 6,3%.
- §3.3 (partial close baru mungkin mulai 2 unit lot minimum): pada 0,01 oz dengan USD 100 dan rate 1%, posisi 0,04–0,08
  lot memungkinkan partial close. Pada 1 oz, posisi hanya bisa 1 unit dan partial close mustahil. Bandingkan dengan
  baris USD 100, SL 5, 7% di XM Standard: 0,013 lot.

## 6. Sensitivitas biaya

**Skenario biaya** (spread dan slippage pulang-pergi per oz; komisi ikut hanya bila terbukti):

| Kode | Isi | Status |
|---|---|---|
| K0_TERAMATI | spread teramati produk (XM 0,55; 0 bila tidak diketahui = batas bawah), slippage 0 | campuran |
| K1_PREREG | 0,30 USD/oz (tabel preregistrasi) | **baseline**; lebih rendah dari satu-satunya kutipan XM yang ada (0,55) |
| K2_ASUMSI | spread 0,55 + slippage 0,10 per fill = 0,75 | **asumsi**, bukan bukti broker |
| K3_STRESS | stress gabungan preregistrasi atas K2: spread ×1,5, slippage ×2, komisi ×1,5 = 1,225 (+ komisi) | **asumsi** |

**XM Standard, USD 100** (semua TOLAK_MIN_LOT):

| Skenario | SL | Rate | Biaya pp USD/oz | Rugi 0,01 lot (USD, % modal) | Overrun bila dipaksa | Modal minimum |
|---|---|---|---|---|---|---|
| K0 | 12 | 1% | 0,55 | 12,55 (12,55%) | 12,55× | 1.255,00 |
| K1 | 12 | 1% | 0,30 | 12,30 (12,30%) | 12,30× | 1.230,00 |
| K3 | 12 | 1% | 1,23 | 13,22 (13,22%) | 13,22× | 1.322,50 |
| K0 | 21 | 1% | 0,55 | 21,55 (21,55%) | 21,55× | 2.155,00 |
| K1 | 21 | 1% | 0,30 | 21,30 (21,30%) | 21,30× | 2.130,00 |
| K3 | 21 | 1% | 1,23 | 22,23 (22,23%) | 22,23× | 2.222,50 |
| K1 | 12 | 7% | 0,30 | 12,30 (12,30%) | 1,76× | 175,71 |
| K1 | 21 | 7% | 0,30 | 21,30 (21,30%) | 3,04× | 304,29 |

"Overrun bila dipaksa" adalah kelipatan anggaran yang terpakai kalau lot minimum tetap dibuka. Aturan §3.2 **melarang**
hal itu; angkanya hanya menunjukkan seberapa jauh di luar aturan.

**Modal minimum per tingkat exposure** pada rate 1%, dari `capital_tiers.csv` (biaya pp 0 / 0,30 / 0,55 / 0,75 / 1,00 /
1,50):

| Exposure | SL 12 | SL 21 |
|---|---|---|
| 1 oz | 1.200 / 1.230 / 1.255 / 1.275 / 1.300 / 1.350 | 2.100 / 2.130 / 2.155 / 2.175 / 2.200 / 2.250 |
| 0,1 oz | 120 / 123 / 125,5 / 127,5 / 130 / 135 | 210 / 213 / 215,5 / 217,5 / 220 / 225 |
| 0,01 oz | 12 / 12,3 / 12,55 / 12,75 / 13 / 13,5 | 21 / 21,3 / 21,55 / 21,75 / 22 / 22,5 |

Biaya menggeser modal minimum hanya 2–7%. **Penentu utamanya adalah exposure minimum.** Biaya jauh lebih menentukan
untuk **expectancy**:

**Win rate impas pada RR 1,5** (`breakeven_winrate.csv`; aritmetika, bukan target):

| SL | biaya 0 | 0,30 | 0,55 | 0,75 | 1,00 | 1,50 |
|---|---|---|---|---|---|---|
| 5 | 40,0% | 42,4% | 44,4% | 46,0% | 48,0% | 52,0% |
| 12 | 40,0% | 41,0% | 41,8% | 42,5% | 43,3% | 45,0% |
| 21 | 40,0% | 40,6% | 41,0% | 41,4% | 41,9% | 42,9% |

SL pendek membuat biaya berbobot besar. Memperpendek SL demi lot minimum (yang dilarang §3.2) juga menaikkan win rate
impas.

**Swap** (satu-satunya bukti swap: XM `GOLD` long −74,75 USD/lot/malam = 0,7475 USD/oz; dipakai sebagai biaya di kedua
arah, konservatif). Data dari `swap_sensitivity.csv`, rate 1%:

| Malam | Biaya per oz termasuk swap | 1 oz, SL 12 / 21 | 0,01 oz (hipotesis), SL 12 / 21 |
|---|---|---|---|
| 0 | 0,30 | 1.230 / 2.130 | 12,30 / 21,30 |
| 1 | 1,0475 | 1.304,75 / 2.204,75 | 13,05 / 22,05 |
| 3 (Rabu) | 2,5425 | 1.454,25 / 2.354,25 | 14,54 / 23,54 |

Swap akun Micro/Cent **tidak diketahui**. Skala 0,01 oz di atas mengasumsikan swap per oz sama dengan XM Standard.
Itu asumsi.

**Komisi dan slippage XM: tetap UNKNOWN.** Tidak ada angka yang diisikan. Semua baris XM berstatus `BATAS_BAWAH`.

## 7. Celah bukti

| # | Celah | Dampak | Cara menutup |
|---|---|---|---|
| G1 | Exposure minimum emas di akun Micro XM | Penentu utama kelayakan USD 100 | Jawaban tertulis XM + ekspor MT5 demo Micro (`GOLDmicro` atau nama lain) |
| G2 | Spesifikasi `XAUUSDc` Exness (kontrak dalam USC, lot min, step, leverage, stop-out, komisi, swap) | Kandidat 0,01 oz yang tersisa | Ekspor MT5 demo Standard Cent + halaman resmi dibaca owner |
| G3 | Lot min RoboForex ProCent (0,10 vs 0,01) | Membedakan tingkat 0,1 oz dan 0,01 oz | Ekspor MT5 demo ProCent |
| G4 | Komisi dan slippage XM `GOLD` (Standard) | Semua baris XM `BATAS_BAWAH` | Jawaban tertulis CS XM (pertanyaan §9) |
| G5 | Entitas hukum, regulator, dan ketersediaan layanan untuk warga Indonesia (XM, Exness, RoboForex, Dukascopy) | Syarat sebelum kandidat bisa naik status | Cek resmi oleh owner: register regulator terkait, `ceklegalitas.bappebti.go.id`, perjanjian klien entitas yang melayani Indonesia |
| G6 | Rezim pengawas SPA forex/emas sesudah pengalihan PUVA ke BI (10 Jan 2025) | Menentukan broker mana yang legal bagi owner | Dokumen primer Bappebti/BI/OJK. **Bukan nasihat hukum** |
| G7 | Leverage emas JForex Dukascopy; spread tipikal XAU/USD Bank SA; swap | Margin dan biaya Dukascopy tidak lengkap | Widget margin dan *trading reports* di platform demo |
| G8 | Tafsiran fee MT Dukascopy (per sisi atau per pulang-pergi) | Selisih ±0,02 USD/oz | Tanya Dukascopy |
| G9 | Spread tipikal: satu-satunya data adalah satu kutipan XM pada Jumat | K1 (0,30) bisa terlalu optimistis | Log spread dari demo selama beberapa sesi (read-only) |
| G10 | Produk emas mikro pialang lokal (KVB, Valbury) | Kemungkinan jalur berizin lokal dengan exposure kecil | Konfirmasi izin produk dan spesifikasi kontrak dari pialang/Bappebti |

## 8. Shortlist teknis bersyarat

Klasifikasi untuk **target USD 100, SL 12–21, rate baseline**. Ini bukan rekomendasi broker.

| Produk | Klasifikasi | Alasan singkat | Syarat naik status |
|---|---|---|---|
| — | **VERIFIED MECHANICALLY** | Tidak ada | — |
| — | **PROVISIONAL** | Tidak ada | — |
| XM Micro GOLD | **INSUFFICIENT EVIDENCE** | Lead 1 oz/lot, min 0,01; `GOLDmicro` tidak ada di akun owner | G1, G5 → bisa naik ke PROVISIONAL bila ekspor demo menunjukkan ≤ 0,01 oz, lalu VERIFIED MECHANICALLY bila biaya tertulis lengkap |
| Exness Standard Cent `XAUUSDc` | **INSUFFICIENT EVIDENCE** | Situs tidak terbaca; ukuran USD-ekuivalen emas hanya turunan lead | G2, G5 |
| RoboForex ProCent XAUUSD | **INSUFFICIENT EVIDENCE** | Lead bertentangan (0,10 vs 0,01) | G3, G5. Bila 0,10 benar: USD 100 hanya muat rate ≥ 2–3%, dan rate 1% butuh anak tangga 250 |
| KVB Futures emas mikro | **INSUFFICIENT EVIDENCE** | Izin produk masih diproses menurut berita; ukuran kontrak tidak diketahui | G10 |
| XM Standard `GOLD` | **REJECTED BY MINIMUM LOT** | Bukti native: 1 oz; USD 100 tidak muat SL ≥ 10 di rate mana pun | Hanya relevan untuk anak tangga ≥ 1.000 (rate 2–3%) atau ≥ 2.000 (rate 1%, SL 12–21) |
| Dukascopy Bank SA MT5 / JForex | **REJECTED BY MINIMUM LOT** | Halaman resmi: 1 oz; komisi menambah modal minimum | Sama dengan XM Standard; status regulasi untuk warga Indonesia juga belum diverifikasi |
| Dupoin Futures | **REJECTED BY MINIMUM LOT** (kondisional pada lead) | Lead 100 oz × 0,01 | Bila lead salah, status menjadi INSUFFICIENT EVIDENCE |
| XM Ultra Low Standard `GOLD.i#` | **NOT QUALIFIED** | Laporan lisan, sudah digantikan ekspor 11 Des | — |

**Jalur teknis bersyarat** (bukan keputusan): (1) buktikan **satu** produk ≤ 0,01 oz lewat ekspor demo dan jawaban
tertulis, setelah status legalnya bagi warga Indonesia jelas; (2) bila tidak ada, tangga modal amandemen 01 berlaku;
(3) bila hanya ada produk 0,1 oz, anak tangga 250 adalah yang terkecil untuk rate 1% dengan SL ≤ 21 (K1: 213 ≤ 250),
dengan catatan jatuhnya kebijakan adaptive di §5.2.

## 9. Lembar keputusan owner

Tidak ada keputusan yang ditetapkan di dokumen ini. Semua butir berikut adalah **usulan** yang menunggu owner.

### 9.1 Rekonsiliasi keputusan terbuka

| ID | Isi saat ini | Hubungan dengan Paket 4 | Usulan (perlu persetujuan) |
|---|---|---|---|
| **D6** | Ambang 20% skip MIN_LOT di arm 1% (amandemen 01 §3.3) dan tangga 100→250→500→1.000→2.000 | Daftar modal di brief Paket 4 (100/200/300/500/1.000) **tidak sama** dengan tangga beku. 200 dan 300 dilaporkan di sini sebagai informasi saja | (a) Pertahankan tangga beku, 200/300 tetap informasi; atau (b) amandemen bertanggal **sebelum** data qualified untuk mengganti tangga. Ambang 20% tidak bisa dievaluasi tanpa distribusi SL periode development (2020–2022), yang belum boleh dibuka |
| **D-B16-1** | Agregasi probabilitas lintas fold | Tidak terpengaruh spesifikasi broker | Tetap menunggu; usulan v1.25 (c) tidak berubah |
| **D-B16-2** | Peta alasan penolakan 03C ke kategori preregistrasi | MIN_LOT dan MARGIN adalah kategori akun. Produk 0,1 oz akan menghasilkan banyak MIN_LOT, sehingga penyebut harus transparan | Tetap menunggu; usulan v1.25 tidak berubah |
| **D-B16-3** | Urutan skip: hulu → RUINED → MIN_LOT → MARGIN | Pada tingkat 1 oz dengan leverage 1:50 (Dukascopy MT5), MARGIN bisa aktif dekat harga 5.000. Pada XM 1:1000, MIN_LOT selalu lebih dulu | Konfirmasi urutan (usulan v1.25), tanpa perubahan |

### 9.2 Keputusan kebijakan yang dibutuhkan

1. **Fixed vs adaptive.** Preregistrasi menjalankan keduanya sebagai arm riset. Untuk operasional nanti ada tiga
   aturan yang berbeda: TRADING_PLAN §3.4 (turun ke 0,5% sesudah DD 10%), preregistrasi adaptive (×0,75 pada DD 10%,
   ×0,5 pada DD 20%), dan fixed. Pada exposure 0,1 oz, adaptive membuat akun yang sedang drawdown berhenti trading
   lebih awal (§5.2). Owner perlu menentukan aturan mana yang akan berlaku di demo dan live. Usulan: tetap dua arm
   riset sampai Phase 04; tidak ada perubahan threshold.
2. **Capital ladder fallback.** Pilihannya adalah konfirmasi tangga beku, atau mengubahnya lewat amandemen sebelum
   data. Fakta untuk keputusan ini: tanpa produk ≤ 0,1 oz, anak tangga pertama yang memuat rate 1% dengan SL 12–21
   adalah **2.000** (K1: 1.230–2.130; 2.130 > 2.000 untuk SL 21, jadi SL 21 di rate 1% bahkan tidak muat di 2.000).
   Pada rate 2%, anak tangganya **1.000** untuk SL 12 dan **2.000** untuk SL 21.
3. **Skip policy saat lot minimum terlalu besar.** §3.2 dan simulator memakai **skip**, tanpa pembesaran risiko. Usulan:
   pertahankan. Keputusan terbuka: apakah setup yang ter-skip dicatat di jurnal forward sebagai peluang yang hilang
   (usulan: ya, supaya penyebut jujur) dan ambang D6.
4. **Kebutuhan biaya broker lengkap.** Usulan: spesifikasi hanya boleh `qualified: true` bila komisi, slippage/kebijakan
   eksekusi, swap dan spread tipikal ada dalam bentuk tertulis (amandemen 01 §3.2). Baris `BATAS_BAWAH` boleh dipakai
   untuk perencanaan, tetapi tidak untuk kualifikasi.
5. **Batas yurisdiksi.** Apakah riset dibatasi pada pialang berizin di Indonesia? Keputusan ini mengubah shortlist
   secara mendasar. Bukan nasihat hukum; owner perlu memeriksa sumber resmi (G5, G6).

### 9.3 Pertanyaan tertulis untuk broker (draf, tanpa data pribadi)

Untuk **XM** (melengkapi pertanyaan 8 Des dan 11 Des yang belum terjawab):

> 1. Which XM entity and Client Agreement (title, version date) apply to a retail client resident in Indonesia, and
>    under which regulator is that entity licensed?
> 2. Is a **Micro** (or other small-contract) account available to me on **MT5**, including a **demo**? What is the
>    exact gold symbol name on that account?
> 3. For gold on that account: contract size per 1.00 lot (oz), and is profit in USD or in cents? Minimum volume,
>    volume step, maximum volume, tick size, tick value.
> 4. Gold leverage and margin formula, any equity-based leverage tiers, margin call and stop-out levels.
> 5. Commission per lot per side (if any) for gold on Standard and on Micro; typical and minimum spread.
> 6. Swap long/short for gold, the unit (points per lot?), and the triple-swap day.
> 7. Execution policy for gold: market execution, slippage (symmetric?), requotes, and stop/freeze levels around
>    rollover and high-impact news.

Untuk **Exness** dan **RoboForex** (ganti nama akun/simbol): sama dengan butir 1–7, ditambah "Is the account
balance denominated in USC (US cents), and is 1.00 lot of the gold symbol 100 oz measured in cents (= 1 oz USD
equivalent)?" Untuk RoboForex tambahkan: "Your ProCent XAUUSD specification card shows a minimum of 0.10 lot while
another page says 0.01. Which one applies?"

Untuk **Dukascopy**: (a) apakah Dukascopy Bank SA menerima klien ritel yang berdomisili di Indonesia; (b) leverage
XAU/USD di JForex untuk akun retail; (c) apakah fee MT USD 0,5 per lot dikenakan per sisi atau per pulang-pergi;
(d) spread tipikal XAU/USD.

Untuk **pialang lokal** (KVB, Valbury, dll.): nomor izin, status izin produk emas mikro, ukuran kontrak dalam oz,
lot minimum, komisi, dan apakah akun demo tersedia.

## 10. Checklist verifikasi native (ekspor spesifikasi tanpa order)

Dijalankan owner di laptop, **hanya pada akun DEMO**, tanpa `order_send` maupun `order_check`. Pakai alat yang sudah ada.

1. Jaringan non-kantor (lihat v1.50). Sinkronkan jam. Buka MT5 dan login ke **akun demo** jenis yang diuji (Micro,
   Standard Cent, ProCent).
2. Pastikan AutoTrading **OFF**. Bukti terakhir `tradeapi_disabled` harus `True`.
3. Jalankan, satu folder per akun:
   ```bash
   py -3.12 tools\owner\export_mt5_symbol_spec.py --out <folder_baru> --symbol <SIMBOL_EMAS>
   ```
   Kalau nama simbol tidak diketahui, gunakan opsi inventaris `--all` sesuai runbook laptop v1.26.
4. Dari JSON yang dihasilkan, periksa field berikut: `account_rules.trade_mode` = 0 (DEMO), `currency` (USD atau
   USC/sen), `leverage`, `margin_so_call`, `margin_so_so`; `symbol.trade_contract_size`, `volume_min`, `volume_step`,
   `volume_max`, `trade_tick_size`, `trade_tick_value`, `trade_calc_mode`, `currency_profit`, `currency_margin`,
   `swap_mode`, `swap_long`, `swap_short`, `swap_rollover3days`, `spread`, `trade_stops_level`, `trade_freeze_level`;
   serta `margin_for_min_lot` dan `checks` (terutama `ACCOUNT_CURRENCY_NOT_USD`).
5. Hitung **exposure minimum USD-ekuivalen** = `volume_min × trade_contract_size` (dibagi 100 bila profit dalam sen).
   Cocokkan dengan `trade_tick_value` per lot: 0,01 USD per tick per 1 oz.
6. Ambil tangkapan layar jendela *Specification* simbol, beserta jam dan tanggalnya.
7. Jangan menyimpan atau mengirim nomor akun, password, atau token. Kirim JSON dan tangkapan layar saja.
8. Komisi, slippage, dan kebijakan eksekusi **tidak** tersedia lewat API, jadi tetap perlu jawaban tertulis (§9.3).
9. Sesudah file diterima, sesi engineering membuat profil `configs/smallcap_profiles/<broker>_<akun>.export_<tanggal>.json`
   dengan `qualified: false`, lalu menjalankan ulang skrip ini dengan produk baru. Kualifikasi B17 tetap butuh review
   independen.

---

**Status sesudah Paket 4.** B17 OPEN. Phase 04 BLOCKED. Pilot NO-GO. Holdout terkunci dan tidak dibaca. Profitabilitas
UNKNOWN. Urutan TRADING_PLAN §8 (backtest → demo → live 0,25% → risiko penuh) tidak berubah, dan akun cent/micro
tidak mempercepatnya.
