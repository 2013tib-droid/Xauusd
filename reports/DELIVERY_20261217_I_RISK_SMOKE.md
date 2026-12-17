# Paket I — gladi bootstrap tangga modal sintetis (2026-12-17)

Basis: `4bf945bcdcaca7ee54fd67b78f6ef3c3f5958fc3` (PR #124). Modul smallcap yang ada sudah mempunyai aritmetika kelayakan, lot minimum, margin/stop-out, fixed/adaptive, biaya, stress, bootstrap per fold dan censoring. Paket C sudah mempunyai fixture kronologis seluruh tangga dan tidak menjalankan bootstrap. Paket I tidak mengulang implementasi tersebut; hanya mengomposisikan evaluator sintetis yang ada dalam satu entrypoint tanpa masukan file, spec, atau modal.

## Reproduksi

```sh
python -m xauusd.smallcap.ladder_smoke > ladder-smoke.json
python -m unittest discover -s tests -p test_smallcap_ladder_smoke.py
```

Fixture generator bawaan yang sama: 64 peluang fiktif, empat segmen, seed 7, win_rate generator 0,4. Enam kasus (mikro USD 100 dan lima tingkat Standard USD 100/250/500/1.000/2.000), enam risiko × dua kebijakan per kasus. Kedua spesifikasi ilustratif, bukan bukti broker. Sampel evaluasi baru tiap arm; blockchain/hash bukan otorisasi. Untuk arm dengan minimal 30 penutupan, evaluator menjalankan 64 jalur block bootstrap pada masing-masing skenario stress. Jumlah ini sengaja kecil untuk smoke test; bukan 10.000 jalur preregistrasi. Pool bootstrap bersyarat pada transaksi yang dieksekusi masing-masing arm, sehingga tidak dimaknai sebagai perbandingan probabilitas lintas akun. Tidak ada pemilihan modal, peringkat strategi, data nyata atau trading.

Hasil langsung di Python 3.12.16, Linux, source subset diambil melalui GitHub connector pada SHA basis; bukan checkout penuh:

- 3 tes unittest PASS dalam 14,723 detik (termasuk dua report identik, hash kanonik dan penolakan input eksternal).
- 6 kasus × 12 arm = 72; 56 arm menghasilkan bootstrap; 16 di bawah floor dan tidak diberi bootstrap.
- SHA-256 JSON kanonik (sebelum field hash): `040f16edee232d0e401530b91fe53f8ade846d51a88c0a2b0ddf09879dbadf90`.

Suite penuh dan CI pada revisi PR belum diverifikasi. Hasil fixture hanya bukti mekanika, bukan edge, bukan prediksi pasar dan bukan izin broker/pilot. Ambang 20% yang masih usulan tidak diputuskan. HOLDOUT, historical, native, pilot dan trading tetap tidak dijalankan. Tidak mengubah acceptance, pin, workflow, Master Log, dashboard, atau kode simulator yang sudah ada.
