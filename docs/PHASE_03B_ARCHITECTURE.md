# Phase 03B — Arsitektur

## Audit kontrak engine

| Area | Python | JavaScript |
| --- | --- | --- |
| Input dan strategi | `Backtest(df, strategy, config)` memakai bid OHLC berindeks waktu pembukaan. `Strategy.generate(df)` menghasilkan `side/sl/tp/inv_level` pada bar konfirmasi. | `runBacktest(rawDf, strategy, userConfig)` memakai kolom bid OHLC dan `ts`, dengan `strategy.generate(df)` dan array sinyal ekuivalen. |
| Entry dan risiko | Sinyal indeks sebelumnya dieksekusi pada open berikutnya. Spread tetap dari config, bracket absolut dari strategi, sizing berdasarkan jarak entry ke SL serta biaya. | Kontrak eksekusi dan sizing yang sama, dengan konfigurasi dan nama kolom mengikuti gaya JavaScript. |
| Lifecycle | Manajemen partial, breakeven, trailing, time stop dan exit paksa pada akhir input. Open diketahui lebih dulu dan stop intrabar diprioritaskan. | Urutan event ekuivalen dengan engine Python dan diperiksa sampai level fill pada golden parity. |
| HTF | `htf_bias` menggeser satu bucket yang di-resample, dengan proxy bias close terhadap EMA. | `htfBias` membawa HTF hasil penutupan bucket sebelumnya melalui port indikator. |

Kontrak legacy tidak membawa `available_at`, status kelengkapan partisi, harga ask OHLC, atau event kuotasi terpisah. Penggunaan bracket absolut dari bar sinyal tidak dapat mempertahankan SL dan TP dengan jarak yang ditentukan dari harga entry aktual bila open mengalami gap. Exit paksa di akhir input juga mengubah hasil trade saat prefix diperpanjang. Phase 03B menambahkan modul Python terisolasi untuk kontrak ini. State dan hasil engine lama tetap dapat direproduksi melalui port JavaScript yang telah diuji. Phase 03B memakai konstanta `CONTRACT_SIZE` dari engine. Revisi IQA memakai pembulatan lot rasional di lapisan riset untuk mengatasi batas lot yang direproduksi. Paritas JavaScript yang diverifikasi adalah paritas engine existing. Phase 03B belum memiliki port JavaScript.

## Alur dan kepemilikan state

1. `market.Candle` dan `market.Quote` membawa event dan waktu ketersediaan. `Replay.feed` memerlukan urutan kronologis yang ketat dengan close sebelum quote open pada timestamp yang sama. Input sintetis dihasilkan di memori oleh `synthetic`.
2. `features.FeatureEngine` memperbarui state indikator secara incremental, menyatukan H1 dari partisi grid yang utuh, mengikat H1 as-of dan menghitung range sesi dari buffer candle lengkap. `FeatureFrame` membawa snapshot dan alasan kegagalan data.
3. `strategies` menentukan rezim dan menerapkan fungsi strategi murni, masing-masing menerima snapshot dan konfigurasi serta mengembalikan proposal opsional. Arbitrase memilih sumber sinyal untuk S05 secara deterministik.
4. `signals.SignalEngine` menggunakan `risk.RiskGate` dan memproduksi satu keputusan untuk setiap close event, termasuk no-trade. `Signal.as_json()` mengikuti [JSON Schema Draft 2020-12](../schemas/phase_03b_signal.v1.schema.json). SL/TP di keputusan adalah rencana berbasis close.
5. `replay.Execution` memiliki saldo, posisi dan event fill. Kuotasi open digunakan untuk recheck, menentukan level aktual dan mengisi entry. OHLC lengkap hanya digunakan untuk observasi exit pada interval yang diketahui, dan cakupan yang putus memicu `DATA_GAP`. Eksekusi memakai ID trade yang terurut dan mencatat waktu signal pada entry/reject serta config hash pada entry. Akhir stream tidak memicu exit buatan.
6. `synthetic.run_suite()` menyusun registry tiap run dari semua eksperimen. Registry mencatat strategi, timeframe, nama dan versi fixture, hash input, konfigurasi lengkap dan hash, SHA sumber, asumsi equity/news, hitungan keputusan dan sumber, event eksekusi, state akhir, serta hash trace keputusan dan eksekusi. Simpan output dengan nama unik bila menjalankan beberapa konfigurasi.

Hash konfigurasi dan trace memakai SHA-256 atas JSON UTF-8 yang deterministic, dengan key terurut, separator tanpa spasi, dan nilai non-finite ditolak. Registry hanya menghitung perilaku software pada fixture. Akun M5 dan M15 independen, sehingga limit posisi berlaku masing-masing. Mode portfolio lintas timeframe, feed broker, kalender berita historis, dan adaptor eksekusi live berada di luar fase ini.
