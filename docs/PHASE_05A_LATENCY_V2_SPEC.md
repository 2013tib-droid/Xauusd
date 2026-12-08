# Phase 05A-IQA-R1 · Latency-Aware Execution Contract v2

Kontrak `2.0.0` berlaku untuk entry plan eksperimental XAUUSD pada feed fixture sintetis. Strategi, fitur, arbiter S05 dan konfigurasi strategi `1.0.0` berasal dari baseline riset `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`. Pembanding eksekusi ketat v1 berasal dari IQA `ab2088d19e04b28b1681a8c781c6e58a0d9636ba`. V1 tetap menjadi default CLI. V2 bekerja melalui pilihan `--execution-contract v2` dan jurnal khusus v2.

## Waktu dan kelengkapan feed

| Istilah | Definisi |
| --- | --- |
| Market timestamp | `market_at` adalah waktu UTC quote dari sumber. Candle menggunakan interval pasar setengah terbuka `[opens_at, closes_at)`. |
| Received timestamp | `received_at` adalah waktu UTC penerimaan yang dicatat adapter. Quote harus memiliki `market_at <= received_at`. Gerak mundur pada jam penerimaan menyebabkan fault. |
| Candle closed timestamp | Boundary grid UTC untuk M1, M5, M15 dan H1. Quote di boundary milik interval berikutnya. |
| Candle available timestamp | `received_at` dari heartbeat watermark yang menyegel interval. Agregat tersedia ketika seluruh partisi M1 lengkap dan tervalidasi, termasuk input H1 yang disyaratkan strategi. |
| Signal published timestamp | Waktu penerimaan watermark yang menghasilkan bar dan keputusan setelah fitur diproses. Candle, keputusan dan state tersedia untuk pembaca setelah transaksi SQLite commit. |
| Authoritative clock | Dalam processor, jam otoritatif adalah UTC `received_at` dari event yang dijurnal. Offline replay dan restart memakai waktu event yang sama. API memakai jam UTC server untuk menilai sisa window dari checkpoint committed dan menolak jam observasi tertinggal. Sinkronisasi jam broker belum diverifikasi. |
| Same-timestamp ordering | Ordinal event SQLite meningkat setelah deduplikasi. Pada timestamp penerimaan yang sama, quote dengan ordinal lebih besar dari publikasi dapat diuji. Quote dengan ordinal lebih kecil tidak dapat dipakai. Urutan harga di dalam candle memakai `MarketEvent.order` berbasis waktu pasar, sequence jika tersedia dan key deterministik. |
| Earliest executable quote | Quote pertama pada urutan jurnal setelah publikasi dengan `market_at >= published_at`. Quote harus maju menurut urutan pasar, berasal dari stream terverifikasi dan diterima dalam batas transport. Jika percobaan pertama gagal, signal diinvalidasi. Quote yang harga pasarnya terbentuk sebelum publikasi tidak dipakai untuk entry. |
| Entry deadline | `candle_closed_at + 5 s`, eksklusif menurut waktu penerimaan. |
| Signal expiration | Deadline entry atau akhir sesi London S04 jika lebih awal. Invalidasi dapat terjadi lebih awal akibat perubahan gate, hilangnya feed, supersession, spread atau drift. |

Heartbeat v2 dari fixture terverifikasi menyatakan bahwa semua quote untuk menit UTC yang telah berakhir pada waktu heartbeat sudah diserahkan. Mock adapter menerbitkan heartbeat sebelum quote pertama menit berikutnya karena generator telah menyelesaikan segmen sebelumnya. Recorded fixture menyimpan heartbeat dalam urutan sumber. Heartbeat dan quote berikutnya boleh berbagi timestamp penerimaan. Processor menerima quote menit berjalan sebelum seal dan dapat menampung agregat satu menit ke depan sambil menunggu seal. Ia menggunakan quote terakhir dari menit sebelumnya yang tiba sebelum heartbeat selama delay transport valid. Tick baru untuk menit yang sudah disegel menyebabkan `QUOTE_AFTER_SEAL` dan reset cakupan. Lompatan melampaui penyangga satu menit saat seal hilang menyebabkan fault. Interval open tanpa M1 yang lengkap mengunci strategi sampai warmup pulih. Candle yang committed bersifat immutable.

## Publikasi dan revalidasi

