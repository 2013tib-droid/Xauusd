# Gate Unlock Sprint A–E · 18 Desember 2026 · kandidat v2.00

**NO-GO.** Basis main `7002e6c17c2f96fdb8816ff57eab06af01176b96` (merge #149). Scope dibatasi ke blocker nyata; tidak ada optimasi ulang, audit umum, fitur baru atau real-data execution. Helipod telah tersedia; 2 shared vCPU, RAM 8 GB, disk 80 GB. S02 gagal (minimum 4 non-burstable), S03 gagal (C: ≥40 GiB dan D: ≥100 GiB bebas sesuai runbook, D: tidak tersedia). Deployment resmi tetap dihentikan.

## A — Integrasi

| PR | Status yang diperiksa | Disposisi |
|---|---|---|
| #148 | merged | Tidak diulang |
| #149 | merged `7002e6c` | Rekonsiliasi metadata Dev exact-key; laporan 32 PASS sintetis; maksimum METADATA_MAPPED_UNVERIFIED |
| #150 | draft, head `7ef15a6c6b96efdb5ae369069de7cde582edcdfb`, 3 workflow sukses, tanpa review formal | Salin report asli §5 utuh; bagian lama merupakan riwayat |
| #151 | draft, head `489d3b68df3261ad8d441420ab41aae54a46d886`, 3 workflow sukses, W-NAT masih berjalan saat diperiksa, tanpa review formal | Salin lima delta; dua blob lama identik dengan main, tidak ada overlap; tambahkan pengujian tulis eksklusif/readback dan no-overwrite pada direktori tmp_path |

Branch konsolidasi `integrator/gate-unlock-ae-20261218`. Lima dari enam file sumber #150/#151 dibawa tanpa perubahan; file tes writer mendapat tambahan uji. Catatan asli #151 menyebut P8_OUTPUT_DIR belum dipakai pada uji lokal 11 tes + 22 subtes, 13 tes verifier (24 total). Uji tambahan belum dieksekusi oleh integrator; CI kandidat dan review delta harus lulus sebelum merge. Jangan gunakan hasil CI head lama sebagai hasil head baru. Tidak ada perubahan workflow, gate, threshold, matriks riset atau rute produksi. Jangan tutup #150/#151 sebelum konsolidasi masuk main dan file/delta terverifikasi; jika terjadi perubahan head, bandingkan ulang. Owner/branch protection mengendalikan merge.

## B — Claude VPS: prompt eksekusi khusus

```
Repo 2013tib-droid/Xauusd. Baca main terbaru, Gate Unlock v2.00,
reports/continuation_helipod/VPS_SEC_01_DIAGNOSTIK_20261218.md §5
(PR #150), DELIVERY_VPS_DEPLOY_20261218.md §12.4; pertahankan K1.
Firewall Domain/Private/Public sudah True/Block pada 20:24 host UTC+8
dan owner reconnect dua kali dengan firewall aktif; VPS-SEC-01 LULUS
untuk scope firewall/RDP, jangan ulang aktivasi. RDP Any dan upaya
logon gagal masih berlanjut (402 lalu 168 pada jendela laporan).
Prioritas: batasi paparan RDP, terutama karena owner ingin akses HP.
1. Verifikasi jalur konsol pemulihan provider bersama owner; pertahankan
firewall aktif, NLA dan TLS. Pilih akses privat/VPN yang sudah ada atau
allowlist IP yang benar-benar dimiliki owner (IP seluler dinamis:
jangan menebak/rentang luas). Siapkan perubahan peraturan dan rollback
ke keadaan firewall aktif sebelumnya, bukan OFF. Tanpa pembelian.
2. STOP sebelum perubahan; minta persetujuan owner untuk metode/aturan,
lockout policy dan rotasi sandi terpisah. Jangan register tugas SYSTEM
agen atau menonaktifkan firewall. Owner lakukan perubahan interaktif
dengan konsol pemulihan dan cadangan; verifikasi reconnect dari jalur
yang diizinkan, koneksi dari jalur nonizin tertolak, ketiga profil
True/Block, tidak ada rule Any yang melewati pembatasan. Jika gagal,
rollback dengan konsol; jangan mengunci owner.
3. Catat agregat 4625 sebelum/sesudah pada jendela setara, retention
dan ringkasan event login yang relevan. Tidak adanya event bukan bukti
tidak ada intrusi. Jika ada login yang tak dikenal, berhenti dan
eskalasi ke owner; jangan masukkan kredensial/OAuth/data ke host
yang integritasnya belum pasti. Rekomendasikan MFA jalur privat,
lockout yang aman terhadap DoS dan rotasi kredensial dari perangkat
tepercaya jika perlu; jangan ubah tanpa persetujuan.
4. Jika owner tidak ada atau konsol tidak tersedia: BLOCKED, siapkan
langkah saja, jangan ulang aktivasi ataupun tes yang sudah lulus.
5. PR laporan bukti tersanitasi saja pada branch claude/gate-unlock-rdp;
jangan sentuh Master Log/progres/matrix. K1 tetap FAIL, B22/L8 NOT RUN
di Helipod. Dilarang Apply, V0–V8, collector, trading, pilot,
historical backtest, holdout, eviction, pembelian.
```

Kriteria selesai RDP: akses owner dan recovery terbukti, publik tak diizinkan tidak dapat mencapai RDP, semua profil tetap aktif, aturan dan event terverifikasi. Tidak membuat gate baru atau mengubah hitungan fase. Batas bukti: report §5, bukan pemeriksaan langsung oleh integrator. CISA advisory AA22-216A p.6: batasi sumber RDP, autentikasi/pengamanan sebelum koneksi, pantau login dan pertimbangkan lockout. https://www.cisa.gov/sites/default/files/publications/aa22-216a-2021-top-malware-strains.pdf

## C — Claude Cloud: prompt eksekusi khusus

```
Repo 2013tib-droid/Xauusd. Baca main terbaru, #149, #141, #122,
reports/continuation_pva01.md, RUNBOOK_PRE_VPS_RESEARCH.md,
XAUUSD_B19_2021_PRICE_EVIDENCE_20261214.md §5–6.
Jangan ulang 32 tes atau membuat program/comparator baru.
PVA-01: siapkan satu permintaan siap kirim ke provider/kustodian
bukan akuisisi; gunakan baseline JSON schema 1 dan worksheet utuh
--request-template yang sudah ada, jangan buat data/hash palsu.
Minta jawaban provider: identitas feed XAUUSD/instrumen/server/revisi,
provenance dan independensi dari XM, hak penggunaan/retensi/
penyimpanan privat dan reviewer, jenis/chunk, exact Dev UTC
[2020-01-01,2023-01-01), jumlah baris dan SHA-256 kanonik per job atau
kalender closure bertanggal; offset sumber dan request dua musim serta
bukti transisi D-TZ. Jangan meminta periode holdout.
Jika hanya metadata yang sudah sah tersedia, rekonsiliasi sesuai #149
dengan scripts.dev_evidence_response; simpan tanpa raw/harga/kredensial.
Maksimum METADATA_MAPPED_UNVERIFIED; reviewer terpisah harus cocokkan
digest, cakupan, hak dan identitas. Jika belum ada dokumen, tetap OPEN.
B19-2021: minta keputusan protokol yang sudah ada di
configs/b19_2021_comparison_protocol.json sebelum melihat feed.
Usulan lama: sisi BID, threshold 1700, waktu ±1 menit, low ±USD5,
range ±15%; ungkapkan bahwa bukti berita sebelumnya sudah diketahui.
Jangan ubah ambang setelah melihat harga. Draf persetujuan bukan
APPROVED; setelah keputusan tertulis owner commit terpisah protokol,
tanpa memperoleh harga. Minta metadata dan izin tertulis provider
independen yang jelas (Dukascopy resmi kandidat, hak platform JForex
belum dibuktikan; jangan scraping atau mirror tanpa lisensi). Jendela
akuisisi maksimum 8 Agu 2021 22:00–9 Agu 00:00 UTC; target
[22:45,23:00), banding [22:15,23:30), BID sama sisi; ask konteks;
tetangga lengkap dan D-02. Buat daftar dokumen yang perlu dipenuhi,
bukan permintaan raw atau akuisisi sekarang. B19-2026 terkunci.
Tidak jalankan banding pada data asli sampai izin/gate runbook terkait
terpenuhi, tidak lakukan historical backtest atau buka holdout.
PR laporan tersanitasi pada claude/gate-unlock-pva-b19, tanpa edit log
atau progres. Bukti hilang dilabel PENDING, bukan dibuat-buat.
```

### Permintaan metadata yang dapat diteruskan owner (tanpa data harga)

Mohon konfirmasi dokumen resmi/tertulis yang menetapkan identitas feed, instrument/server/revision, dasar hak penggunaan, penyimpanan privat, retensi dan pemeriksaan independen, serta asal/provenance. Untuk development 2020–2022 UTC saja, apakah bisa menyediakan manifest cakupan dari sumber independen: jumlah baris dan hash SHA-256 kanonik per jenis/chunk sesuai worksheet, atau kalender penutupan dengan tanggal dan dasar, serta offset sumber/request di musim dingin/panas dan transisi? Untuk B19-2021 mohon konfirmasi apakah cakupan BID/ASK jendela dua jam tersebut ada dan hak penggunaan untuk verifikasi privat memungkinkan (tidak meminta harga saat ini). Tidak meminta akses akun atau raw, tidak meminta holdout. Jawab unknown/tidak tersedia bila bukti tidak ada. Owner/kustodian memegang dokumen privat dan hanya menyerahkan ringkasan tersanitasi setelah pengecekan.

## D — Codex: prompt eksekusi khusus

```
Repo 2013tib-droid/Xauusd. Baca Gate Unlock PR konsolidasi dan #151;
jangan mengulang seluruh regresi/optimasi. Jangan ubah source #150/#151
atau membuat branch log paralel. Review delta nyata #151 termasuk
test_mock_receipt_writer_integration.py: integrator menambah write
eksklusif di tmp_path, readback dan penolakan overwrite per timeframe.
Jalankan targeted writer test sekali pada SHA kandidat dengan
P8_OUTPUT_DIR direktori baru di luar repo; verifikasi M5.json/M15.json
terbaca, tepat schema, SHA HEAD, authorized=false, pilot=NO-GO,
sticky_stop=true, rejected_events=5, scope SYNTHETIC_ONLY, tanpa
harga/order/akun; jangan simpan data asli. Hash file, laporkan versi
Python, SHA, hasil dan batas. Jika gagal, perbaiki penyebab konkret
saja; laporkan kegagalan, jangan rerun sampai hijau tanpa remediasi.
Periksa check wajib uji dan W-NAT pada head kandidat; W-NAT hosted
bukan kelulusan native Helipod. Verifikasi handoff P10 dari JSON Paket C
sintetis yang telah dibuat CI, pakai SHA dan hash dari pengirim tepercaya.
Jangan regenerasi R2 atau historical, jangan ulang uji verifier yang
sudah lulus jika CI kandidat sudah mencakupnya. Hash bukan autentikasi.
Review exact delta; laporkan PASS/HOLD spesifik dengan SHA, tidak
klaim independent jika penulis yang sama. Jika dibutuhkan fix,
koordinasikan integrator dulu untuk branch/PR kecil, jangan sentuh
log/dashboard/matriks. Jangan merge dengan bypass protection; owner
menggabungkan konsolidasi setelah check wajib dan review sah.
```

## E — Owner: keputusan yang betul-betul membuka jalur

| Keputusan | Batas dan konsekuensi |
|---|---|
| RDP akses privat/allowlist | Pilih jalur tanpa pembelian dan konsol recovery; izin persiapan tidak sama dengan izin perubahan. Lockout dan rotasi terpisah. |
| K4 OWN-20261218-K4 | [teks draf](vps_deploy_20261218/ronde5/K4_PERNYATAAN_OWNER.txt); terima engineering saja pada SHA ba16a0ac5a84a590305cd4f7fc723da99b1a867f atau tunda. K2 tetap; tidak re-pin otomatis. Tidak memberi izin run native. |
| K1-R | Helipod sudah ada, pertahankan diagnostik yang sah saja; cari opsi host memenuhi S02/S03 jika owner menghendaki. Jangan beli/upgrade/ubah gate tanpa keputusan tertulis. |
| PVA-01 | Identifikasi provider/kustodian dan bukti hak + mandat metadata-only; izin akuisisi Dev aktual adalah terpisah, menunggu syarat runbook. |
| B19-2021 | Pilih/bekukan toleransi dan sumber sebelum harga; protokol PROPOSED sampai persetujuan owner tertulis; hak feed terpisah. |

## Status dan critical path

Fase 6 **14/17**; Progres 7 **15/22**; Progres 8 **NO-GO**; Progres 9 **0/16 VERIFIED**; Progres 10 **0/11 READY**. VPS-SEC-01 lulus khusus firewall/RDP, bukan bukti host aman atau memenuhi K1. RDP Any masih perlu mitigasi. PVA-01 OPEN, B19-2021 PENDING, B19-2026 tersegel, B7 NOT ESTABLISHED, B8/B13 PIA. B22 diagnostik lulus; formal NOT RUN di Helipod, ≥24 jam + reboot dan batas <0,1 s tetap. L8 resmi NOT RUN di Helipod (laptop terakhir 3/30 gagal; 0/30 dan 150 ms tetap). K4 belum berlaku tanpa penerimaan owner. Urutan P8: mitigasi RDP → K1 host qualified → K2/K4 + izin terkait → V0–V8/B22/L8 sesuai runbook → B8/B13/preflight/koneksi DEMO dan izin pilot terpisah. P9: bukti hak + metadata independen + B19 protocol/rights → reviewer dan gate runbook → izin Dev terpisah. Software sintetis dapat selesai tanpa host qualified, tidak membuka gate operasi. Tidak ada aktivitas real-data, trading, pilot, collector nyata, historical backtest, holdout, eviction produksi atau pembelian pada integrator.
