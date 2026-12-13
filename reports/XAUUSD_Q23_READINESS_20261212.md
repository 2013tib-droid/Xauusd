# Q23 — Audit kesiapan metodologi strategi

Basis main `2bfa0ab50f6c92a69da147da3788c9fc9997e91a`, 12 Des 2026. Audit dokumenter/statik, bukan eksekusi historis, native atau trading. Tidak ada data pasar/holdout dibuka.
Verdict: desain dapat dilanjutkan dalam lingkup sintetis; Phase 04 BLOCKED / NOT AUTHORIZED, profitabilitas UNKNOWN. Inspeksi statik configs/phase_03c.v2.json, protocol.py, metrics.py, TRADING_PLAN dan laporan Q10/Q12. Tidak menjalankan backtest atau suite repo.

| Area | Bukti statik | Gate/tes berikut |
|---|---|---|
| Temporal | protocol qualification_gate menolak sumber non-sintetis, holdout terkunci; fold membership dicek, train outcome sebelum cut, test mulai sesudah embargo, warmup fitur saja. | Prefix invariance, future perturbation, known-at news, posisi crossing cut; jangan mount holdout. |
| Seleksi | 12 bulan train, 3 bulan test, 1 hari embargo, warmup 7 hari, 8 fold 2023–2024, 10 kandidat dan minimum 30 closed trades train. | Pastikan seleksi memakai train saja dan kandidat/digest tidak berubah setelah hasil. Q10 mencatat re-freeze delta masih perlu. |
| Statistik | acceptance: expectancy >0, PF >=1.3, trades >=300, Sharpe >=1, DD <=15%, DSR >=.95, lower expectancy >0, stress expectancy >0, leakage=0. | Verifikasi metrik dengan sumber marked equity, paired bootstrap, biaya stress replay dan denominators; jangan mengganti threshold demi win rate. |
| Biaya | metrics.py merekonsiliasi spread, executable gross, slippage, komisi; data/spec aktual belum qualified. | Rekonsiliasi carry, margin dan gap; calendar UNKNOWN tidak boleh CLEAR. |
| Provenance | formal_qualification() selalu NO QUALIFIED STRATEGY; Q12 melaporkan provenance self-declare dan sizing boundary kandidat review pending. | Trust root independen dan QA Q12, bukan hash saja. |

Q23-F1 (klarifikasi metodologi): target owner win rate >60% di log §9 bukan field acceptance Phase03C v2. Jangan diam-diam menjadikannya kriteria pemilihan atau mengabaikannya; owner harus membedakan target small-cap dari gate Phase03C dan preregistrasi perubahan sebelum hasil aktual. Contoh aritmetika: 60% menang +0.5R dan 40% kalah -1R memberi -0.1R sebelum biaya, sehingga win rate bukan edge. Q23-F2: TRADING_PLAN §3.5 menyebut amankan BE menjelang berita, sedangkan aturan blackout mewajibkan flat; interpretasi fail-closed flat sesuai CLAUDE.md, klarifikasi dokumenter oleh owner sebelum operasional. Tidak ada perubahan aturan. Q10 mencatat CSV dibaca sebelum slicing; physical development separation wajib. Tidak ada temuan baru yang dianggap teruji runtime.

Rekonsiliasi v1.48 — parameter walk-forward, seleksi dan sembilan ambang sesuai [konfigurasi v2](../configs/phase_03c.v2.json). Aritmetika USD 100 di Q22 tidak mengubah batas risiko per transaksi 0,25% pada konfigurasi ini. D-01/D-02 tetap terbuka.
