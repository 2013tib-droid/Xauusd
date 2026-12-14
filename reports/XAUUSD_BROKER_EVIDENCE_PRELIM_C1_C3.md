# Bukti broker pendahuluan — C1, C2, C3 (PRA-BUKTI)

**Tanggal:** 8 Desember 2026. **Basis:** `main` di `181eb18`. **Status:** **PRA-BUKTI, TIDAK ADA SATU ANGKA PUN
YANG TERVERIFIKASI DARI SUMBER PRIMER.** Laporan ini bukan spesifikasi qualified dan tidak mengubah status B17.
Riset dikerjakan dari kontainer cloud. Rujukan: [amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md),
[checklist owner](XAUUSD_OWNER_CHECKLIST_CONSOLIDATED.md) butir C1, C2, C3, B4b, D6, dan TRADING_PLAN §3.2.

## Ringkasan

**C2: BELUM TERJAWAB dari sumber primer (bukan "ya", juga bukan "tidak").** Situs resmi XM (`www.xm.com`) dan
Dukascopy (`www.dukascopy.com`) tidak bisa dibaca dari kontainer ini. Setelah kedua host diizinkan di jaringan
environment, keduanya tetap menolak dengan HTTP 403. Untuk XM, penolakan berupa halaman "Access Denied" dari CDN
Akamai (rujukan `18.2a48c817.1796737066.346166c`). Untuk Dukascopy, balasannya "Forbidden". Percobaan memakai
browser headless untuk melewati penolakan itu dihentikan karena sama saja dengan mengakali proteksi bot situs.
Yang tersedia hanya **petunjuk arah**, yaitu ringkasan mesin pencari atas dokumen PDF di domain xm.com. Menurut
petunjuk itu, akun Micro XM memakai ukuran 1 lot GOLD = **1 oz**, sedangkan akun Standard 1 lot = 100 oz. Lot
minimum yang tersebut di dokumen eksekusi order XM yang lebih lama adalah **0,01**. Kalau petunjuk ini benar, lot
minimum di akun Micro setara 0,01 oz, dan jalur cent dengan modal USD 100 **tampak mungkin secara aritmetika**:
pada arm 1% dan SL 21 USD/oz, modal minimumnya USD 21,30. Itu baru **pengandaian**. Petunjuk tersebut tidak boleh
dikutip sebagai bukti, dan banyak syarat lain belum diketahui: lot minimum GOLD di akun Micro, leverage, stop-out,
swap, entitas yang melayani Indonesia, dan ketersediaan akun demo Micro. Status B17 tetap **NOT STARTED**. Untuk
qualified, B17 tetap butuh ekspor spesifikasi dari akun demo owner lewat `tools/owner/export_mt5_symbol_spec.py`
(B4 dan B4b), ditambah jawaban tertulis XM atas pertanyaan di bagian 6.

## 1. Metode dan apa yang terjadi

| Langkah | Hasil | Waktu akses (8 Des 2026) |
|---|---|---|
| Ambil halaman resmi lewat agen fetch (`/account-types`, `/precious-metals`, `/gold-trading`, PDF *XMGlobal Client Agreement*, *terms of use* dan *historical export* Dukascopy) | Gagal: host tidak bisa di-resolve (kebijakan jaringan) | ±13:30 UTC |
| `curl` langsung | `CONNECT tunnel failed, response 403` (proxy environment) | ±13:33 UTC |
| Izinkan `www.xm.com`, `xm.com`, `www.dukascopy.com`, `dukascopy.com` di environment (disetujui owner lewat kartu persetujuan) | Proxy meneruskan koneksi | ±13:35 UTC |
| `curl` ulang ke 5 URL | **HTTP 403 dari situs sendiri.** XM: "Access Denied" (edgesuite/Akamai). Dukascopy: "Forbidden" | 13:37 UTC |
| Browser headless | **Tidak dijalankan.** Ditolak oleh pengaman sesi karena dianggap mengakali proteksi akses | — |
| Pencarian web yang dibatasi ke domain `xm.com` dan `dukascopy.com` | Daftar URL dokumen dan ringkasan mesin pencari. **Isi dokumennya sendiri tidak terbaca** | 13:30–13:45 UTC |

Akibatnya, tidak ada kutipan dalam laporan ini yang berasal dari membaca dokumen sumber secara langsung. Bagian 2
mencatat **petunjuk**: teks dari ringkasan mesin pencari, tidak verbatim, dan tidak boleh dikutip sebagai bukti.
Forum, afiliasi pihak ketiga, dan blog review tidak dipakai sama sekali.

