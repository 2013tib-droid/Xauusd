# Prosedur unduh U1: XAU/USD M15 bid 2010–2019

25 Des 2026, diperbarui 26 Des · Status: **DRAFT, dan bukan izin unduh** · [review `f5fecc3`](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8083713817): PASS WITH CONDITIONS, K1–K4 dan S1–S5 sudah dikerjakan · [pemeriksaan `705e395`](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8084543071): PASS WITH CONDITIONS, L1 dan L2 sudah dikerjakan · Perubahan sesudah `705e395` menunggu pemeriksaan singkat · Dokumen saja: **emas belum diunduh**, dan tidak ada backtest. Owner mengekspor perak satu bulan sebagai [uji layar ekspor](#6-yang-belum-pasti).

Ini persiapan langkah 4 di [§6 rencana riset](https://github.com/2013tib-droid/Xauusd/blob/5395e35c9c5744b62f1f119c9c79de96af2ae9d6/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#6-urutan-izin), yang terkunci pada `5395e35`. Bila ada yang berbeda, rencana yang berlaku. Unduhan dikerjakan **owner sendiri** di aplikasi JForex, karena butuh login. Sesi Claude tidak mengunduh.

## 1. Syarat sebelum mulai

Semua harus terpenuhi:

- [x] Kalender U3 sudah masuk ke PR kode H1 ([#222](https://github.com/2013tib-droid/Xauusd/pull/222)) dan [sudah direview](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078554235) di `354214e`. SHA-256-nya `5d44321a45dc53cff6b6c8232e62b10081ec28b7a99255fb652c469beb41bb18`. Libur bursa AS memakai kalender NYSE, bukan CME, [atas persetujuan owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078551353).
- [x] Jumlah hari yang dilewati (§2.1 rencana) [sudah diterima owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078364724): **237** dari 2.070 hari di penemuan, **42** dari 401 di validasi, dan **34** dari 381 di holdout.
- [x] Jam mulai jeda harian [sudah diputuskan owner](#6-yang-belum-pasti) 26 Des 2026, dan `cekdata` sudah diperbaiki di [#228](https://github.com/2013tib-droid/Xauusd/pull/228) (`65eb179`).
- [x] Kode H1 sudah [lolos review independen](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8084187622) dan [dikunci owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8085103944) pada `3f05bb00cc35499325d4f9acb8b55dd7424ec4f8`, yang memuat #228. #222 sudah di-merge (`3d1d636`), dan kuncinya tetap di SHA itu.
- [ ] Perubahan dokumen ini sesudah `705e395` (L1, L2, folder kerja VPS dan hasil uji JForex) sudah diperiksa sesi lain.
- [ ] Owner sudah membaca ketentuan Dukascopy yang berlaku untuk akunnya.
- [ ] Izin di [§7](#7-teks-izin-owner-untuk-u1) sudah diposting dengan semua tempat kosong terisi.

**Hak pakai belum dikonfirmasi.** [Ketentuan situs Dukascopy](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) hanya membolehkan pemakaian pribadi non-komersial, melarang menyusun basis data dari situsnya, dan melarang alat otomatis tanpa izin tertulis. Ketentuan untuk ekspor lewat akun JForex belum dibaca di proyek ini.

## 2. Siapkan folder dan kode

Dikerjakan di VPS, **hanya di dalam `C:\QuantLab\riset`**, sesuai [pengecualian owner atas HOLD VPS](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-8085116760). Tanpa restart, task baru, atau perubahan MT5 dan deployment.

**Jangan menjalankan `git checkout` di folder lain di `C:\QuantLab`**, seperti `repo`, `wt` atau `wt-b22d`. Itu mengubah versi yang dipakai deployment atau B22d. Karena itu U1 memakai klon baru sendiri, bukan worktree dari `C:\QuantLab\repo`.

Di PowerShell. Pakai jendela yang sama sampai §5.

```powershell
$env:PYTHONUTF8 = "1"                                  # supaya tanda ✓ dan ✗ tidak menjadi ?
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Kode = "C:\QuantLab\riset\wt-u1"                      # klon khusus U1
$Py = "C:\QuantLab\riset\venv\Scripts\python.exe"      # venv riset yang sudah ada
$U1 = "$Kode\data\raw\u1"                              # ekspor ulang: "$Kode\data\raw\u1_ulang"
Test-Path $Kode                                        # harus False
git clone https://github.com/2013tib-droid/Xauusd.git $Kode
git -C $Kode checkout --detach 3f05bb00cc35499325d4f9acb8b55dd7424ec4f8
```

Bila `Test-Path` memberi `True`, atau ada perintah yang gagal, berhenti di sini. Bila semuanya berhasil, lanjutkan:

```powershell
Set-Location $Kode -ErrorAction Stop
git rev-parse --show-toplevel HEAD                     # harus C:/QuantLab/riset/wt-u1, lalu 3f05bb00...
git status --short                                     # harus kosong
& $Py -c "import sys, pandas, tzdata; print(sys.version.split()[0], pandas.__version__)"   # harus 3.12.10 3.1.2
mkdir $U1                                              # data\raw\ diabaikan Git
```

Bila salah satunya tidak sesuai, jangan lanjut. Jangan memasang atau memperbarui Python dan paketnya tanpa keputusan owner. Masalah di langkah ini bukan data yang ditolak, jadi tidak memakai jatah ekspor ulang.

Berkas harga tidak boleh di-commit, diunggah ke sesi Claude, atau dibagikan.

## 3. Ekspor dari JForex

1. Buka JForex yang sudah terpasang di VPS, lalu login dengan akun demo. Kata sandi hanya diketik di aplikasi itu.
2. Ubah zona waktu di **Settings → Preferences → General → Time Zone** menjadi **UTC**. Bawaannya EET.
3. Buka **View → Historical Data Manager**, lalu isi pengaturan ini:

| Pengaturan | Isi | Alasan |
|---|---|---|
| Instrumen | **Hanya XAU/USD** yang tercentang | §3.2 rencana |
| Interval | 15 menit (`15 Mins`) | §3.2 rencana |
| Sisi harga | **BID** saja. **Lepas centang ASK**, karena bawaannya keduanya tercentang. | Engine menghitung ask dari bid + spread |
| Tanggal mulai | 2010-01-01 | §3 rencana |
| Tanggal akhir | 2019-12-31. Jangan memilih 2020-01-01. | Satu bar dari 2020 membuat berkas ditolak |
| SETTINGS: format | CSV, pemisah koma. Desimalnya harus titik. | Dibaca engine |
| SETTINGS: format tanggal | `yyyy.MM.dd HH:mm:ss` | Bentuk yang keluar di uji. Skrip juga menerima tanda hubung, tetapi menolak tanggal yang diawali hari. |
| SETTINGS: folder tujuan | `C:\QuantLab\riset\wt-u1\data\raw\u1` (`$U1`) | Hanya folder ini yang dipakai §4 |

4. **Periksa sekali lagi sebelum menekan DOWNLOAD**, lalu simpan tangkapan layarnya secara pribadi:
   - gulir seluruh daftar instrumen: hanya XAU/USD yang tercentang, dan XAG/USD bekas uji sudah dilepas;
   - BID tercentang, ASK tidak;
   - zona waktu masih UTC, dan tanggal, interval serta folder tujuan sama dengan tabel di atas.
5. Tekan **DOWNLOAD**. Bila tidak bisa sekali jalan, pecah per tahun tanpa tumpang tindih, dari 1 Januari sampai 31 Desember. Kesepuluhnya tetap dihitung **satu ekspor**.
6. **Jangan mengganti nama berkasnya.** JForex memberi nama sendiri, dan isi berkas tidak menyebut instrumen atau sisi harga, jadi nama itu satu-satunya penanda di berkasnya. Dari pola di uji, namanya seharusnya `XAUUSD_15 Mins_Bid_2010.01.01_2019.12.31.csv`.
7. Catat versi JForex, jenis akun, dan jam unduh (UTC).

**Filter bar datar tidak ada di layar ekspor, dan itu bukan alasan berhenti** (keputusan owner 26 Des 2026). Pemeriksaan bar datar di §4 tetap berlaku penuh. Bila bar datar ditemukan saat pasar tutup, berkas tetap DITOLAK dan [jalur berhenti](#bila-harus-berhenti) berlaku. Ekspor ulang kemungkinan besar tidak memperbaikinya, karena tidak ada filter yang bisa diubah.

Bila pengaturan **lain** di tabel tidak tersedia, ikuti [Bila harus berhenti](#bila-harus-berhenti). Lakukan hal yang sama bila berkas ASK atau instrumen lain ikut terunduh, atau nama berkasnya tidak mengikuti pola itu: lapor dulu, jangan langsung mengekspor ulang. Jangan mengganti cara ini dengan ekspor di situs web, skrip, atau sumber lain.

Jangan membuka berkasnya di Excel, karena format tanggal dan angkanya bisa berubah. Jangan melihat grafik 2010–2019.

## 4. SHA-256 dan format kolom

**Catat SHA-256 berkas mentah lebih dulu**, sebelum berkas dibaca program lain:

```powershell
Get-ChildItem $U1\*.csv | ForEach-Object { $_.IsReadOnly = $true }
Get-FileHash $U1\*.csv -Algorithm SHA256 | Format-List
$Mentah = @((Get-ChildItem "$U1\XAUUSD_15 Mins_Bid_*.csv" | Sort-Object Name).FullName)
$Mentah; $Mentah.Count                                 # harus 1, atau 10 bila dipecah per tahun
(Get-ChildItem $U1 -File).Count                        # harus sama: tidak ada berkas lain
```

Bila jumlahnya tidak sesuai, jangan jalankan skripnya. Ikuti [Bila harus berhenti](#bila-harus-berhenti).

**Format yang dibutuhkan engine** (`xauusd/data.py`):

```csv
Datetime,Open,High,Low,Close,Volume
```

| Kolom | Isi |
|---|---|
| `Datetime` | Jam **buka** bar, UTC, misalnya `2010-01-04 00:00:00` |
| `Open`, `High`, `Low`, `Close` | Harga bid, desimal titik |
| `Volume` | Volume Dukascopy. Tidak dipakai H1. |

Header seperti `Time (UTC)` **tidak dikenali** engine: semua bar terbaca sebagai tahun 1970. Karena itu berkas mentah disalin ke format di atas dengan skrip ini. Skrip hanya mengganti header, menyeragamkan penulisan tanggal, dan menyambung berkas. Tidak ada bar yang dihapus atau diubah. Angka harga disalin apa adanya dan tidak ditampilkan.

```python
import csv, re, sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
M15, JAM = timedelta(minutes=15), timedelta(hours=1)
WAKTU = re.compile(r"(?:utc|gmt) time|(?:date ?)?time ?\((?:utc|gmt)\)")
STEMPEL = re.compile(r"(\d{4})[.-](\d\d)[.-](\d\d)[ T](\d\d):(\d\d)(?::00(?:\.0+)?)?")
ANGKA = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


def ke_ny(t):
    return t.replace(tzinfo=timezone.utc).astimezone(NY)


def pasar_tutup(w):
    hari, menit = w.weekday(), w.hour * 60 + w.minute
    return (17 * 60 + 15 <= menit < 18 * 60 or hari == 5
            or hari == 4 and menit >= 17 * 60 + 15 or hari == 6 and menit < 18 * 60)


*masuk, keluar = map(Path, sys.argv[1:])
baris, lalu, tahun, bulan, hari_jeda = [], None, Counter(), set(), set()
sabtu = akhir_pekan = datar_tutup = datar_lain = 0

for f in masuk:
    with f.open(encoding="utf-8-sig", newline="") as h:
        baca = csv.reader(h)
        kepala = [k.strip().lower() for k in next(baca, [""])]
        if not WAKTU.fullmatch(kepala[0]) or kepala[1:] != ["open", "high", "low", "close", "volume"]:
            sys.exit(f"DITOLAK {f.name}: header {kepala}")
        for n, b in enumerate(baca, 2):
            b = [x.strip() for x in b]
            m = STEMPEL.fullmatch(b[0]) if len(b) == 6 else None
            if not m or not all(ANGKA.fullmatch(x) for x in b[1:]):
                sys.exit(f"DITOLAK {f.name} baris {n}: format tanggal atau angka")
            t = datetime(*map(int, m.groups()))
            if not datetime(2010, 1, 1) <= t < datetime(2020, 1, 1):
                sys.exit(f"DITOLAK {f.name} baris {n}: {t} di luar 2010-2019. Lapor dulu, jangan ekspor ulang")
            if t.minute % 15 or (lalu and t <= lalu):
                sys.exit(f"DITOLAK {f.name} baris {n}: {t} bukan M15, ganda, atau tidak urut")
            if lalu and t - lalu > M15:  # celah, dengan definisi yang sama dengan cekdata
                mulai = lalu + M15
                if (24 * JAM <= t - mulai <= 96 * JAM and ke_ny(mulai).weekday() in (4, 5)
                        and ke_ny(t).weekday() in (6, 0)):
                    akhir_pekan += 1
                elif t - mulai <= 2 * JAM:
                    hari_jeda.add(ke_ny(mulai + 6 * JAM).date())
            if len({float(x) for x in b[1:5]}) == 1 and float(b[5]) == 0:
                if pasar_tutup(ke_ny(t)):
                    datar_tutup += 1
                else:
                    datar_lain += 1
            sabtu += t.weekday() == 5
            lalu = t
            tahun[t.year] += 1
            bulan.add((t.year, t.month))
            baris.append(",".join([f"{t:%Y-%m-%d %H:%M:%S}", *b[1:]]))

print(f"{len(baris)} bar, {baris[0][:19] if baris else '-'} s.d. {lalu}")
print("Bar per tahun:", dict(sorted(tahun.items())))
print(f"Akhir pekan: {akhir_pekan}, jeda harian: {len(hari_jeda)}")
print(f"Bar datar bervolume nol: {datar_tutup} saat pasar tutup, {datar_lain} di jam lain")

salah = []
kosong = [f"{y}-{m:02d}" for y in range(2010, 2020) for m in range(1, 13) if (y, m) not in bulan]
if kosong:
    salah.append(f"bulan tanpa data: {', '.join(kosong)}")
if not baris or baris[0][:10] >= "2010-01-05" or lalu < datetime(2019, 12, 28):
    salah.append("bar pertama harus sebelum 2010-01-05, bar terakhir sejak 2019-12-28")
if sabtu:
    salah.append(f"{sabtu} bar di hari Sabtu UTC")
if datar_tutup:
    salah.append(f"{datar_tutup} bar datar bervolume nol saat pasar tutup")
if salah:
    sys.exit("DITOLAK: " + "; ".join(salah))
with keluar.open("x", encoding="utf-8", newline="\n") as h:
    h.write("Datetime,Open,High,Low,Close,Volume\n" + "\n".join(baris) + "\n")
print("SELESAI:", keluar)
```

Ambil skripnya langsung dari dokumen ini, supaya tidak berubah karena salin-tempel:

```powershell
& $Py -c "import re,subprocess as s; q=chr(96)*3; t=s.check_output(['git','show','<SHA PROSEDUR>:reports/riset_strategi_baru_20261225/PROSEDUR_UNDUH_U1.md']).decode('utf-8'); open('data/raw/siapkan_u1.py','w',encoding='utf-8',newline=chr(10)).write(re.search(q+r'python\n(.*?)'+q,t,re.S)[1])"
Get-FileHash data\raw\siapkan_u1.py -Algorithm SHA256 | Format-List
```

SHA-256 yang benar: `c1bac42a9b08952bc7fa21cf39f66dfb83ec7a1d9bd16ca9894816d0c594d1e3`. Bila skripnya disalin dengan tangan dan akhir barisnya CRLF: `8cbcca9ba4345a34994b490974386e1e197dd890ad89c40753413eb88bc05c33`. Selain keduanya, jangan dijalankan.

Jalankan, lalu catat SHA-256 hasilnya. **SHA berkas hasil inilah yang nanti disebut di izin run H1.** `$Mentah` berisi semua berkas mentah menurut urutan tahun, jadi perintahnya sama untuk satu berkas dan sepuluh berkas.

```powershell
& $Py data\raw\siapkan_u1.py $Mentah $U1\U1_XAUUSD_M15_BID_2010_2019.csv
Get-FileHash $U1\U1_XAUUSD_M15_BID_2010_2019.csv -Algorithm SHA256 | Format-List
```

**Skrip menolak**, tanpa menulis berkas hasil, bila ada:

- header, tanggal atau angka yang tidak sesuai format. Zona di header harus UTC atau GMT polos, jadi `GMT+2` dan `Local time` ditolak;
- bar di luar 2010–2019, bar yang bukan M15, ganda atau tidak urut, atau bar di hari Sabtu UTC;
- bulan tanpa data, atau ujung berkas di luar batas [P8](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330) kode H1;
- **bar datar bervolume nol saat pasar tutup**, walaupun hanya satu. Bar datar berarti open, high, low dan close-nya sama. Pasar tutup berarti bar yang dibuka Jumat 17.15 sampai sebelum Minggu 18.00, atau 17.15 sampai sebelum 18.00 di hari lain, jam New York.

Bar datar bervolume nol di jam lain, termasuk hari libur dan bar 17.00, hanya dihitung dan dilaporkan. Bar saat pasar tutup yang punya volume atau harganya bergerak tidak ditolak dan tidak dihitung terpisah. Jumlah akhir pekan dan jeda harian juga dilaporkan. Definisinya sama dengan `cekdata`, jadi bila angkanya berbeda, sebutkan di laporan. Sebagai pembanding, jadwal sintetis yang lengkap memberi 519 akhir pekan dan 2.063 jeda.

Bila hasilnya DITOLAK, ikuti [Bila harus berhenti](#bila-harus-berhenti).

## 5. Cekdata

**Cocokkan dulu tangkapan layar pengaturan dengan §3.** Sesudah `cekdata` dijalankan, ekspor ulang tidak boleh lagi dilakukan langsung.

```powershell
& $Py -m xauusd.cekdata --data $U1\U1_XAUUSD_M15_BID_2010_2019.csv --source-tz UTC --now 2020-01-01 | Tee-Object $U1\cekdata_u1.txt
echo $LASTEXITCODE
```

Zona waktunya `UTC` karena itu yang dipilih saat ekspor, bukan karena `cekdata` memilihnya. `--now` mencegah catatan "bar terakhir sudah lama", yang pasti muncul untuk data 2019.

> **Jangan menjalankan perintah `xauusd.run` yang disarankan `cekdata` di akhir keluarannya.** Itu backtest, dan belum diizinkan.

| Hasil | Tindakan |
|---|---|
| **LAYAK** atau **BOLEH LANJUT**, dan jeda hariannya terhitung | Laporkan semua catatan `!`. Run tetap menunggu izin langkah 5 di §6 rencana. |
| LAYAK atau BOLEH LANJUT, tetapi tertulis "0 jeda harian" atau "Tidak ada celah" | [Berhenti](#bila-harus-berhenti). `cekdata` tidak menghentikannya sendiri. |
| **JANGAN LANJUT**, atau perintahnya gagal | [Berhenti](#bila-harus-berhenti) |

**Salin jumlah jeda ke catatan.** Bagian "Jam mulai jeda harian" di keluaran `cekdata` menghitung jeda yang mulai 17.00, 17.15 dan jam lain (New York), sebelum dan sejak 21 Sep 2015. Hitungan ini hanya informasi dan tidak mengubah verdikt. Dari sini terlihat jadwal mana yang dipakai data Dukascopy. Bila bagian itu tidak muncul, tidak ada jeda harian yang terhitung, jadi [berhenti](#bila-harus-berhenti).

### Bila harus berhenti

Berlaku untuk semua keadaan berhenti di §3, §4 dan §5. Jalurnya sama:

1. **Berhenti.** Jangan jalankan H1, dan jangan hapus berkas apa pun.
2. **Lapor** sebagai komentar di #219: pesan penolakan atau semua temuan `✗`, dan catatan di bawah.
3. **IQA dari sesi lain mencari sebabnya**, tanpa mengubah data.
4. **Owner memutuskan** secara tertulis.

**Ekspor ulang paling banyak satu kali untuk seluruh U1, apa pun sebabnya.** Ekspor ulang berarti seluruh 2010–2019, bukan satu tahun saja.

- **Ekspor ulang langsung hanya boleh sebelum `cekdata` dijalankan.** Sesudah itu selalu lapor dulu dan tunggu keputusan owner, apa pun verdiktnya.
- **Sesudah run H1 dimulai, jatah ekspor ulang tertutup.** Sejak itu hanya [§4.2 rencana](https://github.com/2013tib-droid/Xauusd/blob/5395e35c9c5744b62f1f119c9c79de96af2ae9d6/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#42-batas-percobaan) yang berlaku.
- **Begitu ekspor kedua dibuat, berkas pertama tidak dipakai lagi**, juga bila ekspor kedua terputus atau ditolak.
- **Bila dua baris di bawah berlaku bersamaan, yang lebih ketat yang menang.** Baris "Ekspor kedua juga ditolak" mengalahkan semua baris lain, termasuk bila skrip atau `cekdata` ternyata keliru.

| Keadaan | Aturan |
|---|---|
| Ekspor terputus, atau pengaturannya terbukti tidak sama dengan §3 | Hanya sebelum `cekdata` dijalankan: boleh langsung diulang tanpa menunggu langkah 2–4, dan memakai jatah itu. Sesudahnya, lapor dulu. Buktinya pesan gagal dari JForex, tangkapan layar pengaturan, atau isi berkas. Tetap dicatat dan dilaporkan. Bila ragu, lapor dulu. |
| Ada bar di luar 2010–2019 | **Selalu lapor dulu**, juga bila sebabnya pengaturan. |
| Berkas ASK atau instrumen lain ikut terunduh, atau nama berkasnya di luar pola §3 | **Selalu lapor dulu**, juga bila sebabnya pengaturan. |
| Pemeriksaan skrip atau `cekdata` ternyata keliru untuk data ekspor pertama | Perbaikan lewat PR sendiri, diuji dengan data sintetis dan direview. SHA berubah, jadi izin baru diperlukan. Datanya tidak diekspor ulang. |
| Datanya rusak atau tidak lengkap | Owner memutuskan: memakai jatah ekspor ulang bila masih ada, atau U1 tidak dipakai. |
| **Ekspor kedua juga ditolak**, oleh skrip atau `cekdata` | **U1 tidak dipakai**, juga bila pemeriksaannya ternyata keliru. Tidak ada ekspor ketiga. Sumber lain tidak ada di §3.2 rencana, jadi butuh dokumen dan izin baru, atau riset berhenti. |

Untuk ekspor ulang, isi `$U1 = "$Kode\data\raw\u1_ulang"`, buat foldernya, ubah juga folder tujuan di SETTINGS JForex ke folder itu, lalu ulangi dari §3. Berkas lama tetap di folder pertama, dan SHA keduanya dicatat.

**Yang dilarang:** menambal atau menghapus bar, mengisi celah, memotong tahun yang bermasalah, mencoba zona lain sampai lolos, melonggarkan ambang `cekdata`, atau mengganti sumber sendiri.

### Catatan yang diposting

Tanpa harga, tangkapan layar, atau identitas akun.

```text
Catatan U1
Izin owner (tautan):
SHA kode H1:
JForex versi / jenis akun / jam unduh (UTC):
Pengaturan ekspor sama dengan §3 prosedur: ya / tidak
Saat DOWNLOAD hanya XAU/USD dan BID yang tercentang: ya / tidak
Berkas mentah (nama dari JForex, byte, SHA-256, tiap berkas):
Ekspor ke: 1 / 2 (ulang), sebab dan bukti:
SHA-256 siapkan_u1.py:
Hasil siapkan_u1.py: SELESAI / DITOLAK, pesan:
Berkas engine (nama, byte, SHA-256):
Jumlah bar, bar pertama, bar terakhir:
Bar per tahun:
Akhir pekan / jeda harian menurut skrip:
Akhir pekan / jeda harian menurut cekdata:
Bar datar bervolume nol saat pasar tutup / di jam lain:
--source-tz: UTC
Verdikt cekdata dan exit code:
Jeda sebelum 21 Sep 2015 (17.00 / 17.15 / jam lain):
Jeda sejak 21 Sep 2015 (17.00 / 17.15 / jam lain):
Judul temuan ! dan ✗:
```

## 6. Yang belum pasti

- **Jam mulai jeda harian: sudah diputuskan owner, tetapi buktinya lemah.** Sebelum 21 Sep 2015, `cekdata` menerima jeda yang mulai tepat 17.00 atau 17.15 New York. Sejak tanggal itu hanya 17.00.
  - Dasarnya **ringkasan mesin pencari** atas [pengumuman CME](https://www.cmegroup.com/tools-information/lookups/advisories/electronic-trading/20150914.html), bukan kutipan resmi. Teks aslinya belum dibaca siapa pun di proyek ini, dan jam New York adalah hasil konversi dari jam Chicago.
  - **Jadwal Dukascopy hanya diketahui sebagian.** [Halaman resminya](https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/) sekarang menulis jeda XAU/USD 21.00–22.00 GMT di musim panas dan 22.00–23.00 di musim dingin, yaitu mulai 17.00 New York. [Berita 8 Apr 2011](https://www.dukascopy.com/swiss/english/about/ournews/-dbl194921) menulis jeda satu jam per hari dan tutup Jumat 21.00 GMT. Jadwal di tahun lain belum terbukti. Bila jedanya mulai di jam lain, atau tetap 17.15 jauh sesudah tanggal itu, `cekdata` bisa memberi JANGAN LANJUT walaupun zonanya benar. Aturan §5 di atas tetap berlaku.
- **Layar ekspor JForex sudah diuji owner, tetapi hanya dengan perak satu bulan.** Pada 26 Des 2026 owner mengekspor XAG/USD M15 untuk 1–26 Des 2026 di VPS. Hasil di bawah adalah laporan owner. Sesi penyusun tidak menerima atau membuka berkasnya.
  - *Layar:* menunya View → Historical Data Manager, dan tidak ada menu Tools. Tidak ada filter bar datar yang ditemukan, dan ikon gerigi di sebelah Interval tidak membuka apa pun. BID dan ASK masing-masing menjadi berkas sendiri.
  - *Berkas Bid:* `XAGUSD_15 Mins_Bid_2026.12.01_2026.12.26.csv`, dengan header `Time (UTC),Open,High,Low,Close,Volume` dan tanggal berbentuk `9999.99.99 99:99:99`. `siapkan_u1.py` sudah menerima header dan bentuk tanggal itu, jadi skripnya tidak diubah.
  - *Isi:* 1.639 bar, dari 2026-12-01 00:00 sampai 2026-12-24 18:30 UTC. Tidak ada bar saat pasar tutup, bar 17.00 New York, atau bar datar bervolume nol. Jeda harian 22.00–23.00 UTC, dan akhir pekan Jumat 22.00 sampai Minggu 23.00 UTC. Jumlah barnya sama dengan jumlah slot M15 bila pasar buka terus di luar jam itu.
  - **Batas buktinya:** ini perak, Desember 2026, dan musim dingin. Uji ini **belum membuktikan** apa pun tentang emas atau 2010–2019: adanya data, bebas bar datar, jam jeda, jadwal musim panas, maupun nama berkasnya.
  - **Belum diketahui apakah tanggal akhir ikut diekspor.** Tanggal akhir ujinya, 26 Des 2026, hari Sabtu, jadi tidak ada bar yang bisa membuktikannya. Bila bar terakhir U1 sebelum 2019-12-31, atau 31 Desember hilang di tiap pecahan tahun, sebutkan di laporan. Batas P8 tetap berlaku.
- **Perintah §2 belum diuji di VPS.** Letak venv dan versinya berasal dari [laporan #208](https://github.com/2013tib-droid/Xauusd/blob/65eb1797d1966144a2cf3e7932efa224b5a5a261/reports/riset_diagnostik_m15_20261223/LAPORAN_IQA_DIAGNOSTIK_M15_2020_2022.md). JForex mungkin menyimpan cache riwayatnya di luar `C:\QuantLab\riset`. Letak dan ukurannya belum diperiksa.
- **Cakupan sejak 2010 belum terbukti dan perlu diwaspadai.** Berita 8 Apr 2011 itu mengumumkan emas baru dibuka untuk akun live. Bila 2010 kosong, skrip menolak dan [jalur berhenti](#bila-harus-berhenti) berlaku. `cekdata` tetap memberi LAYAK pada data sintetis yang baru mulai Juli 2012, jadi kelengkapan bulan diperiksa skrip di §4.
- **Aturan yang tidak ada di teks rencana.** Semuanya memperketat atau memperjelas. Satu usulan lama dilonggarkan: filter bar datar dulu diwajibkan dokumen ini, bukan rencana, dan sekarang tidak lagi.
  - *Diputuskan owner 26 Des 2026, sebelum ada data yang diunduh:* bar datar bervolume nol saat pasar tutup, batas satu kali ekspor ulang dan jalur berhentinya, ekspor yang boleh dipecah per tahun, dan jam jeda. Sesudah uji perak, tetapi sebelum ada data emas: tidak adanya filter bar datar bukan alasan berhenti, sedangkan pengaturan lain yang tidak tersedia tetap berarti berhenti.
  - *Disetujui owner di #222:* batas ujung berkas (P8), dan kalender NYSE menggantikan CME.
  - *Dari [pemeriksaan `705e395`](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8084543071), ditegaskan owner bila izin §7 diposting:* batas waktu ekspor ulang langsung, jatah yang tertutup sesudah run H1 dimulai, berkas pertama yang tidak dipakai lagi, dan ekspor kedua yang ditolak selalu berarti U1 tidak dipakai.
  - *Usulan dokumen ini:* penolakan bar Sabtu, syarat setiap bulan punya data, zona header harus UTC atau GMT polos, berhenti bila "0 jeda harian", lapor dulu bila berkas ASK atau instrumen lain ikut terunduh atau nama berkasnya di luar pola, serta larangan mengganti nama berkas mentah, membuka Excel dan melihat grafik.

## 7. Teks izin owner untuk U1

Posting sebagai komentar di #219, **hanya bila semua syarat lain di §1 terpenuhi dan setiap kalimatnya benar**. Izin tidak berlaku selama masih ada tempat kosong.

```text
Izin owner, <TANGGAL>: saya mengizinkan unduhan U1 sesuai §3.2 RENCANA_RISET_STRATEGI_BARU.md yang terkunci pada 5395e35, yaitu XAU/USD M15 bid 2010-01-01 sampai sebelum 2020-01-01 (UTC) dari Dukascopy, lewat ekspor resmi di aplikasi JForex (View → Historical Data Manager). Hanya XAU/USD dan hanya BID yang diunduh, tanpa ASK.

Kode H1 dikunci pada SHA: 3f05bb00cc35499325d4f9acb8b55dd7424ec4f8
Prosedur: PROSEDUR_UNDUH_U1.md pada SHA: <SHA PROSEDUR, 40 karakter>

Jumlah hari yang dilewati sudah saya terima: 237 di penemuan, 42 di validasi dan 34 di holdout. Saya sudah membaca ketentuan Dukascopy yang berlaku untuk akun saya, dan data ini hanya untuk riset pribadi non-komersial.

Layar ekspor tidak punya filter bar datar, dan itu bukan alasan berhenti. Pemeriksaan bar datar di siapkan_u1.py tetap berlaku penuh. Pengaturan lain yang tidak tersedia tetap berarti berhenti. Ekspor perak XAG/USD Desember 2026 hanya uji layar: bukan bagian dari U1, tidak memakai jatah ekspor, dan tidak membuktikan data emas 2010–2019.

Izin ini mencakup satu ekspor untuk seluruh periode itu, yang boleh dipecah per tahun, lalu pencatatan SHA-256, penyalinan format dengan siapkan_u1.py tanpa mengubah harga, dan cekdata.

Ekspor ulang paling banyak satu kali untuk seluruh U1, apa pun sebabnya, dan selalu untuk seluruh periode. Ekspor yang terputus, atau yang pengaturannya terbukti tidak sama dengan §3 prosedur, boleh langsung diulang hanya sebelum cekdata dijalankan, dan memakai jatah itu. Sesudah cekdata dijalankan, dan untuk semua keadaan berhenti yang lain, termasuk bar di luar 2010–2019 dan berkas ASK atau instrumen lain yang ikut terunduh, pekerjaan berhenti dan dilaporkan, IQA dari sesi lain mencari sebabnya, lalu menunggu keputusan tertulis saya. Sesudah run H1 dimulai, jatah ekspor ulang tertutup dan hanya §4.2 rencana yang berlaku. Begitu ekspor kedua dibuat, berkas pertama tidak dipakai lagi. Bila ekspor kedua juga ditolak, oleh skrip atau cekdata, U1 tidak dipakai, juga bila pemeriksaannya ternyata keliru. Data tidak ditambal dan tidak di-commit.

Ini bukan izin menjalankan H1 atau backtest lain, dan bukan izin untuk U4 atau U5. Run penemuan H1 menunggu izin tersendiri yang menyebut SHA kode dan SHA data. Aturan §2–§5 tidak berubah.
```
