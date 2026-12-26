# Prosedur unduh U1: XAU/USD M15 bid 2010–2019

25 Des 2026, diperbarui 26 Des · Status: **DRAFT, belum direview, dan bukan izin unduh** · Dokumen saja: tidak ada data harga yang diunduh atau dibuka, dan tidak ada backtest

Ini persiapan langkah 4 di [§6 rencana riset](https://github.com/2013tib-droid/Xauusd/blob/5395e35c9c5744b62f1f119c9c79de96af2ae9d6/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#6-urutan-izin), yang terkunci pada `5395e35`. Bila ada yang berbeda, rencana yang berlaku. Unduhan dikerjakan **owner sendiri** di aplikasi JForex, karena butuh login. Sesi Claude tidak mengunduh.

## 1. Syarat sebelum mulai

Semua harus terpenuhi:

- [x] Kalender U3 sudah masuk ke PR kode H1 ([#222](https://github.com/2013tib-droid/Xauusd/pull/222)) dan [sudah direview](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078554235) di `354214e`. SHA-256-nya `5d44321a45dc53cff6b6c8232e62b10081ec28b7a99255fb652c469beb41bb18`. Libur bursa AS memakai kalender NYSE, bukan CME, [atas persetujuan owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078551353).
- [x] Jumlah hari yang dilewati (§2.1 rencana) [sudah diterima owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078364724): **237** dari 2.070 hari di penemuan, **42** dari 401 di validasi, dan **34** dari 381 di holdout.
- [x] Jam mulai jeda harian [sudah diputuskan owner](#6-yang-belum-pasti) 26 Des 2026, dan `cekdata` sudah diperbaiki di [#228](https://github.com/2013tib-droid/Xauusd/pull/228) (`65eb179`).
- [ ] Kode H1 sudah lolos review independen dan dikunci pada satu SHA. SHA itu harus sudah memuat #228. Tanpa itu, kode H1 menolak data berjadwal lama. Saat ini #222 (`2a4d2aa`) belum memuatnya.
- [ ] Dokumen ini sudah direview.
- [ ] Owner sudah membaca ketentuan Dukascopy yang berlaku untuk akunnya.
- [ ] Izin di [§7](#7-teks-izin-owner-untuk-u1) sudah diposting dengan semua tempat kosong terisi.

**Hak pakai belum dikonfirmasi.** [Ketentuan situs Dukascopy](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) hanya membolehkan pemakaian pribadi non-komersial, melarang menyusun basis data dari situsnya, dan melarang alat otomatis tanpa izin tertulis. Ketentuan untuk ekspor lewat akun JForex belum dibaca di proyek ini.

## 2. Siapkan folder dan kode

Di PowerShell, dari folder repo:

```powershell
git fetch origin
git checkout --detach <SHA KODE H1>
git status --short          # harus kosong
mkdir data\raw\u1           # data\raw\ diabaikan Git
```

Berkas harga tidak boleh di-commit, diunggah ke sesi Claude, atau dibagikan.

## 3. Ekspor dari JForex

1. Pasang JForex dari situs resmi Dukascopy, lalu login dengan akun demo. Kata sandi hanya diketik di aplikasi itu.
2. Buka **Tools → Historical Data Manager**, lalu pilih ekspor.
3. Isi pengaturan ini, dan simpan tangkapan layarnya secara pribadi:

| Pengaturan | Isi | Alasan |
|---|---|---|
| Instrumen | XAU/USD | §3.2 rencana |
| Jenis dan periode | Candle waktu, 15 menit | §3.2 rencana |
| Sisi harga | **Bid** saja | Engine menghitung ask dari bid + spread |
| Mulai | 2010-01-01 00:00 | §3 rencana |
| Akhir | Bar terakhir dibuka 2019-12-31 23:45 | Satu bar dari 2020 membuat berkas ditolak |
| Zona waktu | **UTC** (bisa tertulis GMT). Bukan EET, bukan waktu lokal. | Jam London, New York dan WIB dihitung dari UTC |
| Filter bar datar | Buang akhir pekan, jeda pasar dan libur. Di API namanya [`WEEKENDS`](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/Filter.html). | Bar datar menutup celah yang dipakai `cekdata` untuk memeriksa zona |
| Format | CSV, pemisah koma, desimal titik | Dibaca engine |
| Format tanggal | `yyyy-MM-dd HH:mm:ss` | Tanggal yang diawali hari bisa tertukar dengan bulan |

4. Simpan ke `data\raw\u1\` dengan nama `u1_mentah.csv`. Bila tidak bisa sekali jalan, ekspor per tahun tanpa tumpang tindih: `u1_2010.csv` sampai `u1_2019.csv`.
5. Catat versi JForex, jenis akun, dan jam unduh (UTC).

**Berhenti dan lapor** bila salah satu pengaturan tidak tersedia. Jangan menggantinya dengan ekspor di situs web, skrip, atau sumber lain.

Jangan membuka berkasnya di Excel, karena format tanggal dan angkanya bisa berubah. Jangan melihat grafik 2010–2019.

## 4. SHA-256 dan format kolom

**Catat SHA-256 berkas mentah lebih dulu**, sebelum berkas dibaca program lain:

```powershell
Get-ChildItem data\raw\u1\*.csv | ForEach-Object { $_.IsReadOnly = $true }
Get-FileHash data\raw\u1\*.csv -Algorithm SHA256 | Format-List
```

**Format yang dibutuhkan engine** (`xauusd/data.py`):

```csv
Datetime,Open,High,Low,Close,Volume
```

| Kolom | Isi |
|---|---|
| `Datetime` | Jam **buka** bar, UTC, misalnya `2010-01-04 00:00:00` |
| `Open`, `High`, `Low`, `Close` | Harga bid, desimal titik |
| `Volume` | Volume Dukascopy. Tidak dipakai H1. |

Header seperti `Time (UTC)` **tidak dikenali** engine: semua bar terbaca sebagai tahun 1970. Karena itu berkas mentah disalin ke format di atas dengan skrip ini. Skrip hanya mengganti header, menyeragamkan penulisan tanggal, dan menyambung berkas. Angka harga disalin apa adanya dan tidak ditampilkan.

Simpan sebagai `data\raw\u1\siapkan_u1.py`:

```python
import csv, re, sys
from collections import Counter
from datetime import datetime
from pathlib import Path

*masuk, keluar = map(Path, sys.argv[1:])
STEMPEL = re.compile(r"(\d{4})[.-](\d\d)[.-](\d\d)[ T](\d\d):(\d\d)(?::00(?:\.0+)?)?")
ANGKA = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
baris, lalu, tahun, bulan, volume_nol = [], None, Counter(), set(), 0

for f in masuk:
    with f.open(encoding="utf-8-sig", newline="") as h:
        baca = csv.reader(h)
        kepala = [k.strip().lower() for k in next(baca)]
        if not re.search(r"utc|gmt", kepala[0]) or kepala[1:] != ["open", "high", "low", "close", "volume"]:
            sys.exit(f"DITOLAK {f.name}: header {kepala}")
        for n, b in enumerate(baca, 2):
            b = [x.strip() for x in b]
            m = STEMPEL.fullmatch(b[0]) if len(b) == 6 else None
            if not m or not all(ANGKA.fullmatch(x) for x in b[1:]):
                sys.exit(f"DITOLAK {f.name} baris {n}: format tanggal atau angka")
            t = datetime(*map(int, m.groups()))
            if not datetime(2010, 1, 1) <= t < datetime(2020, 1, 1):
                sys.exit(f"DITOLAK {f.name} baris {n}: {t} di luar 2010-2019")
            if t.minute % 15 or (lalu and t <= lalu):
                sys.exit(f"DITOLAK {f.name} baris {n}: {t} bukan M15, ganda, atau tidak urut")
            if t.weekday() == 5:
                sys.exit(f"DITOLAK {f.name} baris {n}: {t} hari Sabtu, filter bar datar salah")
            lalu = t
            tahun[t.year] += 1
            bulan.add((t.year, t.month))
            volume_nol += float(b[5]) == 0
            baris.append(",".join([f"{t:%Y-%m-%d %H:%M:%S}", *b[1:]]))

kosong = [f"{y}-{m:02d}" for y in range(2010, 2020) for m in range(1, 13) if (y, m) not in bulan]
print(f"{len(baris)} bar, {baris[0][:19] if baris else '-'} s.d. {lalu}, volume nol: {volume_nol}")
print("Bar per tahun:", dict(sorted(tahun.items())))
if kosong:
    sys.exit(f"DITOLAK: bulan tanpa data: {', '.join(kosong)}")
if baris[0][:10] >= "2010-01-05" or lalu < datetime(2019, 12, 28):
    sys.exit("DITOLAK: bar pertama harus sebelum 2010-01-05, bar terakhir sejak 2019-12-28")
with keluar.open("x", encoding="utf-8", newline="\n") as h:
    h.write("Datetime,Open,High,Low,Close,Volume\n" + "\n".join(baris) + "\n")
print("SELESAI:", keluar)
```

Jalankan, lalu catat SHA-256 hasilnya. **SHA berkas hasil inilah yang nanti disebut di izin run H1.** Bila ekspornya per tahun, tulis semua berkas mentah berurutan sebelum nama berkas hasil.

```powershell
py -3.12 data\raw\u1\siapkan_u1.py data\raw\u1\u1_mentah.csv data\raw\u1\U1_XAUUSD_M15_BID_2010_2019.csv
Get-FileHash data\raw\u1\siapkan_u1.py, data\raw\u1\U1_XAUUSD_M15_BID_2010_2019.csv -Algorithm SHA256 | Format-List
```

Skrip juga menolak berkas yang bar pertamanya sejak 2010-01-05 atau bar terakhirnya sebelum 2019-12-28. Batas ini sama dengan penjaga di kode H1 ([P8](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330)).

**Bila hasilnya DITOLAK:** ekspor boleh diulang **satu kali**, hanya bila penyebabnya pengaturan yang tidak sama dengan §3 di atas atau unduhan yang terputus. Berkas lama disimpan, dan SHA keduanya dicatat. Selain itu, berhenti dan lapor. Bulan tanpa data bukan alasan mengulang, kecuali unduhannya terbukti terputus.

## 5. Cekdata

```powershell
py -3.12 -m xauusd.cekdata --data data\raw\u1\U1_XAUUSD_M15_BID_2010_2019.csv --source-tz UTC --now 2020-01-01 | Tee-Object data\raw\u1\cekdata_u1.txt
echo $LASTEXITCODE
```

Zona waktunya `UTC` karena itu yang dipilih saat ekspor, bukan karena `cekdata` memilihnya. `--now` mencegah catatan "bar terakhir sudah lama", yang pasti muncul untuk data 2019.

> **Jangan menjalankan perintah `xauusd.run` yang disarankan `cekdata` di akhir keluarannya.** Itu backtest, dan belum diizinkan.

| Hasil | Tindakan |
|---|---|
| **LAYAK** atau **BOLEH LANJUT**, dan jeda hariannya terhitung | Laporkan semua catatan `!`. Run tetap menunggu izin langkah 5 di §6 rencana. |
| LAYAK atau BOLEH LANJUT, tetapi tertulis "0 jeda harian" atau "Tidak ada celah" | **Berhenti dan lapor.** Bar datar kemungkinan masih ada, dan `cekdata` tidak menghentikannya sendiri. |
| **JANGAN LANJUT**, atau perintahnya gagal | Ikuti bagian berikut. |

**Salin jumlah jeda ke catatan.** Bagian "Jam mulai jeda harian" di keluaran `cekdata` menghitung jeda yang mulai 17.00, 17.15 dan jam lain (New York), sebelum dan sejak 21 Sep 2015. Hitungan ini hanya informasi dan tidak mengubah verdikt. Dari sini terlihat jadwal mana yang dipakai data Dukascopy. Bila bagian itu tidak muncul, tidak ada jeda harian yang terhitung: **berhenti dan lapor**.

### Bila cekdata memberi JANGAN LANJUT

1. **Berhenti.** Jangan jalankan H1, dan jangan hapus berkas apa pun.
2. **Laporkan** semua temuan `✗` dan catatan di bawah sebagai komentar di #219.
3. **IQA dari sesi lain mencari sebabnya** dari keluaran `cekdata`, tanpa mengubah data.
4. **Owner memutuskan** secara tertulis:

| Sebab | Pilihan |
|---|---|
| Ekspor tidak sesuai §3 di atas | Izin baru untuk satu ekspor ulang |
| Pemeriksaan `cekdata` keliru untuk data ini | Perbaikan lewat PR sendiri, diuji dengan data sintetis dan direview. SHA kode berubah, jadi izin baru diperlukan. |
| Datanya memang rusak atau tidak lengkap | U1 tidak dipakai. Sumber lain tidak ada di §3.2 rencana, jadi butuh dokumen dan izin baru, atau riset berhenti. |

**Yang dilarang:** menambal atau menghapus bar, mengisi celah, memotong tahun yang bermasalah, mencoba zona lain sampai lolos, melonggarkan ambang `cekdata`, atau mengganti sumber sendiri.

### Catatan yang diposting

Tanpa harga, tangkapan layar, atau identitas akun.

```text
Catatan U1
Izin owner (tautan):
SHA kode H1:
JForex versi / jenis akun / jam unduh (UTC):
Pengaturan ekspor sama dengan §3 prosedur: ya / tidak
Berkas mentah (nama, byte, SHA-256, tiap berkas):
Ekspor ulang: tidak / ya, sebab:
SHA-256 siapkan_u1.py:
Berkas engine (nama, byte, SHA-256):
Jumlah bar, bar pertama, bar terakhir, volume nol:
Bar per tahun:
--source-tz: UTC
Verdikt cekdata dan exit code:
Jeda sebelum 21 Sep 2015 (17.00 / 17.15 / jam lain):
Jeda sejak 21 Sep 2015 (17.00 / 17.15 / jam lain):
Judul temuan ! dan ✗:
```

## 6. Yang belum pasti

- **Jam mulai jeda harian: sudah diputuskan owner, tetapi buktinya lemah.** Sebelum 21 Sep 2015, `cekdata` menerima jeda yang mulai tepat 17.00 atau 17.15 New York. Sejak tanggal itu hanya 17.00.
  - Dasarnya **ringkasan mesin pencari** atas [pengumuman CME](https://www.cmegroup.com/tools-information/lookups/advisories/electronic-trading/20150914.html), bukan kutipan resmi. Teks aslinya belum dibaca siapa pun di proyek ini, dan jam New York adalah hasil konversi dari jam Chicago.
  - **Jadwal Dukascopy sendiri belum diketahui.** Bila jedanya mulai di jam lain, atau tetap 17.15 jauh sesudah tanggal itu, `cekdata` bisa memberi JANGAN LANJUT walaupun zonanya benar. Aturan §5 di atas tetap berlaku.
- **Nama menu dan pilihan ekspor JForex belum diperiksa di aplikasinya.** Manual resminya tidak bisa dibuka dari sesi penyusun. Letak menu berasal dari kutipan hasil pencarian.
- **Cakupan sejak 2010 belum terbukti.** `cekdata` tetap memberi LAYAK pada data sintetis yang baru mulai Juli 2012, jadi kelengkapan bulan diperiksa skrip di §4.
- **Usulan dokumen ini, bukan isi rencana:** syarat setiap bulan punya data, batas satu kali ekspor ulang, dan aturan "0 jeda harian".

## 7. Teks izin owner untuk U1

Posting sebagai komentar di #219, **hanya bila semua syarat lain di §1 terpenuhi dan setiap kalimatnya benar**. Izin tidak berlaku selama masih ada tempat kosong.

```text
Izin owner, <TANGGAL>: saya mengizinkan unduhan U1 sesuai §3.2 RENCANA_RISET_STRATEGI_BARU.md yang terkunci pada 5395e35, yaitu XAU/USD M15 bid 2010-01-01 sampai sebelum 2020-01-01 (UTC) dari Dukascopy, lewat ekspor resmi di aplikasi JForex.

Kode H1 dikunci pada SHA: <SHA KODE H1, 40 karakter>
Prosedur: PROSEDUR_UNDUH_U1.md pada SHA: <SHA PROSEDUR, 40 karakter>

Jumlah hari yang dilewati sudah saya terima: 237 di penemuan, 42 di validasi dan 34 di holdout. Saya sudah membaca ketentuan Dukascopy yang berlaku untuk akun saya, dan data ini hanya untuk riset pribadi non-komersial.

Izin ini mencakup satu ekspor, pencatatan SHA-256, dan cekdata. Ekspor boleh diulang satu kali sebelum cekdata, hanya bila pengaturannya salah atau unduhannya terputus. Bila cekdata memberi JANGAN LANJUT, pekerjaan berhenti dan dilaporkan ke saya. Data tidak ditambal dan tidak di-commit.

Ini bukan izin menjalankan H1 atau backtest lain, dan bukan izin untuk U4 atau U5. Run penemuan H1 menunggu izin tersendiri yang menyebut SHA kode dan SHA data. Aturan §2–§5 tidak berubah.
```