## 2. Petunjuk arah (BELUM TERVERIFIKASI, jangan dikutip sebagai bukti)

| # | Petunjuk | Dokumen yang diindikasikan (domain xm.com/dukascopy.com) | Catatan |
|---|---|---|---|
| P1 | Di akun micro dan Ultra Low micro, "round lot" logam mulia = **1 oz Gold** (50 oz Silver). Di akun standar = **100 oz Gold** | https://www.xm.com/assets/pdf/new/terms/XM-Partner-Program.pdf, https://xm.com/assets/pdf/new/terms/XM-Affiliation-Agreement.pdf | Dokumen kemitraan, bukan spesifikasi kontrak. Entitas dan tanggal tidak diketahui |
| P2 | Ukuran order minimum **0,01 lot** | https://www.xm.com/assets/pdf/docs/XM_Order-Execution-Policy.pdf | Path lama (`/pdf/docs/`). Belum tentu berlaku untuk GOLD di akun Micro |
| P3 | Akun Micro: 1 lot = 1.000 unit mata uang dasar. Standard: 100.000 unit. Ada juga Ultra Low micro dan Ultra Low standard | https://www.xm.com/assets/pdf/new/docs/XMAU-Product-Disclosure-Statement.pdf | Dokumen entitas **Australia**, bukan entitas yang melayani Indonesia |
| P4 | Stop-out 20% dari margin (standard dan micro) di satu versi perjanjian. Versi lain menyebut **50%** untuk semua jenis akun. Margin call di 100% (Retail) | Beberapa *Client Agreement* XM (Global, AU, UK) | **Saling bertentangan** antar-entitas dan antar-versi |
| P5 | XM boleh menurunkan leverage kapan saja tanpa pemberitahuan | *Client Agreement* XM | Angka leverage GOLD tidak ditemukan |
| P6 | Harga kuotasi dan data harga adalah aset kekayaan intelektual XM. Klien boleh mencetak atau mengunduh sebagian materi untuk penggunaan sendiri non-komersial. Data pasar pihak ketiga tidak boleh diredistribusikan. Versi UK: harga bid/ask hanya untuk trading sendiri | *Client Agreement* XM (beberapa entitas) | Relevan untuk C3. Bunyi pasal persis dan nomor pasalnya **tidak terbaca** |
| P7 | Dukascopy: unduhan dilisensikan "ONLY for your own personal, non-commercial use". Ada larangan membangun database dari konten situs dan larangan penggunaan yang bersaing dengan Dukascopy | https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/ (dan versi Europe) | Relevan untuk C3. Teks dan nomor pasal **tidak terbaca** langsung |
| P8 | Ada halaman *Historical Data Export* Dukascopy | https://www.dukascopy.com/swiss/english/marketwatch/historical/ | Syarat khusus untuk ekspor tick/M1 tidak ditemukan |

Satu catatan penting tentang P6 dan P7: larangan "membangun database" di P7 bisa bertabrakan dengan pengarsipan
tick untuk riset. Hal ini harus dibaca langsung dari teks aslinya sebelum C3 dijawab.

## 3. Tabel per jenis akun XM (C1, C2)

"TIDAK DITEMUKAN" berarti tidak ada sumber primer yang terbaca. Isi kolom "Petunjuk" **bukan** angka bukti.

| Butir | Standard | Micro | Ultra Low (Standard/Micro) | Shares | Lainnya |
|---|---|---|---|---|---|
| Keberadaan jenis akun untuk klien Indonesia | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN |
| GOLD bisa ditradingkan | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Ukuran kontrak GOLD per 1 lot | TIDAK DITEMUKAN (petunjuk P1: 100 oz) | TIDAK DITEMUKAN (petunjuk P1: 1 oz) | TIDAK DITEMUKAN (petunjuk P1: micro 1 oz) | TIDAK DITEMUKAN | — |
| Lot minimum | TIDAK DITEMUKAN (petunjuk P2: 0,01) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Step lot | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Lot maksimum | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Leverage maksimum GOLD | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Margin call | TIDAK DITEMUKAN (petunjuk P4: 100%) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Stop-out | TIDAK DITEMUKAN (petunjuk P4: 20% atau 50%, bertentangan) | TIDAK DITEMUKAN (idem) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Mata uang akun (USD atau sen) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Akun demo jenis ini | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Komisi per lot (C1) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Spread tipikal/minimum GOLD (C1) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Swap long/short GOLD (C1) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Jam trading dan jeda harian GOLD (C1) | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | TIDAK DITEMUKAN | — |
| Entitas regulasi yang melayani Indonesia | TIDAK DITEMUKAN | | | | |

