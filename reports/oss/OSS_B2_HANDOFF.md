# OSS-B2 · Serah terima ke OSS-D

13 Desember 2026 · Kandidat `codex/oss-b2-reproducibility`.
Basis main `47928d126b9087c3d09d9e6e60a381a1edfa472a` (Master Log v1.50).
Untuk mendapatkan SHA kandidat awal dari riwayat cabang, jalankan
`git log -1 --format=%H -- reports/oss/OSS_B2_HANDOFF.md` sebelum integrasi.

Kelima PR terbuka (#81, #82, #84, #85, #86) tidak memuat berkas di
docs/oss, examples/oss atau reports/oss saat diperiksa. Perubahan terdiri
dari [instalasi](../../docs/oss/INSTALLATION.md), [panduan awal](../../docs/oss/QUICKSTART.md),
[prosedur reproduksi](../../docs/oss/REPRODUCIBLE_RESEARCH.md),
[contoh](../../examples/oss/candles.py) dan laporan ini.

## Verifikasi lokal

Debian GNU/Linux 13 (trixie), Linux 6.18.64 x86_64, Bash, CPython 3.12.14.
Lingkungan virtual baru menggunakan pip 25.0.1. Impor sebelum instalasi
gagal karena NumPy belum tersedia. Setelah instalasi, versi teramati
adalah sebagai berikut.

```text
iniconfig==2.3.1
numpy==2.5.5
packaging==26.4
pandas==3.1.2
pluggy==1.7.0
Pygments==2.21.0
pytest==9.2.0
python-dateutil==4.0.0
tzdata==2026.6
```

Perintah dari akar checkout

```bash
python3 -m venv /tmp/b2env
source /tmp/b2env/bin/activate
python -m pip install -r requirements.txt
python -m pip list
python -m pip check
python -m examples.oss.candles
PYTHONHASHSEED=0 python -m examples.oss.candles > /tmp/b2a
PYTHONHASHSEED=4242 python -m examples.oss.candles > /tmp/b2b
cmp /tmp/b2a /tmp/b2b && cat /tmp/b2a
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py::test_h1_as_of_and_contiguous_partition
```

Instalasi berhasil meski cache pip dinonaktifkan karena izin direktori.
`pip check` tidak menemukan konflik. Ringkasan identik per byte
(`cmp` keluar 0), sesuai panduan awal untuk 321 candle M15 sintetis
london_expansion v1.0.0. Uji H1 lulus dua kasus (M5 dan M15),
0 gagal, 0,46 detik pada pengulangan terakhir.

## Batas dan tindak lanjut

Hasil sintetis tidak memiliki nilai prediktif atau profitabilitas.
Versi minimum dapat menghasilkan resolusi paket berbeda. Platform lain,
seluruh rangkaian tes dan CI tidak diverifikasi. Tidak ada operasi privat,
akses holdout, backtest historis, pilot atau trading. B7 tetap NOT ESTABLISHED,
D-01 dan D-02 tetap terbuka. Tidak ada hambatan lokal untuk contoh ini.
OSS-D menangani integrasi dan pembaruan tata kelola sesuai §6 Master Log.
