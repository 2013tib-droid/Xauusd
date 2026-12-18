# Progres 9–10 · eksekusi dan pemulihan

## Gladi lokal sintetis

Gunakan checkout bersih pada SHA PR, Python 3.12 dengan requirements-data.txt dan Node 22.
Simpan versi dependensi, SHA, log dan JSON di direktori privat di luar checkout.
Contoh Bash untuk satu penulis. Pertahankan nilai run saat melanjutkan.

```bash
set -eu
sha=$(git rev-parse HEAD)
test -z "$(git status --porcelain)"
run=$(mktemp -d)
echo "$run"
printf '%s\n' "$sha" > "$run/head"
python -m pip freeze > "$run/packages"
node --version > "$run/node"
# Lanjutkan dari sini dengan run yang sama setelah interupsi
test "$(cat "$run/head")" = "$(git rev-parse HEAD)"
test -z "$(git status --porcelain)"
python -m pip freeze | diff "$run/packages" -
node --version | diff "$run/node" -
python -m xauusd.riset.paket_c --checkpoint-dir "$run/folds" > "$run/report.tmp"
PAKET_C_JSON="$run/report.tmp" GITHUB_SHA="$(git rev-parse HEAD)" node --test tests/research-readiness*.test.mjs
mv "$run/report.tmp" "$run/report.json"
sha256sum "$run/report.json"
```

Hanya fold R2 yang dilanjutkan. Tahap lain dihitung ulang. Jika identitas atau
digest berbeda, hentikan dan simpan bukti kegagalan. Gunakan direktori baru
untuk revisi baru. Jangan mengedit checkpoint. Untuk UAT, jalankan
`python -m http.server 8000 --bind 127.0.0.1 --directory web` lalu buka
`/research-readiness.html` dan pilih report.json. Periksa 12 baris per kombinasi,
profil micro hanya pada USD 100 dan hasil lama hilang saat JSON rusak dimuat.
Pada viewer v1.99 pilih sumber R3 (fixture independen), R1-M5 atau R1-M15.
Periksa 12 baris per kombinasi pada setiap sumber (432 keseluruhan per sumber).
Ladder R1 hanya menampilkan ringkasan yang memang tersedia; hash unit adalah klaim
laporan, seluruh metrik yang tidak diterbitkan ditampilkan —. Jangan campurkan
hasil R1 dengan R3 atau membuat ranking. Laporan R3-only lama diberi label ladder
tidak tersedia; ladder parsial/rusak ditolak. Tidak ada akses data atau gate baru.

R1-M5 dan R1-M15 menyimpan synthetic_ladder masing-masing, dengan hash unit
di sel sumber. R3 di viewer tetap memakai fixture akun independen untuk menguji
kasus biaya dan sampel. FAILED_TARGET terbatas pada target fixture yang dapat
dinilai. NOT_EVALUABLE mengikuti batas sampel evaluator. Hasil tersensor atau
target tercapai tetap INSUFFICIENT_EVIDENCE. Tidak ada ranking atau keputusan
kelayakan strategi. Registry R2 tetap 10 kandidat tetap × 8 fold. R4 terkunci.

## Urutan Dev setelah izin tertulis

1. Owner dan reviewer mengikat hak simpan, provider/demo, SHA alat, mandat,
   zona D-TZ, kalender, B19, ruang dan segregasi. Tunggu penerimaan host/VPS
   dan review independen. Hentikan jika salah satu belum terpenuhi.
2. Buat [permintaan per chunk](DELIVERY_CI_DATA_DELTA_20261217.md).
   Verifikasi artefak independen, offset, closure, jumlah dan hash kanonik.
   Pemetaan metadata saja tidak menutup PVA-01.
3. Ikuti [HIST-EXP-01](DELIVERY_D_RESEARCH_20261216.md) hanya pada tahap Dev
   2020–2022 UTC. Arsipkan plan.json dan acquisition_summary.json. Lanjutkan
   hanya dengan identitas, mandat, bukti dan tujuan identik. Karantina gap,
   konflik dan cakupan tak pasti. Jangan menganggap hasil stabil sebagai lengkap.
4. Gunakan [ekspor dan verifikasi](PREVPS_A_RUNBOOK_EKSPOR_DEV_M5M15.md).
   Cocokkan SHA masukan, checkpoint bulanan, deduplikasi, bucket parsial,
   cakupan dan MANIFEST.json. Ajukan hasil ke reviewer untuk gate terpisah.
5. Berhenti sebelum eksekusi historis. Perlu keputusan owner dan bukti gate
   per sel. Status tetap 0/16 VERIFIED, 0/11 READY. Tidak ada mandat holdout.
   Integrator menyelaraskan Master Log, progres.html dan matriks setelah
   kedua jalur diterima.