Daftar jenis akun di atas mengikuti permintaan tugas. Kolom-kolomnya **tidak** membuktikan bahwa jenis akun
tersebut ada untuk klien Indonesia.

## 4. C3 — izin mengunduh riwayat harga

| Sumber | Jawaban | Pasal persis |
|---|---|---|
| XM (perjanjian klien entitas yang melayani Indonesia) | **TIDAK DITEMUKAN.** Petunjuk P6 mengarah ke "boleh untuk penggunaan sendiri non-komersial, tanpa redistribusi" | TIDAK DITEMUKAN |
| Dukascopy (*terms of use* situs dan halaman *historical export*) | **TIDAK DITEMUKAN.** Petunjuk P7 mengarah ke "lisensi hanya untuk penggunaan pribadi non-komersial", tetapi ada larangan membangun database yang harus dibaca langsung | TIDAK DITEMUKAN |

Status O-H1 dan kualifikasi provider **tetap BLOCKED**. Pilot historis (O-H2) tetap tidak boleh dimulai.

## 5. Implikasi modal (aritmetika spec, bukan backtest)

Angka dihitung **hanya** dengan `xauusd.smallcap.spec.max_stop_at_min_lot` dan `required_equity`. Biaya
pulang-pergi yang dipakai adalah 0,30 USD/oz, asumsi yang sama dengan tabel preregistrasi. Tidak ada data harga
atau P&L yang dipakai. Spec dibuat dengan `BrokerSpec`. Kedua fungsi hanya membaca `contract_size` dan `min_lot`;
field lain diisi placeholder dan tidak memengaruhi hasil. Semua kolom bersifat **kondisional pada petunjuk**,
bukan pada bukti. Kolom "Micro, min 0,1" adalah sensitivitas untuk kasus lot minimum GOLD di Micro ternyata lebih
besar. Kasus itu belum terbukti dan belum terbantah.

Validasi silang: baris Standard cocok dengan tabel amandemen 01 bagian 2 (1.230 dan 2.130 pada arm 1%).

### 5.1 SL maksimum (USD/oz) pada lot minimum, modal USD 100

| Arm risiko | Standard (100 oz/lot, min 0,01 = 1 oz) | Micro (1 oz/lot, min 0,01 = 0,01 oz) | Micro sensitivitas (1 oz/lot, min 0,1 = 0,1 oz) |
|---|---|---|---|
| 0,5% | 0,20 | 49,70 | 4,70 |
| 1% | 0,70 | 99,70 | 9,70 |
| 2% | 1,70 | 199,70 | 19,70 |
| 3% | 2,70 | 299,70 | 29,70 |
| 5% | 4,70 | 499,70 | 49,70 |
| 7% | 6,70 | 699,70 | 69,70 |

### 5.2 Modal minimum (USD) pada arm 1%

| SL (USD/oz) | Standard | Micro (min 0,01) | Micro sensitivitas (min 0,1) |
|---|---|---|---|
| 12 | 1.230,00 | 12,30 | 123,00 |
| 15 | 1.530,00 | 15,30 | 153,00 |
| 18 | 1.830,00 | 18,30 | 183,00 |
| 21 | 2.130,00 | 21,30 | 213,00 |

Cara membaca tabel:
- **Standard:** di modal USD 100, SL maksimum pada arm 7% hanya 6,70 USD/oz, jauh di bawah SL wajar 12–21.
  Faktanya sama dengan amandemen 01: tidak ada arm yang muat.
- **Micro, kalau lot minimumnya 0,01:** semua arm 0,5–7% muat dengan modal USD 100 untuk SL 12–21 USD/oz.
  Granularitasnya 100 kali lebih halus, sesuai klaim TRADING_PLAN §3.2 butir 1.
- **Micro, kalau lot minimumnya 0,1:** modal USD 100 hanya cukup sampai SL 9,70 pada arm 1%. Akibatnya SL wajar
  12–21 butuh modal USD 123–213. Dalam kasus ini tangga modal kemungkinan berhenti di anak tangga **250**.
  Penentuannya tetap lewat kriteria 3.3 amandemen 01 dengan spec qualified, bukan dari tabel ini.
- Tabel ini belum memperhitungkan margin, leverage, stop-out, komisi, dan swap akun Micro. Semua itu belum
  diketahui, dan masing-masing bisa membuat akun gugur menurut kriteria 3.2 amandemen 01.

## 6. Yang tidak ditemukan dan draf pertanyaan ke support XM

