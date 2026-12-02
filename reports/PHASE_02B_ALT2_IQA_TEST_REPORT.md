# Phase 02B-ALT2-IQA · Laporan pengujian

Kandidat `2868bc091c6c9d9bf7a82a168cdc6db26abcb91a` diuji secara lokal dengan Python 3.12.14 dan dependensi `requirements-data.txt`. Regresi awal memakai Node 24.22.3. Regresi revisi memakai Node 22.23.5, sesuai versi mayor CI.

| Pemeriksaan | Hasil |
|---|---|
| `bash scripts/test_phase_02b_sq.sh` | 161 pytest lulus. Subset skrip 12 pengujian akuisisi/pipeline, 6 kalender dan 14 resolusi QA lulus. Subset termasuk dalam suite utama. |
| Paritas JS/Python dan regresi engine | 9 kasus, 420 trade, 487 fill dan 30.000 bar. Golden fixture identik byte demi byte. Static Pages build lokal lulus. |
| Suite ALT2 asli | 15 lulus. |
| Suite ALT2 diperluas pada kode kandidat | 21 gagal dan 26 lulus. |
| Suite ALT2 diperluas sesudah patch | 47 lulus. |
| Prefix invariance dan HTF as-of | Empat timeframe ALT2, M5/M15/H1/H4, mencakup bucket belum tutup dan bucket tidak lengkap. Suite pipeline menguji invariansi prefix serta waktu ketersediaan. |
| Dataset commit guard dan checksum diagnostik | Lulus. |
| Reproduksi privat Sepaul | Tiga keluaran cocok byte demi byte dengan referensi kandidat, sebelum dan sesudah patch. |

Uji adversarial memakai fixture buatan. Carry-forward mencakup run tunggal, jamak, terpisah gap, awal dan akhir. Kolom tick volume, spread dan real volume masing-masing diuji terhadap NaN, infinity positif dan negatif, field kosong serta teks malformed. Native M5 diuji terhadap OHLC invalid, timestamp invalid, duplikat, konflik, misalignment dan tick volume malformed.

Uji downloader mencakup retry setelah `ConnectionResetError`, dua interupsi berturut-turut dengan offset resume 2 dan 4, mismatch ETag dan total Content-Range pada respons terakhir, serta exact budget. Uji cache memeriksa penggantian cache korup setelah verifikasi, checksum salah, budget habis, pembersihan partial dan kondisi target selama pembacaan respons.

```bash
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py
(cd reports/phase_02b_alt2q && sha256sum -c SHA256SUMS)
```
