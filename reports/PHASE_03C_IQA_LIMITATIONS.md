# Phase 03C-IQA — Limitations

## Research limitations

- Walk-forward membagi observation berdasarkan availability, outcome end, purge, embargo, dan warmup. Ia memanggil pemilih training sebelum scorer test. Caller dapat mengakses state di luar argumen dan dapat memakai ulang akun. Kandidat di registry eksperimen belum menjadi allowlist dalam callback training. Research evaluation tetap FAIL untuk freeze.
- Observasi Phase 03C bersifat sintetis. Metadata source, SHA, config hash, dataset hash, dan experiment identity mendukung reproduksi. Qualifier historis yang mengautentikasi lineage dan OOS sebagai satu rantai bukti belum diimplementasikan. Gate Phase 02B tetap berlaku. Kalender holdout dipakai hanya sebagai batas tanggal, dan data holdout tidak dibuka.
- PBO memvalidasi jumlah dan panjang row panel. Makna timestamp dan keselarasan observation identity ditentukan caller karena API menerima array posisi. DSR memerlukan basis annualisasi trial dan effective trial count dari caller, serta asumsi skala observation yang sama. Ketergantungan serial dan korelasi kandidat membatasi interpretasi.
- Static cost stress memakai fixed fills dan fixed sizes. Perubahan biaya yang mengubah fill, ukuran, jumlah trade, dan urutan event memerlukan execution replay tersendiri. M1 touch tidak mengidentifikasi midpoint dan spread exit secara unik.
- Daily drawdown memakai snapshot UTC. Intraday memakai equity teramati setelah event dan reset peak per hari UTC. Keduanya dapat melewatkan ekstrem equity di antara marks. M1 MAE/MFE adalah bounds, dan waktu exit tercatat pada availability bar.
- Durasi exposure adalah wall clock. Fresh quote yang absen dapat menyebabkan posisi belum ditutup pada batas input. Tick dan M1 dipilih per akun. Kontrak coverage untuk feed campuran belum tersedia.

## Production limitations

- Portfolio mengandalkan satu actor yang menyerialisasi mark, reserve dan release, dengan satu batch per arbitration instant. Freshness bergantung pada timestamp mark yang disediakan caller. Actor menolak reservation untuk timestamp selain mark terakhir, tetapi tidak memiliki trusted feed clock independen.
- Restart menghilangkan order ID, reservation, dan loss lockout. Reproduksi membuat actor baru dan menunjukkan ID yang sama dapat kembali diterima. Persistensi transaksional, broker reconciliation dan recovery belum tersedia.
- Quote replay menggunakan model executable side tanpa order-book depth, antrean, partial fills, atau model latensi venue. Gap bisa membuat realized loss melebihi planned risk. Loss lock menghalangi entry, dan tidak melikuidasi posisi yang masih terbuka.
- Scope PASS execution dan portfolio dibatasi pada engineering sintetis yang diuji. Historical validation BLOCKED, strategy qualification NO QUALIFIED STRATEGY, dan profitability NOT VERIFIED.