Semua butir C1 dan C2 di bagian 3, kedua butir C3 di bagian 4, dan entitas regulasi untuk klien Indonesia
belum ditemukan. Draf berikut bisa dikirim owner lewat live chat atau email support XM. Draf ini sengaja **tidak
memuat data pribadi**. Owner hanya menambahkan nomor akun kalau support memintanya.

> Hello XM Support,
>
> I am a retail client resident in Indonesia. Please answer in writing, with a link to the official page or
> document for each answer:
>
> 1. Which XM entity and which Client Agreement (title and version date) apply to a new retail client resident
>    in Indonesia?
> 2. Which account types are available to me (Standard, Micro, Ultra Low Standard, Ultra Low Micro, Shares,
>    other)? Can each of them trade GOLD (XAUUSD)? Is a **demo account** available for each type, on MT5?
> 3. For GOLD on each account type: contract size per 1 lot (oz), minimum lot, lot step, maximum lot per order,
>    and maximum total volume.
> 4. For GOLD on each account type: maximum leverage (and any equity-based leverage tiers), margin requirement,
>    margin call level and stop-out level.
> 5. Account base currency options for each type. Is the Micro account denominated in USD or in cents?
> 6. For GOLD on each account type: commission per lot per side, published minimum and typical spread, current
>    swap long and swap short (and the triple-swap day), trading hours in server time, the daily break, and the
>    server time zone (including DST rules).
> 7. Does your Client Agreement permit me to export historical GOLD prices (tick or M1) from MT5 or from your
>    website for **private, non-commercial research only**, with no redistribution? Please cite the clause
>    number.
>
> Thank you.

Pertanyaan terpisah untuk Dukascopy (C3), bisa dikirim lewat formulir kontak resmi mereka:

> Do your Terms of Use and the Historical Data Export page permit downloading XAU/USD tick or M1 history for
> private, non-commercial research stored locally, with no redistribution? Does the clause against "building a
> database" apply to that use? Please cite the clause and the version date.

## 7. Langkah selanjutnya (urutan TRADING_PLAN §8 tidak berubah)

1. Owner mengirim pertanyaan di bagian 6 dan menyimpan jawaban tertulisnya, termasuk tangkapan layar dan tanggal.
2. Owner membuka halaman spesifikasi GOLD dan jenis akun XM dari browsernya sendiri (situs XM menolak akses dari
   kontainer cloud), lalu mengirim URL beserta tangkapan layarnya.
3. Kalau XM menyediakan akun demo Micro untuk GOLD, jalankan B4b: `export_mt5_symbol_spec.py` saat login ke demo
   tersebut, dengan `--out` ke folder lain.
4. D6 (ambang 20% dan tangga modal) tetap menunggu konfirmasi owner. Laporan ini tidak mengubahnya.
5. Spesifikasi baru boleh berstatus `qualified` setelah ada ekspor demo dan bukti biaya, lalu ditinjau (B17).
   Urutan backtest → demo → live 0,25% → risiko penuh tetap berlaku. Akun Micro tidak mempercepatnya.

## 8. Delta untuk dokumen induk (DITERAPKAN atas persetujuan owner)

Awalnya teks di bawah hanya usulan, karena owner melarang perubahan pada dokumen induk. Setelah owner menyetujui,
keduanya diterapkan ke log master v1.24 dan blocker matrix (B17). Checklist dan `web/progres.html` tetap tidak
diubah.

Usulan baris delta untuk `XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md` (B17):

> **v1.24 delta.** B17: preliminary broker research (C1–C3) is recorded in
> [XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md](XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md). XM and Dukascopy primary pages
> returned HTTP 403 to the cloud container. Only unverified search leads exist (XM Micro: 1 lot GOLD = 1 oz; min
> 0.01 lot). C2 is UNANSWERED, C1 and C3 are NOT FOUND. B17 stays NOT STARTED and still needs the owner's demo
> exports (B4, B4b) and written XM answers.

Usulan entri log master v1.24:

> **v1.24 (preliminary broker evidence, 8 Dec):** Web research for checklist items C1–C3 is published as a
> PRE-EVIDENCE report. The XM and Dukascopy sites refused the cloud container (HTTP 403 after the hosts were
> allowed). No figure is verified from a primary source, so C2 is unanswered, C1 and C3 are NOT FOUND, and
> O-H1 stays BLOCKED. Unverified leads suggest an XM Micro GOLD lot of 1 oz. If the minimum lot is 0.01, spec
> arithmetic (`required_equity`, `max_stop_at_min_lot`) puts the minimum capital at USD 12.30–21.30 for SL 12–21
> at the 1% arm. If it is 0.1, the minimum is USD 123–213. A ready-to-send question list for XM support is
> included. B17, D6, gates and verdicts are unchanged.
