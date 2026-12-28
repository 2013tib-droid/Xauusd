# Prosedur unduh U1: XAU/USD M15 bid 2010–2019

25 Des 2026, diperbarui 28 Des · Status: **DRAFT, dan bukan izin** · Ekspor pertama 26 Des [DITOLAK skrip](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568) · Owner [menerima 36 bar sebagai pengecualian](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8137719035) 28 Des, hanya untuk satu berkas mentah · Perubahan ini menunggu review sesi lain, lalu izin lanjutan di [§7](#7-draft-izin-lanjutan-untuk-u1) · `cekdata` belum dijalankan, dan tidak ada backtest.

Versi yang dipakai untuk ekspor pertama ada di [`1971166`](https://github.com/2013tib-droid/Xauusd/blob/1971166729f5c6ffe4fe16507ea01ad624fcc747/reports/riset_strategi_baru_20261225/PROSEDUR_UNDUH_U1.md), yang [lolos pemeriksaan](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8090894256).

Ini persiapan langkah 4 di [§6 rencana riset](https://github.com/2013tib-droid/Xauusd/blob/5395e35c9c5744b62f1f119c9c79de96af2ae9d6/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#6-urutan-izin), yang terkunci pada `5395e35`. Bila ada yang berbeda, rencana yang berlaku. Unduhannya sudah dikerjakan 26 Des dan tidak diulang.

## 1. Keadaan dan syarat

**Keadaan per 28 Des 2026:**

- **Ekspor pertama sudah dibuat** atas [izin U1 26 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091326892): satu berkas, 15.412.617 byte, SHA-256 `6c3b8c2b154ee1f6a8d5fb2d19cb4997161341544c61a5bc0ae2b47149786749`.
- **Berkas itu [ditolak](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568)** oleh `siapkan_u1.py` versi lama: "36 bar datar bervolume nol saat pasar tutup". Berkas hasil tidak ditulis, dan `cekdata` belum dijalankan.
- **[IQA sesi lain](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035) mencari sebabnya** tanpa mengubah data. Dugaan terkuatnya: jadwal pasar di pemeriksaan tidak cocok dengan Dukascopy 2010–2012. Ini **belum dibuktikan sumber independen**.
- **[Keputusan owner 28 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8137719035):** ke-36 bar itu diterima, hanya untuk berkas dengan SHA-256 di atas. Isinya di [§4](#pengecualian-36-bar), dan batas buktinya di [§6](#6-yang-belum-pasti).
- **Tidak ada ekspor ulang.** Jatahnya belum terpakai, dan batasnya di [§5](#bila-harus-berhenti) tidak dilonggarkan.

**Syarat sebelum langkah lanjutan.** Semua harus terpenuhi:

- [x] Kalender U3 sudah masuk ke PR kode H1 ([#222](https://github.com/2013tib-droid/Xauusd/pull/222)) dan [sudah direview](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078554235) di `354214e`. SHA-256-nya `5d44321a45dc53cff6b6c8232e62b10081ec28b7a99255fb652c469beb41bb18`. Libur bursa AS memakai kalender NYSE, bukan CME, [atas persetujuan owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078551353).
- [x] Jumlah hari yang dilewati (§2.1 rencana) [sudah diterima owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078364724): **237** dari 2.070 hari di penemuan, **42** dari 401 di validasi, dan **34** dari 381 di holdout.
- [x] Jam mulai jeda harian [sudah diputuskan owner](#6-yang-belum-pasti) 26 Des 2026, dan `cekdata` sudah diperbaiki di [#228](https://github.com/2013tib-droid/Xauusd/pull/228) (`65eb179`).
- [x] Kode H1 sudah [lolos review independen](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8084187622) dan [dikunci owner](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8085103944) pada `3f05bb00cc35499325d4f9acb8b55dd7424ec4f8`, yang memuat #228. #222 sudah di-merge (`3d1d636`), dan kuncinya tetap di SHA itu.
- [x] Prosedur versi `1971166` sudah [diperiksa sesi lain](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8090894256), dan [izin U1](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091326892) untuk ekspor pertama sudah diposting. Di izin itu owner menyatakan sudah membaca ketentuan Dukascopy untuk akunnya.
- [ ] Pengecualian di `siapkan_u1.py` dan perubahan dokumen ini sudah direview sesi lain.
- [ ] Izin lanjutan di [§7](#7-draft-izin-lanjutan-untuk-u1) sudah diposting dengan semua tempat kosong terisi.
- [ ] Sebelum `cekdata`: owner sudah mencocokkan pengaturan ekspor pertama dengan §3 dan mengisi catatannya. Di [catatan berhenti](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568), versi JForex, jenis akun, jam unduh dan pengaturan ekspor masih kosong.

**Hak pakai belum dikonfirmasi di proyek ini.** [Ketentuan situs Dukascopy](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) hanya membolehkan pemakaian pribadi non-komersial, melarang menyusun basis data dari situsnya, dan melarang alat otomatis tanpa izin tertulis. Untuk ekspor lewat akun JForex, owner menyatakan sudah membaca ketentuannya; sesi di proyek ini belum membacanya.

## 2. Pakai klon dan berkas yang sudah ada

Dikerjakan di VPS, **hanya di dalam `C:\QuantLab\riset`**, sesuai [pengecualian owner atas HOLD VPS](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-8085116760). Tanpa restart, task baru, atau perubahan MT5 dan deployment.

**Jangan menjalankan `git checkout` di folder lain di `C:\QuantLab`**, seperti `repo`, `wt` atau `wt-b22d`. Itu mengubah versi yang dipakai deployment atau B22d.

Klon U1 dan berkas mentahnya sudah ada sejak ekspor pertama. **Jangan membuat klon baru, mengekspor lagi, atau menghapus, memindahkan maupun mengganti nama berkas apa pun.**

Di PowerShell. Pakai jendela yang sama sampai §5.

```powershell
$env:PYTHONUTF8 = "1"                                  # supaya tanda ✓ dan ✗ tidak menjadi ?
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Kode = "C:\QuantLab\riset\wt-u1"                      # klon U1 yang sudah ada
$Py = "C:\QuantLab\riset\venv\Scripts\python.exe"      # venv riset yang sudah ada
$U1 = "$Kode\data\raw\u1"                              # berisi berkas mentah ekspor pertama
Test-Path $Kode, $U1                                   # harus True, True
Set-Location $Kode -ErrorAction Stop
git rev-parse --show-toplevel HEAD                     # harus C:/QuantLab/riset/wt-u1, lalu 3f05bb00...
git status --short                                     # harus kosong
& $Py -c "import sys, pandas, tzdata; print(sys.version.split()[0], pandas.__version__)"   # harus 3.12.10 3.1.2
```

HEAD harus `3f05bb00cc35499325d4f9acb8b55dd7424ec4f8`. Bila salah satunya tidak sesuai, berhenti dan lapor. Jangan memperbaikinya dengan `git checkout`, klon baru, atau memasang dan memperbarui Python dan paketnya tanpa keputusan owner.

Berkas harga tidak boleh di-commit, diunggah ke sesi Claude, atau dibagikan.

## 3. Ekspor dari JForex

> **Sudah dikerjakan 26 Des 2026. Jangan diulang.** Bagian ini disimpan sebagai acuan pengaturan ekspor pertama.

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

**Filter bar datar tidak ada di layar ekspor, dan itu bukan alasan berhenti** (keputusan owner 26 Des 2026). Pemeriksaan bar datar di §4 tetap berlaku penuh. Bila bar datar ditemukan saat pasar tutup, berkas tetap DITOLAK, kecuali [pengecualian 36 bar](#pengecualian-36-bar), dan [jalur berhenti](#bila-harus-berhenti) berlaku. Ekspor ulang kemungkinan besar tidak memperbaikinya, karena tidak ada filter yang bisa diubah.

Bila pengaturan **lain** di tabel tidak tersedia, ikuti [Bila harus berhenti](#bila-harus-berhenti). Lakukan hal yang sama bila berkas ASK atau instrumen lain ikut terunduh, atau nama berkasnya tidak mengikuti pola itu: lapor dulu, jangan langsung mengekspor ulang. Jangan mengganti cara ini dengan ekspor di situs web, skrip, atau sumber lain.

Jangan membuka berkasnya di Excel, karena format tanggal dan angkanya bisa berubah. Jangan melihat grafik 2010–2019.

## 4. SHA-256 dan format kolom

**Cocokkan berkas mentah yang sudah ada**, sebelum dibaca program lain. Berkasnya sudah read-only sejak ekspor pertama.

```powershell
$ShaMentah = "6c3b8c2b154ee1f6a8d5fb2d19cb4997161341544c61a5bc0ae2b47149786749"
$Mentah = @((Get-ChildItem "$U1\XAUUSD_15 Mins_Bid_*.csv" | Sort-Object Name).FullName)
$Mentah; $Mentah.Count                                 # harus 1
(Get-ChildItem $U1 -File).Count                        # harus 1: tidak ada berkas lain
(Get-Item $Mentah[0]).IsReadOnly                       # harus True
(Get-FileHash $Mentah[0] -Algorithm SHA256).Hash -eq $ShaMentah   # harus True
```

Bila salah satunya tidak sesuai, jangan jalankan skripnya. Ikuti [Bila harus berhenti](#bila-harus-berhenti).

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
import csv, hashlib, re, sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
M15, JAM = timedelta(minutes=15), timedelta(hours=1)
WAKTU = re.compile(r"(?:utc|gmt) time|(?:date ?)?time ?\((?:utc|gmt)\)")
STEMPEL = re.compile(r"(\d{4})[.-](\d\d)[.-](\d\d)[ T](\d\d):(\d\d)(?::00(?:\.0+)?)?")
ANGKA = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
# Pengecualian owner 28 Des 2026 (#219, komentar 8137719035): hanya satu berkas mentah ini, tepat 36 bar.
SHA_KECUALI = "6c3b8c2b154ee1f6a8d5fb2d19cb4997161341544c61a5bc0ae2b47149786749"
BAR_KECUALI = 36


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
    sha = [hashlib.sha256(f.read_bytes()).hexdigest() for f in masuk]
    if sha == [SHA_KECUALI] and datar_tutup == BAR_KECUALI:
        print(f"PENGECUALIAN DIPAKAI: {datar_tutup} bar datar bervolume nol saat pasar tutup diterima, "
              f"hanya untuk berkas mentah SHA-256 {SHA_KECUALI}. Semua bar tetap disalin.")
    else:
        salah.append(f"{datar_tutup} bar datar bervolume nol saat pasar tutup")
if salah:
    sys.exit("DITOLAK: " + "; ".join(salah))
with keluar.open("x", encoding="utf-8", newline="\n") as h:
    h.write("Datetime,Open,High,Low,Close,Volume\n" + "\n".join(baris) + "\n")
print("SELESAI:", keluar)
```

Ambil skripnya langsung dari dokumen ini, supaya tidak berubah karena salin-tempel. Namanya **`siapkan_u1_v2.py`**. Skrip lama `data\raw\siapkan_u1.py` tetap disimpan sebagai bukti penolakan pertama. Perintah ini gagal bila `siapkan_u1_v2.py` sudah ada, jadi tidak ada berkas yang tertimpa. `git fetch` hanya mengambil commit prosedurnya, dan HEAD klon tidak berubah.

```powershell
git fetch origin <SHA PROSEDUR>
& $Py -c "import re,subprocess as s; q=chr(96)*3; t=s.check_output(['git','show','<SHA PROSEDUR>:reports/riset_strategi_baru_20261225/PROSEDUR_UNDUH_U1.md']).decode('utf-8'); k=re.search(q+r'python\n(.*?)'+q,t,re.S)[1]; open('data/raw/siapkan_u1_v2.py','x',encoding='utf-8',newline=chr(10)).write(k)"
Get-FileHash data\raw\siapkan_u1_v2.py -Algorithm SHA256 | Format-List
Get-FileHash data\raw\siapkan_u1.py -Algorithm SHA256 | Format-List    # skrip lama, harus tetap c1bac42a...
git rev-parse HEAD                                     # harus tetap 3f05bb00...
```

SHA-256 `siapkan_u1_v2.py` yang benar: `351c22dce058d877b0cd5821d17662be0ee06d4b90024f9af07124e02695acaa`. Bila skripnya disalin dengan tangan dan akhir barisnya CRLF: `0b3a80ede0700d36bed7185ea926f840b3de2a9d3706ace1a377bd48db384023`. Selain keduanya, jangan dijalankan. Versi lama, `c1bac42a9b08952bc7fa21cf39f66dfb83ec7a1d9bd16ca9894816d0c594d1e3`, tidak dipakai lagi.

Jalankan, lalu catat SHA-256 hasilnya. **SHA berkas hasil inilah yang nanti disebut di izin run H1.**

```powershell
& $Py data\raw\siapkan_u1_v2.py $Mentah $U1\U1_XAUUSD_M15_BID_2010_2019.csv
echo $LASTEXITCODE                                     # harus 0
Get-FileHash $U1\U1_XAUUSD_M15_BID_2010_2019.csv -Algorithm SHA256 | Format-List
(Get-FileHash $Mentah[0] -Algorithm SHA256).Hash -eq $ShaMentah   # berkas mentah tidak berubah: harus True
```

Keluarannya harus memuat baris `PENGECUALIAN DIPAKAI: 36 bar ...` dan `SELESAI`. Angka lainnya harus sama dengan [catatan berhenti](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568), karena berkasnya sama: 239.954 bar, 513 akhir pekan, 1.421 jeda harian, dan bar datar bervolume nol 36 saat pasar tutup serta 805 di jam lain. Bila ada yang berbeda, [berhenti](#bila-harus-berhenti).

### Pengecualian 36 bar

Dasarnya [keputusan owner 28 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8137719035). Bar datar bervolume nol saat pasar tutup hanya diterima bila **ketiganya** terpenuhi:

1. berkas mentahnya tepat satu;
2. SHA-256 berkas itu `6c3b8c2b154ee1f6a8d5fb2d19cb4997161341544c61a5bc0ae2b47149786749`;
3. jumlah bar itu tepat 36.

Ke-36 bar itu terdaftar satu per satu di [laporan IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035). Karena SHA-256-nya dikunci, berkas lain tidak bisa memakai pengecualian ini. Selain itu tetap DITOLAK, termasuk 35 atau 37 bar, berkas lain yang juga berisi 36 bar, dan berkas yang dipecah. Definisi pasar tutup dan pemeriksaan lain tidak berubah, dan ke-36 bar itu tetap disalin apa adanya.

> **Pengecualian ini dibuat sesudah melihat data.** Yang sudah dilihat adalah pola waktu dan volume nol di berkas U1. Saat diputuskan, belum ada sinyal atau hasil H1. Sebab ke-36 bar itu belum dibuktikan sumber independen. Atas keputusan owner, ketiga hal ini **wajib ditulis di laporan H1**.

**Skrip menolak**, tanpa menulis berkas hasil, bila ada:

- header, tanggal atau angka yang tidak sesuai format. Zona di header harus UTC atau GMT polos, jadi `GMT+2` dan `Local time` ditolak;
- bar di luar 2010–2019, bar yang bukan M15, ganda atau tidak urut, atau bar di hari Sabtu UTC;
- bulan tanpa data, atau ujung berkas di luar batas [P8](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330) kode H1;
- **bar datar bervolume nol saat pasar tutup**, walaupun hanya satu, kecuali [pengecualian 36 bar](#pengecualian-36-bar). Bar datar berarti open, high, low dan close-nya sama. Pasar tutup berarti bar yang dibuka Jumat 17.15 sampai sebelum Minggu 18.00, atau 17.15 sampai sebelum 18.00 di hari lain, jam New York.

Bar datar bervolume nol di jam lain, termasuk hari libur dan bar 17.00, hanya dihitung dan dilaporkan. Bar saat pasar tutup yang punya volume atau harganya bergerak tidak ditolak dan tidak dihitung terpisah. Jumlah akhir pekan dan jeda harian juga dilaporkan. Definisinya sama dengan `cekdata`, jadi bila angkanya berbeda, sebutkan di laporan. Sebagai pembanding, jadwal sintetis yang lengkap memberi 519 akhir pekan dan 2.063 jeda. Ekspor pertama memberi 513 dan 1.421, dan [IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035) menjelaskan selisihnya: sembilan akhir pekan mulai Kamis karena libur, dan 2010–2012 tidak punya jeda harian.

Bila hasilnya DITOLAK, ikuti [Bila harus berhenti](#bila-harus-berhenti).

## 5. Cekdata

Jalankan hanya bila §4 berakhir dengan SELESAI, dan hanya atas berkas hasilnya.

**Owner mencocokkan dulu tangkapan layar pengaturan ekspor pertama dengan §3** dan mengisi catatannya. Isian itu masih kosong di [catatan berhenti](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568). Bila pengaturannya tidak sama atau tidak bisa dipastikan, berhenti dan lapor sebelum `cekdata`.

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

Berlaku untuk semua keadaan berhenti di §2 sampai §5. Jalurnya sama:

1. **Berhenti.** Jangan jalankan H1, dan jangan hapus berkas apa pun.
2. **Lapor** sebagai komentar di #219: pesan penolakan atau semua temuan `✗`, dan catatan di bawah.
3. **IQA dari sesi lain mencari sebabnya**, tanpa mengubah data.
4. **Owner memutuskan** secara tertulis.

**Ekspor ulang paling banyak satu kali untuk seluruh U1, apa pun sebabnya.** Ekspor ulang berarti seluruh 2010–2019, bukan satu tahun saja.

**Keadaan sekarang:** jatah itu belum terpakai. [Keputusan owner 28 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8137719035) menyebut tidak ada ekspor ulang, dan izin di §7 juga bukan izin ekspor ulang. Jadi selama langkah lanjutan ini, **ekspor ulang langsung tidak berlaku**: semua keadaan berhenti dilaporkan dulu, lalu menunggu keputusan tertulis owner. Batas di bawah tetap berlaku dan tidak dilonggarkan.

- **Ekspor ulang langsung hanya boleh sebelum `cekdata` dijalankan.** Sesudah itu selalu lapor dulu dan tunggu keputusan owner, apa pun verdiktnya.
- **Sesudah run H1 dimulai, jatah ekspor ulang tertutup.** Sejak itu hanya [§4.2 rencana](https://github.com/2013tib-droid/Xauusd/blob/5395e35c9c5744b62f1f119c9c79de96af2ae9d6/reports/riset_strategi_baru_20261225/RENCANA_RISET_STRATEGI_BARU.md#42-batas-percobaan) yang berlaku.
- **Begitu ekspor kedua dibuat, berkas pertama tidak dipakai lagi**, juga bila ekspor kedua terputus atau ditolak.
- **Bila dua baris di bawah berlaku bersamaan, yang lebih ketat yang menang.** Baris "Ekspor kedua juga ditolak" mengalahkan semua baris lain, termasuk bila skrip atau `cekdata` ternyata keliru.

| Keadaan | Aturan |
|---|---|
| Ekspor terputus, atau pengaturannya terbukti tidak sama dengan §3 | Hanya sebelum `cekdata` dijalankan: boleh langsung diulang tanpa menunggu langkah 2–4, dan memakai jatah itu. Sesudahnya, lapor dulu. Buktinya pesan gagal dari JForex, tangkapan layar pengaturan, atau isi berkas. Tetap dicatat dan dilaporkan. Bila ragu, lapor dulu. |
| Ada bar di luar 2010–2019 | **Selalu lapor dulu**, juga bila sebabnya pengaturan. |
| Berkas ASK atau instrumen lain ikut terunduh, atau nama berkasnya di luar pola §3 | **Selalu lapor dulu**, juga bila sebabnya pengaturan. |
| Pemeriksaan skrip atau `cekdata` ternyata keliru untuk data ekspor pertama | Perbaikan lewat PR sendiri, diuji dengan data sintetis dan direview. SHA berubah, jadi izin baru diperlukan. Datanya tidak diekspor ulang. **Baris ini yang dipakai untuk ke-36 bar**, dalam bentuk pengecualian owner. IQA menilai kode pemeriksaannya tidak keliru; yang tidak cocok adalah anggapan jadwalnya. |
| Datanya rusak atau tidak lengkap | Owner memutuskan: memakai jatah ekspor ulang bila masih ada, atau U1 tidak dipakai. |
| **Ekspor kedua juga ditolak**, oleh skrip atau `cekdata` | **U1 tidak dipakai**, juga bila pemeriksaannya ternyata keliru. Tidak ada ekspor ketiga. Sumber lain tidak ada di §3.2 rencana, jadi butuh dokumen dan izin baru, atau riset berhenti. |

Bila owner kelak mengizinkan ekspor ulang secara tertulis, isi `$U1 = "$Kode\data\raw\u1_ulang"`, buat foldernya, ubah juga folder tujuan di SETTINGS JForex ke folder itu, lalu ulangi dari §3. Berkas lama tetap di folder pertama, dan SHA keduanya dicatat.

**Yang dilarang:** menambal atau menghapus bar, mengisi celah, memotong tahun yang bermasalah, mencoba zona lain sampai lolos, melonggarkan ambang `cekdata`, memperluas pengecualian 36 bar, atau mengganti sumber sendiri.

### Catatan yang diposting

Tanpa harga, tangkapan layar, atau identitas akun.

```text
Catatan U1, lanjutan
Izin lanjutan owner (tautan):
SHA prosedur:
SHA kode H1:
JForex versi / jenis akun / jam unduh (UTC):
Pengaturan ekspor sama dengan §3 prosedur: ya / tidak
Saat DOWNLOAD hanya XAU/USD dan BID yang tercentang: ya / tidak
Berkas mentah (nama dari JForex, byte, SHA-256 sebelum dan sesudah):
Ekspor ke: 1, tanpa ekspor ulang
SHA-256 siapkan_u1_v2.py:
Hasil siapkan_u1_v2.py: SELESAI / DITOLAK, pesan:
PENGECUALIAN DIPAKAI tercetak: ya / tidak, jumlah bar:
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

- **Pengecualian 36 bar dibuat sesudah melihat data.** Urutannya: skrip menolak berkas, IQA membaca pola waktu dan volume nolnya, lalu owner menerima ke-36 bar itu. Ini pelonggaran, bukan perbaikan yang sudah terbukti. Saat diputuskan, belum ada sinyal, return atau hasil H1 yang dilihat.
  - **Sebabnya belum dibuktikan sumber independen.** [IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035) memperkirakan ±85% bahwa jadwal di pemeriksaan tidak cocok dengan Dukascopy 2010–2012. Alasannya, 1.833 dari 1.869 bar di jam 17.15–18.00 New York pada tahun-tahun itu bervolume atau bergerak. Bukti ini berasal dari berkas yang sama. Satu-satunya sumber luar, berita Dukascopy 8 Apr 2011, sebagian bertentangan karena menyebut jeda satu jam per hari.
  - **Data rusak (±10%) dan pengaturan ekspor yang salah (≤5%) belum tersingkir.** Pengaturan ekspornya belum tercatat.
  - **Dampaknya lebih luas dari 36 bar.** Berkas ini tidak punya jeda harian sama sekali pada 2010–2012, sekitar tiga dari sepuluh tahun penemuan. Semua 1.869 bar di jam itu ikut dibaca H1; 1.833 di antaranya sudah diterima aturan lama. Pengaruhnya ke sinyal H1 belum dihitung.
- **Hasil `cekdata` belum diketahui.** IQA memperkirakan jumlah jedanya cukup untuk memeriksa zona waktu (1.421 dari 2.587 hari dagang, ambangnya setengah). Itu perkiraan dari kode, dan kelebihannya tipis. Aturan §5 tetap berlaku.
- **Jam mulai jeda harian: sudah diputuskan owner, tetapi buktinya lemah.** Sebelum 21 Sep 2015, `cekdata` menerima jeda yang mulai tepat 17.00 atau 17.15 New York. Sejak tanggal itu hanya 17.00.
  - Dasarnya **ringkasan mesin pencari** atas [pengumuman CME](https://www.cmegroup.com/tools-information/lookups/advisories/electronic-trading/20150914.html), bukan kutipan resmi. Teks aslinya belum dibaca siapa pun di proyek ini, dan jam New York adalah hasil konversi dari jam Chicago.
  - **Jadwal Dukascopy hanya diketahui sebagian.** [Halaman resminya](https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/) sekarang menulis jeda XAU/USD 21.00–22.00 GMT di musim panas dan 22.00–23.00 di musim dingin, yaitu mulai 17.00 New York. [Berita 8 Apr 2011](https://www.dukascopy.com/swiss/english/about/ournews/-dbl194921) menulis jeda satu jam per hari dan tutup Jumat 21.00 GMT. Jadwal di tahun lain belum terbukti dari sumber resmi. Di berkas U1, [IQA](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8092428035) tidak menemukan jeda yang mulai 17.15: tidak ada jeda sampai akhir 2012, lalu 17.00–18.00 sejak 2 Jan 2013. Bila jedanya mulai di jam lain, atau tetap 17.15 jauh sesudah tanggal itu, `cekdata` bisa memberi JANGAN LANJUT walaupun zonanya benar. Aturan §5 di atas tetap berlaku.
- **Uji layar JForex sebelum ekspor hanya memakai perak satu bulan.** Pada 26 Des 2026 owner mengekspor XAG/USD M15 untuk 1–26 Des 2026 di VPS. Hasil di bawah adalah laporan owner. Sesi penyusun tidak menerima atau membuka berkasnya.
  - *Layar:* menunya View → Historical Data Manager, dan tidak ada menu Tools. Tidak ada filter bar datar yang ditemukan, dan ikon gerigi di sebelah Interval tidak membuka apa pun. BID dan ASK masing-masing menjadi berkas sendiri.
  - *Berkas Bid:* `XAGUSD_15 Mins_Bid_2026.12.01_2026.12.26.csv`, dengan header `Time (UTC),Open,High,Low,Close,Volume` dan tanggal berbentuk `9999.99.99 99:99:99`. `siapkan_u1.py` sudah menerima header dan bentuk tanggal itu.
  - *Isi:* 1.639 bar, dari 2026-12-01 00:00 sampai 2026-12-24 18:30 UTC. Tidak ada bar saat pasar tutup, bar 17.00 New York, atau bar datar bervolume nol. Jeda harian 22.00–23.00 UTC, dan akhir pekan Jumat 22.00 sampai Minggu 23.00 UTC. Jumlah barnya sama dengan jumlah slot M15 bila pasar buka terus di luar jam itu.
  - **Batas buktinya:** ini perak, Desember 2026, dan musim dingin. Uji ini **belum membuktikan** apa pun tentang emas atau 2010–2019: adanya data, bebas bar datar, jam jeda, jadwal musim panas, maupun nama berkasnya.
  - *Terjawab oleh [ekspor pertama](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091972568):* nama berkasnya mengikuti pola §3, tanggal akhir ikut diekspor (bar terakhir 2019-12-31 21:45 UTC), dan tiap tahun 2010–2019 berisi 23.623–24.840 bar.
- **Perintah lanjutan di §2 dan §4 belum diuji di VPS.** Klon, venv dan skrip lama sudah dipakai di sana 26 Des, tetapi perintah yang baru hanya diuji dengan harga sintetis di Linux.
- **Aturan yang tidak ada di teks rencana.** Semuanya memperketat atau memperjelas. Dua hal dilonggarkan, dan keduanya aturan dokumen ini, bukan rencana: filter bar datar tidak lagi diwajibkan, dan 36 bar di satu berkas dikecualikan.
  - *Diputuskan owner 26 Des 2026, sebelum ada data yang diunduh:* bar datar bervolume nol saat pasar tutup, batas satu kali ekspor ulang dan jalur berhentinya, ekspor yang boleh dipecah per tahun, dan jam jeda. Sesudah uji perak, tetapi sebelum ada data emas: tidak adanya filter bar datar bukan alasan berhenti, sedangkan pengaturan lain yang tidak tersedia tetap berarti berhenti.
  - *[Diputuskan owner 28 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8137719035), **sesudah** melihat pola waktu data U1, sebelum ada sinyal atau hasil H1:* pengecualian 36 bar, tanpa ekspor ulang.
  - *Disetujui owner di #222:* batas ujung berkas (P8), dan kalender NYSE menggantikan CME.
  - *Dari [pemeriksaan `705e395`](https://github.com/2013tib-droid/Xauusd/pull/224#issuecomment-8084543071), ditegaskan owner di [izin U1 26 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091326892):* batas waktu ekspor ulang langsung, jatah yang tertutup sesudah run H1 dimulai, berkas pertama yang tidak dipakai lagi, dan ekspor kedua yang ditolak selalu berarti U1 tidak dipakai.
  - *Usulan dokumen ini:* penolakan bar Sabtu, syarat setiap bulan punya data, zona header harus UTC atau GMT polos, berhenti bila "0 jeda harian", lapor dulu bila berkas ASK atau instrumen lain ikut terunduh atau nama berkasnya di luar pola, serta larangan mengganti nama berkas mentah, membuka Excel dan melihat grafik.

## 7. Draft izin lanjutan untuk U1

**Ini draft, bukan izin.** Owner mempostingnya sebagai komentar di #219 sesudah perubahan ini lolos review sesi lain, dan **hanya bila setiap kalimatnya benar**. Izin tidak berlaku selama masih ada tempat kosong. Teks izin ekspor yang lama [sudah diposting 26 Des](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8091326892) dan tidak dipakai ulang.

```text
Izin owner lanjutan U1, <TANGGAL>: berdasarkan keputusan saya 28 Desember 2026 tentang 36 bar (#219, komentar 8137719035), saya mengizinkan tiga hal atas berkas mentah U1 yang sudah ada di C:\QuantLab\riset\wt-u1\data\raw\u1, menurut §2, §4 dan §5 prosedur:
1. menjalankan siapkan_u1.py versi baru, yang disimpan sebagai siapkan_u1_v2.py;
2. mencatat SHA-256 berkas mentah, skrip dan berkas hasil;
3. menjalankan cekdata atas berkas hasil, bila skripnya SELESAI.

Berkas mentah pada SHA-256: 6c3b8c2b154ee1f6a8d5fb2d19cb4997161341544c61a5bc0ae2b47149786749
Kode H1 dikunci pada SHA: 3f05bb00cc35499325d4f9acb8b55dd7424ec4f8
Prosedur: PROSEDUR_UNDUH_U1.md pada SHA: <SHA PROSEDUR, 40 karakter>

Ini bukan izin ekspor ulang. Batas ekspor ulang di izin U1 26 Desember 2026 tidak dilonggarkan. Tidak ada klon baru, dan tidak ada berkas yang dihapus, ditimpa, ditambal atau di-commit.

Bila skrip menolak, cekdata memberi JANGAN LANJUT, atau ada keadaan berhenti lain di prosedur, pekerjaan berhenti, dilaporkan di #219, dan menunggu keputusan tertulis saya.

Ini bukan izin run H1 atau backtest lain. Run penemuan H1 menunggu izin tersendiri yang menyebut SHA kode dan SHA data. Aturan §2–§5 rencana tidak berubah.
```
