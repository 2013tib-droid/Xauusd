# Phase 02B-ALT2-Q · EV Trading Labs

**Akses M1 memerlukan akun gratis.** Halaman pendaftaran menampilkan nama, email, password minimum delapan karakter dan konfirmasi password, serta opsi Google dan Apple. Halaman login tersedia. Alur setelah submit dan kemungkinan verifikasi email belum diuji. [E1–E3](phase_02b_alt2q/evidence.md)

Katalog publik mencantumkan XAUUSD dengan enam timeframe termasuk M1, 144 file dan rentang 2003–2026. Halaman statistik M1 menyatakan cakupan sampai 22 November 2026. Katalog menyatakan file per tahun dan menandai tahun berjalan sebagai parsial. Ketersediaan aktual tiap file 2020–2026, November sampai akhir bulan dan manifest pascalogin **NOT VERIFIED**. [E1 dan E5](phase_02b_alt2q/evidence.md)

EV menyatakan sumber Dukascopy ticks dengan bid dan ask, M1 berstempel open dalam Unix seconds UTC, dan format JSON gzip berisi OHLC kedua sisi serta volume. Agregasi ulang M1 ke M5/M15/H1/H4/D1 dinyatakan publik. Pairing tick upstream, aturan interval M1, ordering dan tie-break, volume dan penanganan empty minutes belum didokumentasikan secara memadai. Status **NOT VERIFIED**. [E1 dan E5](phase_02b_alt2q/evidence.md)

## Runbook pengguna

1. Buka halaman pendaftaran atau login resmi. Pengguna memasukkan informasi akun dan meninjau ketentuan sendiri. [Pendaftaran](https://evtradelabs.com/register) · [Login](https://evtradelabs.com/login)
2. Sesudah login, buka Data dan pilih XAUUSD, M1, lalu 2023 sebagai pilot overlap. Gunakan tombol Download di katalog. Catat tampilan cakupan 2020–2026 serta 2026 parsial sebelum mengunduh data lain. Langkah antarmuka setelah login masih perlu dikonfirmasi. [Katalog](https://evtradelabs.com/data)
3. Simpan pilot di direktori privat di luar Git dan catat SHA-256, ukuran, tahun, ruang lingkup hak pakai dan ketentuan yang tampil. Sediakan file yang diperoleh secara sah untuk audit. Simpan kredensial secara privat.

Tidak ada akun dibuat atau request file M1 EV dalam fase ini. Pilot dan quality gates EV berhenti di batas autentikasi. File M1 yang dikarantina pada ALT2 tetap dikecualikan. [Catatan ALT2](PHASE_02B_ALT2_DOWNLOAD_REPORT.md)
