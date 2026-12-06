# Phase 03A — Spesifikasi penelitian XAUUSD

Phase 02B data qualification berstatus **BLOCKED**. Baseline engineering yang disetujui adalah `41931c4adb58baa4f4113821d7865f4b6c14b573`. Phase 03B menguji kebenaran perangkat lunak pada XAUUSD M5 dan M15 menggunakan fixture sintetis di memori.

Hipotesis awal adalah bahwa kondisi pasar berbeda memerlukan aturan entry berbeda. S01 menguji pullback dan reclaim dalam tren H1, S02 menguji reentry Bollinger di pasar ranging, S03 menguji konfirmasi close setelah kontraksi volatilitas, S04 menguji breakout range Asia selama jendela London, dan S05 menguji routing deterministik berdasarkan rezim. Parameter awal dibekukan dalam [konfigurasi v1](../configs/phase_03b.v1.json). Perubahan konfigurasi menghasilkan hash baru, sehingga setiap eksperimen dapat ditelusuri ke parameter yang dipakai.

Bandingkan S05 dengan S01–S04 pada urutan event, konfigurasi, kondisi berita sintetis, dan saldo awal yang sama. Setiap pasangan strategi dan timeframe menggunakan akun tersendiri. Bandingkan arah sinyal, strategi sumber, keputusan no-trade, serta jalur simulasi entry dan exit. Uji juga bahwa pemotongan stream atau perubahan event sesudah cutoff tidak mengubah keputusan pada prefix. Rincian gate, konvensi indikator dan eksekusi ada di [spesifikasi Phase 03B](PHASE_03B_STRATEGY_SPEC.md).

Data historis hanya dapat dipertimbangkan setelah semua gate wajib Phase 02B dipenuhi dan ruang lingkup validasi berikutnya disetujui. Kriteria uji tahap ini mencakup akurasi numerik, point-in-time availability, kontrol risiko, determinisme, dan kompatibilitas regresi engine. Hasil fixture tidak mengestimasi win rate, Sharpe, ataupun profitabilitas XAUUSD.
