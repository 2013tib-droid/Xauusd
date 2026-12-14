# Phase 03B — Spesifikasi strategi

## Waktu dan input

Riset memakai candle bid dan ask OHLC M5 atau M15 dengan interval UTC `[opens_at, closes_at)`, tanda `complete`, dan waktu `available_at`. Kuotasi open bid/ask disampaikan sebagai event tersendiri. Timestamp wajib timezone-aware dan dinormalisasi ke UTC. Harga harus positif, finite, memenuhi susunan OHLC, dan ask harus setidaknya sebesar bid untuk setiap komponen OHLC. Kuotasi open yang teramati harus konsisten dengan open candle yang bersangkutan.

H1 dibangun dari 12 bar M5 atau 4 bar M15 yang lengkap dan berurutan pada grid UTC. Pemetaan as-of hanya membaca H1 yang semestinya sudah selesai pada close LTF. Tepat pada pergantian jam, candle LTF terakhir dapat menyelesaikan H1 dan memakai hasilnya pada event close yang sama. H1 berikutnya baru dapat dipakai setelah semua komponennya tersedia. Jika partisi terbaru kurang satu bar, H1 lama tidak diteruskan. Gap tak terjadwal, candle invalid pada slot yang sah, dan keterlambatan lebih dari 60 detik mengulangi seed LTF/H1. Jadwal sintetis eksplisit dapat mempertahankan warmup melintasi penutupan terjadwal. Rincian kebijakan reopening dan provenance ada di [resolusi IQA](../reports/PHASE_03B_IQA_RESOLUTION_REPORT.md). Candle out-of-order menghasilkan no-trade dan tidak merevisi state yang telah diterbitkan. Rilis terlambat hingga 60 detik boleh memperbarui indikator, tetapi target entry pada boundary tersebut sudah terlewat.

## Indikator dan warmup

Semua indikator harga memakai sisi bid. Indeks `t` menandakan candle signal yang baru ditutup.

| Indikator | Formula dan initialization |
| --- | --- |
| EMA20/50 | Seed pada close pertama. Rekurensi `EMA[t] = EMA[t-1] + 2/(n+1) × (C[t] - EMA[t-1])`. Publikasi dimulai pada observasi ke-`n`. |
| TR / ATR14 | TR pertama adalah `H-L`. Berikutnya `max(H-L, abs(H-Cprev), abs(L-Cprev))`. Seed ATR dari rata-rata TR pertama sebanyak `n`, lalu `ATR[t] = ATR[t-1] + (TR[t] - ATR[t-1])/n`. |
| ADX14 | `up=H-Hprev`, `down=Lprev-L`. DM positif memakai `up` jika positif dan menang ketat atas `down`, DM negatif simetris. Tie menghasilkan nol. Smooth TR dan kedua DM dengan seed SMA atas `n` transisi pertama dan rekursi Wilder `s += (x-s)/n`. `DI±=100×DM±smooth/TRsmooth`. `DX=100×abs(DI+-DI-)/(DI++DI-)`. Denominator nol memberi nol. ADX di-seed SMA atas `n` DX lalu menggunakan Wilder. Nilai pertama muncul pada candle ke-`2n`. |
| Bollinger 20 | `SMA20(C) ± 2×σpop(C)`. Window untuk rail saat ini mencakup `t`, dan pembanding sebelumnya memakai rail dari `t-1`. |
| Donchian 20 | `max(H)` dan `min(L)` dari `[t-20,t-1]`. |
| Kontraksi | `ATR[t-1] / mean(ATR[t-21:t-2])` dengan kedua batas penyebut inklusif. Setup S03 membutuhkan rasio ≤ **0,80**. |
| Ekspansi | `ATR[t] / ATR[t-1]` ≥ **1,20**. Penyebut nol pada rasio volatilitas menghasilkan data tidak tersedia. |

Gate warmup berlaku untuk semua eksperimen agar pembandingan menggunakan eligibility yang sama. LTF perlu EMA lambat, ADX, ATR positif, close dan EMA cepat sebelumnya, rail Bollinger sebelumnya, Donchian dan riwayat ATR yang cukup. Dengan default dan data bervariasi, ambang nominal LTF adalah 50 bar. H1 perlu EMA20, EMA50 dan ADX14 pada bucket H1 terakhir, sehingga ambang nominal H1 adalah 50 H1 utuh. Riwayat H1 yang terpotong mulai dihitung dari bucket utuh berikutnya. ATR/ADX seed eksplisit ini adalah bagian dari versi penelitian dan berbeda dari inisialisasi EWM legacy.

## Aturan entry

