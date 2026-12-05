# Phase 02B-ALT2-Q · Klasifikasi gap Sepaul

| Klasifikasi | Jumlah |
|---|---:|
| VERIFIED MARKET CLOSURE | 0 |
| VERIFIED SESSION BREAK | 0 |
| VERIFIED HOLIDAY | 0 |
| CONFIRMED DATA LOSS | 0 |
| UNKNOWN | 1.608 |

JSONL mencatat setiap pasangan bar bertetangga dengan selisih lebih dari satu menit. Missing minutes dihitung sebagai selisih menit dikurangi satu. Sebanyak 1.499 interval memiliki minimal lima menit tanpa bar, 109 memiliki 1–4 menit, dan yang terpanjang memiliki 4.388 menit. Timestamp memakai interpretasi UTC publisher. Rentang sebelum bar pertama dan setelah bar terakhir merupakan coverage di luar snapshot sehingga tidak dihitung sebagai observed gaps internal. [Klasifikasi per gap](phase_02b_alt2q/gap_classification.jsonl)

Closure, break dan holiday memerlukan jadwal historis broker yang berlaku untuk instrumen dan interval itu. Confirmed data loss memerlukan bukti bahwa feed semestinya memuat observasi dan kehilangan tersebut terjadi, misalnya pemberitahuan insiden atau tick sumber yang dapat dicocokkan. Pola mingguan, jeda rollover dan hari libur umum belum memenuhi ambang pembuktian. Kalender historis feed-specific, expected active minutes, serta missing ratio bulanan dan keseluruhan berstatus **NOT VERIFIED**. [S1–S3](phase_02b_alt2q/evidence.md)
