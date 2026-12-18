# Continuation Sprint A–D · 18 Desember 2026 (WIB)

## Baseline dan keputusan

Main yang diperiksa: `ebd742908643abee07edc07e1651a7dfbfba9666` (merge #146, 09:56 UTC). Master Log v1.98, web/progres.html, matriks, laporan VPS ronde 5 §12 dan 15 PR terbaru (#133–147) dibaca; 0 PR terbuka saat pemeriksaan. #141–#147 merged (delta #144 masuk main melalui #145). Komentar #147 melaporkan rerun penuh 93 PASS setelah dua kegagalan timing pada host terbebani; ini laporan pelaksana, bukan penerimaan native. Workflow Situs & Uji untuk main tersebut teramati masih berjalan. Tidak ulangi benchmark atau suite VPS yang telah lulus.

**Owner menegaskan Helipod sudah tersedia**, Windows Server 2022 Singapura, 2 shared vCPU, RAM 8 GB, disk 80 GB. Pengadaan selesai, kelayakan K1 gagal (S02 min 4 non-burstable, S03 D: bebas min 100 GiB). Deploy resmi dihentikan; hanya diagnostik aman dan terpisah yang dapat dipertimbangkan. Jangan membeli upgrade/pengganti. NTP diagnostik lulus, B22 formal NOT RUN. Firewall terakhir OFF/akses RDP lewat firewall belum terbukti. K2 tetap `ba16a0ac5a84a590305cd4f7fc723da99b1a867f`; compare GitHub memperlihatkan main 13 commit di depan K2, termasuk deploy/config #147. Jangan mengganti K2 otomatis. K4 tetap DRAF, perlu jawaban owner eksplisit atas [OWN-20261218-K4](vps_deploy_20261218/ronde5/K4_PERNYATAAN_OWNER.txt); persetujuan engineering bukan izin S13/V3 atau gate operasi. Keputusan re-pin kandidat kelak harus mendokumentasikan SHA, delta dan check wajibnya.

## Delivery langsung

| Paket | Hasil / penanggung jawab | Batas |
|---|---|---|
| A – integrasi dan blocker | GPT: rekonsiliasi log/papan/progres/matriks, cek perbedaan K2, pisahkan pengadaan vs kelayakan, ajukan K4 ke owner | K4 tidak dianggap disetujui tanpa jawaban; VPS-SEC-01 tetap terbuka |
| B – Helipod diagnostik | Claude VPS + owner, prompt §B | hanya handoff, akses RDP tidak tersedia di sesi GPT |
| C – Progres 9 | Claude Cloud, prompt §C | PVA-01, hak dan mandat tetap terbuka; tidak ada data pasar |
| D – Progres 8/10 | GPT: viewer memunculkan ladder R1 M5/M15 dari JSON yang sudah diterbitkan #141; Codex: sisa otomasi sintetis, prompt §D | tidak menambah strategi, trial atau gate; tidak ada koneksi broker |

### D1 — viewer R1

`web/research-readiness.mjs` dan HTML menambahkan pilihan sumber R3 (default) / R1-M5 / R1-M15. R3 tetap 432 baris. Setiap R1 memuat 432 ringkasan terpisah (5 modal, profil micro hanya USD 100, enam biaya × enam risiko × dua kebijakan), dengan hash unit sebagai klaim laporan. Total R1 864 baris. Tidak menggabungkan data, melakukan ranking, atau menghitung PF/win rate/expectancy yang tidak diterbitkan. Penyebut peluang dan streak R1 juga tidak tersedia; tampil —. File R3-only lama masih dapat dibaca dengan label eksplisit ladder tidak tersedia. Jika salah satu ladder ada tetapi lainnya tidak, duplikat, profil tidak sah, hash malformed, statistik invalid atau penilaian tidak konsisten, seluruh pilihan ditolak dan tampilan lama dibersihkan.

Tes terarah lokal pada salinan tiga file viewer/test baseline dari API GitHub, Node v24.24.0: `node --test tests/research-readiness*.test.mjs` **14 PASS / 1 SKIP / 0 FAIL**. Tiga tes baru: 864 baris terpisah, delapan mutasi ditolak, UI berganti sumber dan tidak mengarang metrik. Uji laporan Paket C asli hanya berjalan ketika PAKET_C_JSON ada; CI wajib memakai generator yang sudah ada dari #141. Tidak ada laporan asli yang dibangkitkan pada sesi GPT. Clone git langsung gagal validasi sertifikat; perubahan dikirim lewat konektor GitHub, tidak mengabaikan verifikasi TLS. Bukan bukti browser nyata, CI lengkap atau native. Tidak ada perubahan produksi, data, strategi, kondisi biaya, risiko, atau preregistrasi.

## B — Prompt Claude VPS (salin satu kali)

```
Lanjutkan XAUUSD QuantLab pada Helipod yang SUDAH AKTIF (Windows Server 2022, 2 shared vCPU, RAM 8 GB, disk 80 GB). Repo 2013tib-droid/Xauusd. Baca main terbaru, Master Log, web/progres.html, laporan VPS ronde 5 §12 dan laporan continuation ini. Branch sendiri claude/continuation-helipod-diagnostic; hanya laporan reports/continuation_helipod/ dan bukti tersamar yang sudah diizinkan; jangan menyunting log/dashboard/matriks secara paralel.

Prioritas tunggal VPS-SEC-01: baca status profil firewall, NLA, aturan RDP, jalur pemulihan melalui konsol provider (jangan membuka IP publik baru), serta bukti ronde sebelumnya secara read-only. Jika firewall sudah aktif, jangan matikan; verifikasi bukti sesi baru owner. Jika masih OFF, minta owner hadir di RDP dan memastikan jalur pemulihan; arahkan owner menjalankan prosedur interaktif yang SUDAH ADA pada §12.4, dengan rollback/dead-man dan verifikasi reconnect. Jangan membuat tugas SYSTEM, mengubah firewall/RDP secara sepihak, mengakali pengaman atau membatalkan rollback sebelum bukti koneksi baru. Bila owner tidak hadir atau jalur pemulihan tak tersedia, laporkan BLOCKED. Batasi IP hanya dengan izin terpisah. Jangan reboot, patch, mengubah NTP atau akses admin tanpa keputusan tersendiri.

Helipod tidak qualified: jangan ulang S02/S03, probe CPU, benchmark, 145/93 tes atau lane Drive yang sudah lulus. Jangan jalankan Apply/S13, B22 formal, V0–V8, L8, MT5/collector, OAuth/Drive, data, holdout, pilot, eviction, trading, pembelian/upgrade. Jika host sudah aman, boleh gunakan venv diagnostik yang ada untuk SATU uji delta baru yang eksplisit offline/sintetis dan ringan, jika diperlukan oleh PR baru; catat SHA, batas ruang, durasi dan exit, jangan mengulang hasil hijau. Bila tidak ada delta yang perlu native, berhenti. Tidak boleh mengklaim PASS K1 dari diagnostik. Hasil: laporan bukti tanpa IP, token, username sensitif, raw market data atau kredensial; draft PR bila ada perubahan/bukti material. Serahkan hasil integrator A, jangan merge sendiri.
```

## C — Prompt Claude Cloud

```
Repo 2013tib-droid/Xauusd; gunakan main terbaru, baca Master Log, progres, #122/#140/#141 dan laporan ronde 5/continuation. Branch claude/continuation-pva01-response, area scripts/dev_coverage_plan.py atau modul metadata pendamping baru + tes khusus Dev evidence; jangan sentuh web/research-readiness*, deploy, mock realtime, Master Log, progres atau matriks; laporan reports/continuation_pva01.md.

Progres 9: lanjutkan lembar request PVA-01 #141 menjadi alur REKONSILIASI JAWABAN metadata per exact key [start,end) Dev 2020–2022. Gunakan inventory/request_template dan helper yang sudah ada; jangan membangun ulang akuisisi/normalisasi/manifest. Buat fungsi/CLI offline yang membandingkan lembar request awal dengan metadata jawaban baru terhadap identity, revision, chunk_minutes, kinds dan job keys yang sama, menampilkan kebutuhan yang terpenuhi di tingkat metadata, yang masih hilang, konflik coverage/closure, dan kebutuhan review independen. Identity/plan mismatch atau jawaban di luar exact Dev ditolak; jangan baca artefak bukti isi, CSV, cache, broker atau data holdout. Jangan ubah inventory menjadi bukti independen. Output maksimal METADATA_MAPPED_UNVERIFIED; qualified/authorization/acquisition false. Jangan menulis jawaban atau hash palsu, jangan membuat fixture dianggap bukti. Jika fungsi setara sudah ada, gunakan dan lengkapi hanya delta nyata.

Uji sintetis baru: jawaban parsial, jawaban lengkap metadata (tetap unverified), identity/revision drift, key tidak diminta atau di luar Dev, konflik closure, rujukan hilang, input duplicate/nonfinite dan pengulangan deterministik. Hanya regresi terpengaruh. Keluarkan daftar keputusan/bukti owner yang masih diperlukan untuk PVA-01 dan B19; jangan menghubungi provider/unduh data atau membuka audit umum. PVA-01 tetap OPEN, 0/16 VERIFIED, 0/11 READY. Buat draft PR dan bukti test, integrator A mencatat status setelah hasil; jangan merge sendiri.
```

## D — Prompt Codex

```
Repo 2013tib-droid/Xauusd, main terbaru setelah #146/#147; baca Master Log, progres.html, ronde 5, #125–129/#140/#141, runbook sintetis dan continuation ini. Branch codex/continuation-mock-research-artifacts. Miliki modul/tes receipt mock dan alat packaging hasil sintetis saja; jangan ubah viewer (GPT D1), Dev metadata (Claude Cloud), deploy (Claude VPS), strategi, engine, risk atau log/dashboard/matriks.

1) Progres 8: gunakan writer/API/receipt mock M5/M15 #140, jangan mengulang integrasinya. Tambahkan export ringkasan bukti P8 sintetis mengikat SHA, timeframe, scope SYNTHETIC_ONLY, receipt status (received/duplicate/expired/invalidated), sticky-stop dan jumlah event ditolak; jangan menyimpan payload market/account. Gunakan keluaran mock yang sudah ada; bila fitur setara tersedia, gunakan delta belum ada. Bukti tidak mengeluarkan izin atau PASS pilot dan harus menolak label non-sintetis/identitas yang tidak cocok. Tes negatif hanya pada delta. Tidak ada konektor broker, order, collector atau timer nyata.
2) Progres 10: #141 sudah membuat R2 resume per fold, R1 M5/M15 ladder, R3 evaluator, dan CI satu JSON. Jangan ulangi. Tambah verifier/manifest handoff lokal untuk output JSON sintetis yang sudah dihasilkan CI: full file SHA-256, evidence digest memakai protocol.digest yang sudah ada, expected Git SHA eksplisit, 11 cell BLOCKED, R4 FINAL_HOLDOUT_LOCKED, source identity, status non-otorisasi. Tidak menjalankan R2 ulang, tidak memodifikasi checkpoint atau preregistrasi; penolakan JSON duplikat, nonfinite, hash beda, SHA beda, klaim READY/historical, R4 tidak terkunci. Manifest tidak mengklaim keaslian/authenticity dari hash sendiri; keluaran hanya SYNTHETIC_INTEGRITY_VERIFIED atau penolakan, bukan qualification. Jika mekanisme setara sudah ada, perluas hanya yang belum.
3) Gunakan laporan sintetis yang sama dari CI #141, tanpa akses data pasar. Hanya tes delta dan regresi terkait; jangan mengubah mandatory check, jangan membuat skip agar hijau. Laporkan diff, commit, CI, batasan di reports/continuation_mock_research.md, draft PR, serahkan ke integrator A. Tidak merge sendiri. Semua gate tetap: pilot NO-GO, 0/16 dan 0/11, tidak ada historical backtest, holdout, collector nyata, eviction produksi atau trading.
```

## Next actions

1. Owner: keputusan K4 terikat SHA yang benar; interaktif VPS-SEC-01 sebelum diagnostik lebih lanjut (atau tetap tanpa aktivitas di host). Tidak ada keputusan K1-R/pembelian baru.
2. CI/review delta PR ini, lalu merge atas persetujuan owner; integrator A satu-satunya penulis log/progres/matriks selama paket paralel, agen membawa bukti pada laporan terpisah dan integrator menyelaraskan pada PR integrasi. Jika ada status baru yang harus masuk PR yang sama, koordinasikan nomor versi dan file bersama integrator sebelum membuka PR.
3. Eksekusi prompt B/C/D sesuai akses masing-masing, tanpa membuka audit baru. K2 tidak berubah; kandidat penerimaan berikutnya membutuhkan keputusan owner terikat SHA baru dan CI.
4. Status operasional tetap Fase 6 14/17; Progres 7 15/22; 8 NO-GO; 9 0/16 VERIFIED; 10 0/11 READY; B7 NOT ESTABLISHED; B8/B13 PIA; L8 150 ms dan 0/30 tetap; B22 formal NOT RUN di Helipod. Tidak ada izin baru.
