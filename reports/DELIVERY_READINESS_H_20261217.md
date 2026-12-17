# Paket H — Resume registry walk-forward sintetis

Baseline main: `4bf945bcdcaca7ee54fd67b78f6ef3c3f5958fc3` (#124).
PR #124 sudah menyediakan pengujian 10 kandidat × 8 fold, partisi, seleksi
training, statistik dan evaluasi modal. Tidak dibangun ulang; tidak ada grid
parameter baru, perubahan kandidat, threshold, konfigurasi, pin atau gate.

Celah delivery konkret: registry walk-forward menghasilkan satu laporan akhir
sesudah seluruh fold selesai; interupsi mengharuskan pengulangan semua fold.
Opsi baru `--checkpoint-dir` menyimpan fold sintetis yang selesai satu per satu.

## Reproduksi (fixture internal saja)

Dari checkout kode bersih, di shell Bash:

```bash
SHA=$(git rev-parse HEAD)
D=$(mktemp -d)
python -m xauusd.research.phase03c.walk_forward_registry \
    --source-sha "$SHA" --checkpoint-dir "$D/folds" --output "$D/registry.json"
# Setelah interupsi, gunakan D dan SHA yang sama; perintah identik.
```

Checkpoint menggunakan direktori lokal tepercaya dengan **satu writer**, di luar
repo dan terpisah dari direktori artefak historis. Identitas menyertakan manifest
kandidat, hash byte sumber Python paket/config beku, protokol, versi Python,
platform, versi dependensi dan fold. Berkas ditulis menggunakan temporary file,
flush/fsync lalu atomic replace. Checkpoint yang sudah ada diverifikasi;
ketidakcocokan, JSON rusak atau hasil bukan sintetis menghentikan run.
Checkpoint belum lengkap tidak dianggap selesai. Jika proses mati, berkas tmp
yang tersisa diabaikan; fold yang belum tersimpan dihitung lagi.

SHA-256 mendeteksi kerusakan lokal, bukan autentikasi produsen tidak tepercaya.
Jangan menyalin checkpoint antar mesin atau menyuntingnya untuk melewati
validasi. Gunakan direktori baru jika identitas berubah. Tidak ada manifest
berstatus SELESAI untuk riset historis; hasil registry tetap
SYNTHETIC_SOFTWARE_CORRECTNESS, BLOCKED, NO QUALIFIED STRATEGY; exit sukses
bukan izin riset/pilot/trading.

## Verifikasi

Lima unit test helper checkpoint lulus di Python lokal melalui unittest
(resume, identitas/digest salah, artefak rusak/non-sintetis, kegagalan atomic
replace, kunci JSON rangkap). Sintaks modul dan pengujian terkompilasi.
Tes integrasi registry menilai interupsi fold kedua, hanya 7 fold tersisa,
hasil setara dengan registry tanpa checkpoint, 80 trial, penolakan identitas
baru. Belum dieksekusi di checkout penuh karena clone serta paket pytest tidak
tersedia di lingkungan lokal ini; tunggu CI dan peninjauan sebelum merge.

Data historis/holdout tidak disentuh; tidak ada backtest historis, pilot,
pengiriman sinyal actionable, trading, atau perubahan Master Log/dashboard.
