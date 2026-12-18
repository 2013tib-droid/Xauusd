# Paket D · handoff untuk integrator A

Basis main `ebd742908643abee07edc07e1651a7dfbfba9666`. Instruksi #148
`62ac131f461ede6f6ef9425a4251c7d564517be1`. Implementasi
`fe38e2bb19ac999aff50a924a8089e10a35f6258` mengubah modul receipt dan tes
writer #140 serta menambah verifier dan tes handoff. Diff kode 4 file,
+261/−4. Viewer D1, matriks, konfigurasi, preregistrasi dan workflow tetap.

## P8

Gunakan direktori baru di luar repo. Perintah berikut memakai satu sesi
writer per timeframe dan menulis M5.json serta M15.json secara eksklusif.

```sh
out=$(mktemp -d)
P8_OUTPUT_DIR="$out" python -m pytest -q tests/realtime/test_mock_receipt_writer_integration.py
```

SHA berasal dari HEAD checkout. Lima penolakan per skenario terdiri dari
satu duplikat, satu invalidasi API sebelum konsumsi, dua upaya setelah
stop dan satu expiry pada sesi baru. PENDING berada di luar jendela
ringkasan. Identitas berasal dari snapshot dan envelope mock. Hasil receipt
tanpa ID bergantung pada urutan sesi uji yang sama. Tidak ada payload
market atau akun, bukti persistensi lintas sesi maupun otorisasi.

## P10

Gunakan JSON tunggal dari langkah #141 pada checkout yang sama. Ambil
SHA Git dan SHA-256 byte file dari catatan pengirim yang dipercaya.

```sh
python -m xauusd.riset.handoff "$PAKET_C_JSON" --expected-sha "$GITHUB_SHA" \
  --expected-file-sha256 "$EXPECTED_FILE_SHA256"
```

Sukses menghasilkan manifest JSON ke stdout. Penolakan memiliki exit nonzero.
Digest kanonik evidence memakai protocol.digest. Validasi mengikat matriks,
pin, akun, sumber kandidat dan protokol lokal. Hash lokal pada tes CI
hanya memeriksa konsistensi pembacaan. Hash tidak mengautentikasi pembuat,
membuktikan isi metrik, atau memberi kualifikasi. Tidak ada regenerasi R2
atau penulisan checkpoint oleh verifier.

## Bukti dan batas

Draft [#151](https://github.com/2013tib-droid/Xauusd/pull/151). Python 3.12.14 lokal.

- `python -m pytest -q tests/realtime/test_mock_receipt*.py` lulus 11 tes
  dan 22 subtes dalam 688,33 detik, termasuk ringkasan M5 dan M15 di
  memori. P8_OUTPUT_DIR tidak disetel. Penulisan file opsional belum
  diuji. Ada peringatan deprecasi anyio/pytest dan Starlette/httpx.
- `python -m pytest -q tests/test_synthetic_handoff.py` lulus 13 tes
  metadata dalam 0,87 detik. Tidak ada rerun R2 lokal.
- Pada commit `52115f9dd2f82dec3cf083e6a12379d30d504348` kedua workflow
  INT-CAL lulus. [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/50290517335)
  sudah melewati pembuatan JSON dan masih berjalan, demikian pula
  [W-NAT](https://github.com/2013tib-droid/Xauusd/actions/runs/50290517269).
  Tes dengan PAKET_C_JSON memeriksa laporan aktual terhadap GITHUB_SHA.
  Lihat Checks pada HEAD draft untuk hasil terbaru.

Pilot NO-GO, 0/16 VERIFIED, 0/11 READY, R4 FINAL_HOLDOUT_LOCKED.
Tanpa historical backtest, akses holdout, collector nyata, eviction
produksi, deploy atau trading. Integrator A memegang perubahan status
bersama dan keputusan integrasi.
