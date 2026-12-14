# Phase 05A IQA Limitations

## Research limitations

- Kontrak v1 mengharuskan candle tersedia tepat di boundary. Satu mikrodetik keterlambatan sudah cukup untuk penolakan. Heartbeat dapat menutup candle tepat waktu, tetapi eligibility mensyaratkan quote tepat di boundary. Polling MT5 dengan interval diskret bisa melewatkan quote tersebut dan tidak membuktikan completeness. Readiness integrasi sinyal untuk Phase 05B adalah **BLOCKED**.
- Usulan kontrak eksekusi berversi setelah persetujuan riset perlu mendefinisikan clock authoritative, urutan availability, deadline entry terpisah, cara mengambil quote eksekusi pertama setelah close, validasi risk/expiry, serta fixture parity untuk replay versi baru. Parameter toleransi entry atau deadline harus ditentukan oleh kontrak dan dibuktikan sebelum dipakai. Phase 05A-IQA mempertahankan strategi v1.
- Semantik harga setelah boundary bersifat konservatif. Perubahan pada executable side yang sudah dikonfirmasi mengakhiri eligibility. Peralihan dari referensi close ke quote boundary dibatasi oleh bracket, spread v1, dan anggaran risk plan yang ada. Kebijakan ini tidak membuktikan adanya fill atau harga yang bisa dipertahankan.
- S01–S05 dan akun M5/M15 adalah eksperimen terpisah, termasuk S05 dengan arbiter v1. Eksposur gabungan, pemilihan strategi, confidence probability, kelayakan historis, dan profitabilitas berada di luar bukti ini. Historical validation tetap **BLOCKED** dan tidak ada strategi yang qualified.

## Production limitations

- Snapshot MT5 bisa melewatkan tick di antara poll. Stub mengizinkan hanya initialize, symbol_info, terminal_info, symbol_info_tick, dan shutdown. Setelah instrument discovery berhasil, runner menguji reconnect dengan backoff. Kegagalan instrument discovery awal pada CLI menghentikan startup. Status stream_verified=false tetap berlaku dan koneksi broker live **NOT VERIFIED**.
- Penerimaan quote mengandalkan timestamp penerimaan yang diberikan adapter. Timestamp pasar setelah waktu terima ditolak. Sinkronisasi clock terhadap waktu eksternal dan grain timestamp lintas provider belum dikualifikasi. Untuk tick tanpa native sequence dengan timestamp identik, key stabil menyajikan urutan deterministik. Bukti urutan pasar memerlukan data provider.
- Startup parsial, missing interval dan watermark tertutup dapat menunda readiness. Sistem menjaga gap tetap terlihat dan tidak melakukan forward fill. Kelengkapan interval pasar hanya dapat diklaim dalam scope fixture dan provenance feed yang sudah diverifikasi. Kalender dan news live default unknown.
- SQLite memerlukan writer tunggal dan storage lokal. Recovery memindai seluruh jurnal sambil memegang writer lock. Pengukuran pada 128 hingga 19.062 event sintetis tidak menetapkan kapasitas produksi, RTO, RPO, atau durabilitas saat daya mati. Retensi, pemulihan storage fisik, replikasi dan migrasi otomatis belum diuji.
- API read-only mengandalkan last committed checkpoint. Kehilangan proses writer diketahui melalui deadline freshness atau event koneksi berikutnya. Crash mendadak dapat meninggalkan quote dan eligibility yang masih terbaca selama sisa window. API dapat menemukan error SQLite, offset checkpoint yang tidak cocok, dan payload yang gagal validasi. Rekonsiliasi writer pada startup memeriksa modifikasi proyeksi yang masih berbentuk payload valid. Snapshot lintas endpoint atau request berbeda tidak menjamin waktu observasi yang sama.
- Server default loopback dan belum menjalani pengujian production authentication, TLS, atau load. Jurnal original dapat diarsipkan dan dibaca dengan eligibility tertutup. Jurnal v2 memakai file baru dan cursor baru.

[Kontrak API](../docs/PHASE_05A_API_SPEC.md) · [Laporan pengujian](PHASE_05A_IQA_TEST_REPORT.md)