| ID | Syarat dan arah |
| --- | --- |
| S01 | Long bila ADX H1 ≥ 25, EMA cepat H1 > EMA lambat H1, `C[t-1] ≤ EMA20[t-1]` dan `C[t] > EMA20[t]`. Short membalik ketiga pertidaksamaan arah, dengan ambang ADX yang sama. Reclaim ditentukan oleh close, sehingga wick saja tidak cukup. |
| S02 | ADX H1 ≤ 20 dan band saat ini memiliki lebar positif. Long bila close sebelumnya di bawah lower band sebelumnya dan close saat ini di dalam band inklusif. Short bila close sebelumnya di atas upper band sebelumnya dan close saat ini di dalam band inklusif. |
| S03 | Setelah kontraksi ≤ 0,80, close > batas atas eksklusif periode atau close < batas bawah eksklusif periode memicu long atau short. Touch ataupun wick di luar tanpa close tidak memicu entry. |
| S04 | Long ketika close sebelumnya ≤ Asian high dan close sekarang > Asian high. Short ketika close sebelumnya ≥ Asian low dan close sekarang < Asian low. Seluruh range Asia harus sudah tertutup dan memiliki semua slot. |
| S05 | Rezim diperiksa berurutan. Spread/ATR > 0,15 memberi `DISLOCATED`. Data rezim yang belum lengkap memberi `UNKNOWN`. Ekspansi ≥ 1,20 mendahului tren dan ranging. Jika tidak ada ekspansi, ADX H1 ≥ 25 dengan EMA H1 tidak sama memberi `TRENDING`, ADX H1 ≤ 20 memberi `RANGING`, dan sisanya `UNKNOWN`. Routing berturut-turut `TRENDING → S01`, `RANGING → S02`, dan `VOLATILITY_EXPANSION → S03/S04`. `UNKNOWN` dan `DISLOCATED` menghasilkan no-trade S05. Standalone memakai filter aturannya sendiri serta gate data dan risiko bersama. |

Arah berlawanan dari kandidat dalam satu routing menghasilkan `OPPOSING_SIGNALS`. Jika arahnya sama, prioritas default `S03, S04, S01, S02` memilih satu. Kandidat dan strategi sumber tercatat. Skor `1` adalah indikator bahwa aturan dan gate lolos, tanpa interpretasi probabilitas. No-trade memakai skor `null`.

## Jendela sesi

Jendela default memakai waktu sipil `Europe/London`. Range Asia `[00:00, 07:00)` dan jendela London `[08:00, 11:00)` berlaku pada tanggal lokal yang sama. Semua jendela dapat dikonfigurasi sebagai batas kuartal jam dalam hari yang sama dengan urutan `asian_start < asian_end ≤ london_start < london_end`. Komponen range adalah candle dengan open di dalam interval setelah konversi ke UTC. Candle pemicu harus membuka pada atau setelah London mulai dan signal serta entry harus tersedia sebelum London berakhir. Tidak ada rollover range ke tanggal berikutnya. DST mengikuti IANA. Batas waktu lokal yang tidak ada atau ambigu menonaktifkan S04 pada tanggal tersebut. Rentang 00:00–07:00 default mencakup enam jam UTC saat spring-forward dan delapan jam saat fall-back. Kalender hari libur/market closure tetap berada di luar predikat sesi sintetis ini.

## Risiko dan eksekusi

Pada boundary yang sama, candle close diproses lebih dahulu, lalu kuotasi open yang baru. Signal tidak dapat dieksekusi dengan kuotasi yang mendahului publikasinya. Entry berlaku hanya pada boundary close tersebut. Kuotasi yang hilang, terlambat, atau tidak valid menutup kesempatan entry. Tidak ada carry order ke boundary berikutnya.

Pada signal, perkirakan bracket dari close ask untuk long atau close bid untuk short. Pada open, periksa ulang spread/ATR, status berita, equity, dan limit posisi. Gunakan ask untuk long dan bid untuk short, lalu terapkan slippage adverse bila dikonfigurasi. Bracket final berjarak `1,5 × ATR signal` dari fill, dengan target `2 × jarak SL`. Harga referensi, SL dan TP harus positif, dan posisi tidak dapat dibuka sudah menyeberangi stop berdasarkan kuotasi yang dapat dieksekusi. Risiko default 0,25% dari equity. Ukuran lot adalah anggaran risiko dibagi `100 oz × (jarak SL + slippage exit) + komisi round-turn per lot`, dibulatkan turun ke langkah lot dan dibatasi maksimum. Lewati ukuran di bawah minimum. Default lot minimum dan langkah 0,01, maksimum 100, komisi nol dan slippage nol adalah asumsi fixture. Risiko terencana tidak membatasi kerugian gap. Default satu posisi per akun eksperimen. Posisi yang masih dibawa ke open mereservasi open itu pada konfigurasi satu posisi.

Exit long menggunakan bid, exit short menggunakan ask. Open gap yang terlihat didahulukan. Stop gap menggunakan kuotasi open dengan slippage adverse, dan target gap menggunakan harga order. Untuk range candle yang keduanya menyentuh SL dan TP, SL selalu menang. Stop intrabar diisi pada SL ditambah slippage adverse. Target intrabar diisi pada harga TP. Intrabar exit baru diterbitkan saat OHLC lengkap tersedia tanpa menebak detik kejadian. Time stop memakai kuotasi open pada 120 menit sejak entry setelah pemeriksaan open gap. Durasi yang dikonfigurasi harus kelipatan 15 menit. Bila cakupan hilang, likuidasi konservatif pada kuotasi valid pertama dengan alasan `DATA_GAP`. Batas waktu dapat terlewati bila tidak ada kuotasi valid. Posisi dan pesanan di akhir prefix tetap tercatat terbuka atau pending.

`NewsFilter(timestamp)` mengembalikan `CLEAR`, `BLOCKED`, atau `UNKNOWN` berdasarkan pengetahuan pada timestamp. Absen atau `UNKNOWN` menutup gate, sama halnya dengan blackout. Fixture comparison memasang stub `CONSTANT_CLEAR_V1` secara eksplisit.
