# Penemuan proyek · usulan untuk OSS-D

Pada 13 Desember 2026 API GitHub menampilkan repo publik dengan deskripsi kosong, tanpa topik dan [Pages](https://2013tib-droid.github.io/Xauusd/) berstatus built. Semua usulan berikut menunggu persetujuan owner.

**Deskripsi GitHub yang diusulkan**

> XAUUSD M15 quantitative research toolkit with a Python backtester, JavaScript parity checks and synthetic examples for studying execution assumptions and risk.

**Topik** — gunakan `xauusd`, `quantitative-finance`, `quantitative-research`, `python` dan `backtesting` untuk instrumen, bidang dan CLI. Tambahkan `financial-engineering` dan `risk-management` untuk simulasi eksekusi serta sizing, `market-data` untuk validasi format tanpa janji distribusi data, dan `reproducible-research` untuk fixture berseed dan paritas dengan batas reproduksi build yang jelas.

## English navigation proposal

| Reader goal | Destination |
|---|---|
| Run a synthetic simulation | [README quick start](../../README.md) (currently Indonesian). After review of PRs #87 and #88, route to English Quickstart and Installation. |
| Understand the research limits | [Engineering evidence](ENGINEERING_READINESS.md) and [release boundaries](RELEASE_POLICY.md) (Indonesian). Link the proposed English Limitations page once merged. |
| Verify the Python and JavaScript results | [Fixture generator](../../web/tests/make_fixture.py) and [parity runner](../../web/tests/parity.mjs) |
| Contribute safely | [Contribution guide](../../CONTRIBUTING.md) and [proposed starter tasks](PUBLIC_ROADMAP.md) (Indonesian) |

Gunakan frasa pencarian alami pada judul tutorial yang sesuai, misalnya “XAUUSD M15 backtesting with synthetic data”, “Python JavaScript backtest parity”, “lookahead bias in quantitative research” dan “financial engineering position sizing assumptions”.

## Sinyal yang dapat diperiksa

- Satu kandidat lencana dinamis adalah [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/workflows/pages.yml) dengan sumber `https://github.com/2013tib-droid/Xauusd/actions/workflows/pages.yml/badge.svg?branch=main&event=push`. Workflow dan run main terkonfirmasi dalam audit. Sebelum memasang, uji respons SVG dan cocokkan dengan run push main terbaru. Label mencakup situs dan tes bersama. Jangan menyebutnya sertifikasi, hasil investasi atau bukti seluruh workflow lulus.
- Di Pages, usulkan navigasi “Start with synthetic data”, batas penelitian dekat hasil, pilihan bahasa dan tautan GitHub permanen untuk berkas di luar docs. Uji jalur relatif di bawah /Xauusd/ termasuk layar kecil dan keyboard. web/build.sh menyalin docs mentah tanpa merender Markdown. Hindari tautan relatif ke akar repo dari salinan Pages. Tinjau daftar berkas sebelum deploy.
- Untuk replikasi, catat URL commit penuh, opsi CLI, seed dan tanggal akses. Tunda CITATION.cff sampai owner mengonfirmasi nama yang boleh dipublikasikan, judul dan versi yang layak dikutip. Jangan mengarang DOI atau kepengarangan.
