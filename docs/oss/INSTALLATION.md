# Instalasi untuk contoh sintetis

Gunakan Git, Bash dan CPython 3.12 dengan modul `venv`. Jika sudah punya
checkout kandidat, langsung buat lingkungan virtual dari akar repositori.
Untuk checkout baru, tetapkan REF ke SHA lengkap yang memuat contoh.
Gunakan SHA kepala PR selama peninjauan atau SHA main setelah integrasi.

```bash
git clone https://github.com/2013tib-droid/Xauusd.git
cd Xauusd
git switch --detach "${REF:?tetapkan REF ke SHA yang ditinjau}"
git rev-parse HEAD
```

Buat lingkungan baru di luar repositori. Pertahankan sesi Bash ini untuk
[contoh pertama](QUICKSTART.md).

```bash
python3 --version
envdir=$(mktemp -d)
python3 -m venv "$envdir"
source "$envdir/bin/activate"
python -m pip install -r requirements.txt
python -m pip check
python -m pip list
```

Pastikan versi Python sesuai sebelum membuat lingkungan.
Instalasi perlu akses ke indeks paket atau salinan paket lokal.
Hasil pemeriksaan yang diharapkan adalah `No broken requirements found.`

Impor paket memuat engine yang memerlukan NumPy dan pandas. pytest dipakai
untuk uji terarah. Berkas `requirements.txt` menetapkan versi minimum.
Untuk mengulang versi yang teramati, gunakan [daftar versi](../../reports/oss/OSS_B2_HANDOFF.md)
sebagai acuan. Jalur ini tidak memerlukan paket tambahan untuk data,
realtime, cadangan atau OAuth.

Jika muncul `ModuleNotFoundError`, pastikan lingkungan aktif, direktori
kerja berisi `xauusd/` dan `examples/`, lalu periksa `python -m pip list`.
Setelah selesai, jalankan `deactivate`.