1. `FeatureEngine`, `classify` dan `propose` v1 menentukan setup dan arah dari candle yang tersedia. Kalender dan news dievaluasi point in time. Gate eksekusi diberi identitas tersendiri dari keputusan setup.
2. Publikasi setup dengan delay maksimum 5 detik dapat menunggu quote bila waktu publikasi masih sebelum deadline. Publikasi tepat +5 detik memenuhi batas publikasi tetapi langsung kehilangan window entry. Publikasi di atas +5 detik punya alasan `CANDLE_PUBLICATION_DELAY`. Fitur masih tunduk pada batas freshness v1 untuk pemrosesan candle.
3. Pada quote pertama, processor memeriksa koneksi, circuit breaker, kelengkapan, spesifikasi instrumen, urutan dan freshness quote, kalender, news dan spread. Batas transport 5 detik inklusif, sedangkan deadline entry tetap eksklusif. Pemeriksaan sesi mempertahankan gate v1 untuk interval strategi berikutnya. Saat batas pengetahuan kalender atau news tercapai, status lama berakhir meski blackout berlangsung sepenuhnya di antara dua event.
4. Drift fail-closed menggunakan bid penutupan untuk SELL dan ask penutupan untuk BUY. Sisi yang dapat dieksekusi harus sama persis dengan referensi itu pada presisi harga yang diterima. Pergeseran menguntungkan atau merugikan ditolak dengan `ENTRY_PRICE_DRIFT`. Tidak ada toleransi yang dikalibrasi atau alasan empiris untuk mengizinkan drift pada data sintetis ini.
5. `RiskGate.plan` v1 menghitung ulang reference, SL, TP dan lot dari bid/ask quote pertama yang lolos. Reference adalah ask untuk BUY dan bid untuk SELL. Stop berjarak 1,5 ATR dan target 2 kali jarak stop. Spread/ATR maksimum 0,15, anggaran 0,25% dari ekuitas fixture $10.000 per akun timeframe, dan ukuran lot dibulatkan ke bawah mengikuti step yang disetujui. Loss mengikutsertakan biaya dan slippage dari strategi v1. Bracket atau minimum lot yang tidak muat dalam anggaran menyebabkan penolakan. Konteks dashboard bersifat signal-only dengan nol posisi sintetis. Research dan realtime v2 membandingkan eligibility dan plan pada konteks yang sama.
6. Plan pertama dipertahankan sebagai catatan kandidat. Hanya state `ELIGIBLE` dapat mengekspos referensi tervalidasi. Quote berikutnya dengan spread berlebih atau sisi harga berubah menginvalidasi signal. Fault, diskoneksi, kehilangan cakupan, expiry, dan supersession juga mengakhiri eligibility. Quote berikutnya tidak menghidupkan kembali signal.

Durasi latensi dan kebijakan drift adalah hipotesis rekayasa. Bracket adalah kandidat analitik berpresisi strategi, belum melewati validasi tick grid, pembatasan stop broker atau fill live.

## V1 dan v2

| Kontrak | Eksekusi ketat v1 | Eksekusi latensi v2 |
| --- | --- | --- |
| Publikasi | Availability harus tepat pada close untuk keputusan directional yang berisiko. | Arah setup dapat dicatat meski eligibility masih pending atau ditolak oleh gate eksekusi. |
| Seal candle realtime | Event tiba melewati boundary dan builder menutup bar. | Heartbeat watermark mencatat kelengkapan sebelum seal. |
| Quote entry | V1 realtime mensyaratkan market dan received timestamp tepat boundary. V1 riset mensyaratkan quote open tepat waktu. | Quote pertama setelah publikasi dalam urutan jurnal. Waktu pasar juga harus setidaknya waktu publikasi. |
| Validasi harga | V1 realtime memakai bracket dan lot dari close untuk membatasi quote boundary. V1 riset dapat merekalkulasi fill saat open. | Bid atau ask entry harus sama dengan sisi close. Bracket dan lot dihitung ulang dari quote pertama. |
| Expiry | V1 realtime memakai TTL publikasi 15 detik yang dikurangi freshness dan batas sesi. | Window 5 detik dihitung dari close dan dibatasi expiry S04 serta gate point in time. |
| Replay | Riset v1 mencatat simulasi posisi, fill dan exit pada jalurnya sendiri. | Offline v2 dan ingest realtime fixture memakai `Journal.append` dan `ProcessorV2` untuk eligibility serta entry plan. |
| Identitas | SHA IQA, manifest jurnal versi 2, policy 1.0.0, jalur `/api/v1`. | Kontrak 2.0.0, manifest jurnal versi 3, `config_hash` dan `experiment_id` eksplisit, jalur `/api/v2`. |

`config_hash` v2 menghitung digest serialisasi kanonik manifest yang memuat strategi, policy v1, kontrak v2, instrumen, kalender, news dan baseline. `experiment_id` mengikat kontrak, hash, timeframe dan strategi. `signal_id` juga mengikat waktu open candle. Audit memuat versi dan hash seluruh event serta identitas signal dan eksperimen untuk transisi eligibility. Jurnal memverifikasi manifest dan proyeksi pada restart. File DB dan cursor v1 serta v2 berdiri sendiri. Resep restart writer merekonstruksi pending signal hingga expiry dari jurnal. Event koneksi ulang menginvalidasi state lama sama seperti disconnect.

## Batas integrasi

Setiap signal berstatus **EXPERIMENTAL** dan **NOT_QUALIFIED**. Readiness dashboard berlaku dalam scope mock sintetis dengan API read-only. Status koneksi broker live **NOT VERIFIED** dan readiness sinyal broker **BLOCKED** sampai clock, transport, completeness, kalender, news dan spesifikasi instrumen terverifikasi. Writer yang berhenti mendadak tanpa event diskoneksi dapat meninggalkan checkpoint eligible hingga batas freshness, gate atau window entry. Clock API mengevaluasi batas tersebut pada setiap pembacaan. Reliability broker, kualifikasi historis, routing order dan profitabilitas berada di luar scope.

[Konfigurasi v2](../configs/phase_05a.v2.json) · [Kontrak API](PHASE_05A_API_SPEC.md) · [Laporan uji dan matriks](../reports/PHASE_05A_IQA_R1_TEST_REPORT.md)
