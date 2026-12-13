# Mengulang pemeriksaan Phase 03B

**Hasil sintetis tidak memiliki nilai prediktif atau profitabilitas.**
Tujuan pemeriksaan ini adalah mendeteksi perubahan urutan dan waktu
ketersediaan candle. [Generator](../../xauusd/research/synthetic.py)
membangun skenario `london_expansion` dari waktu awal tetap dan interval
15 menit. Tidak ada berkas harga yang dibaca.

## Bandingkan dua proses

Setelah [instalasi](INSTALLATION.md), catat revisi, perubahan lokal dan
versi paket. Gunakan direktori sementara baru agar bukti tetap terpisah.

```bash
git rev-parse HEAD
git status --short
uname -rm
python --version
python -m pip list
hasil=$(mktemp -d)
PYTHONHASHSEED=0 python -m examples.oss.candles > "$hasil/a.txt" &&
PYTHONHASHSEED=4242 python -m examples.oss.candles > "$hasil/b.txt" &&
cmp "$hasil/a.txt" "$hasil/b.txt" && cat "$hasil/a.txt"
```

Seed mengubah pengacakan hash Python. Input sintetis tetap sama.
Jika kedua proses berhasil dan `cmp` keluar dengan kode 0, cocokkan
ringkasan dengan [keluaran acuan dan uji H1](QUICKSTART.md).
Kesamaan ringkasan tidak membuktikan bahwa seluruh nilai OHLC identik.
Jika ada selisih, simpan kedua keluaran, status keluar, versi fixture,
SHA dan versi paket. Periksa perubahan lokal sebelum mengulang di
lingkungan bersih. Jangan mengubah fixture agar hasil cocok.

## Batas penelitian

Ikuti [spesifikasi 03A](../PHASE_03A_RESEARCH_SPEC.md),
[protokol 03C](../PHASE_03C_VALIDATION_PROTOCOL.md) dan
[Master Log](../../XAUUSD_MASTER_PROJECT_LOG.md). Tanggal buatan pada contoh
tidak memberi akses ke holdout historis yang terkunci. Kualifikasi data
Phase 02B dan persetujuan eksplisit tetap diperlukan sebelum penggunaan
historis. Uji ini tidak membuka Phase 04, pilot, sinyal operasional
atau perdagangan. Jangan menambahkan kredensial, data pasar atau data
pribadi ke bukti reproduksi.
