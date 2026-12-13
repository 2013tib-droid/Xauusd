# Berkontribusi pada XAUUSD QuantLab

Mulai dengan [aturan perilaku](CODE_OF_CONDUCT.md), [CLAUDE.md](CLAUDE.md), [rencana yang mengikat](docs/TRADING_PLAN.md) dan [status serta protokol §6](XAUUSD_MASTER_PROJECT_LOG.md). Usulkan satu masalah yang bisa diperiksa dengan data buatan. Cek isu dan PR terbuka sebelum mulai. Untuk perbaikan dokumentasi, tunjukkan bagian yang membingungkan dan cara memverifikasi koreksinya.

## Uji pertama dari akar repositori

Gunakan checkout bersih, Python 3.12 dan Node 22 seperti job `uji`. Contoh untuk shell POSIX berikut tidak memerlukan MT5, Drive, akun atau data pasar.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-data.txt jsonschema==4.26.0
python -m pip install -r requirements-realtime.txt
python -m pip check
python -m xauusd.run --synthetic --strategy all
node web/tests/parity.mjs
node web/tests/no_lookahead.mjs
```

Periksa apakah simulasi selesai dan kedua pemeriksaan Node keluar dengan kode nol. Angka simulasi tidak punya nilai prediktif. Untuk cakupan seperti CI, jalankan juga `npm ci --prefix web/quantlab`, `npm run build --prefix web/quantlab` dan `python -m pytest tests/ -q`. Lihat [urutan lengkap](.github/workflows/pages.yml). Catat kegagalan instalasi atau tes yang dilewati. Jangan mengubah versi diam-diam agar lulus.

## Batas perubahan

- Gunakan hanya contoh sintetis dalam usulan riset. Jelaskan hipotesis, pembanding, biaya, batas waktu informasi, kriteria penolakan dan kontrol negatif sebelum eksperimen. Pisahkan proposal dari izin eksekusi.
- Pertahankan sinyal pada penutupan bar dan eksekusi pada pembukaan berikut, pergeseran H4/H1, sizing tunggal dan asumsi SL lebih dulu. Perubahan indikator, strategi, engine atau metrik yang disetujui wajib menyelaraskan port web, menjalankan `python3 web/tests/make_fixture.py`, memeriksa dan menyertakan perubahan fixture, lalu mengulang paritas. Jangan regenerasi untuk menutupi selisih.
- Jika asal, zona waktu, partisi, izin atau bukti meragukan, berhenti dan catat sebagai belum terverifikasi. Jangan membuka holdout, termasuk berkas campuran. Tunggu keputusan tertulis owner tentang D-TZ, provenance dan L5 sebelum pekerjaan terkait. Phase 04 tetap terblokir menurut log v1.51. Jangan menganggap persetujuan satu tahap berlaku untuk tahap berikut.
- Pilot, pengumpulan, operasi native, perubahan risiko, demo dan live memerlukan keputusan tersendiri sesuai mandat dan §8 rencana. Kontribusi, CI hijau dan rilis tidak membuka gerbang tersebut.

## Dari isu ke PR

1. Pilih formulir bug, dokumentasi atau metodologi. Gunakan input buatan minimal. Jangan kirim ekspor broker, detail akun, token, log sensitif, tangkapan layar pribadi atau lokasi lokal, termasuk dalam riwayat Git dan artefak. Untuk materi sensitif hentikan pengiriman publik dan tunggu kanal privat terverifikasi.
2. Buat cabang dari main terbaru. Batasi diff pada satu tujuan. Tulis dokumentasi dan pesan commit dalam bahasa Indonesia. Nyatakan sumber dan hak atas setiap materi. Tunda materi pihak ketiga bila izinnya belum jelas. Akses publik tidak membuktikan lisensi.
3. Periksa `git diff --cached`. Isi templat PR dengan SHA dasar dan kandidat yang diuji, platform, versi, perintah, jumlah lulus/gagal/dilewati dan keterbatasan. Bedakan bukti sendiri dari laporan orang lain. Untuk perubahan status, periksa nomor log di PR lain dan ikuti §6 dalam PR yang sama, termasuk progres dan matriks bila terdampak. Jika cakupan melarangnya, tahan integrasi untuk rekonsiliasi owner.
4. Minta peninjau independen dari sesi lain mengulang bukti dan kontrol negatif yang relevan pada SHA final. Catat peninjau, SHA, hasil dan batasannya. Ulangi setelah perubahan relevan. Tunggu `uji`, pemeriksaan terkait dan keputusan owner. Jangan menyetujui pekerjaan sendiri atau melewati Protect main.
