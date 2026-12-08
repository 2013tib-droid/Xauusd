# Tindakan pemilik — hasil QA konsolidasi 7 Desember 2026

Catatan v1.17. Gunakan [laporan remediasi](XAUUSD_RELEASE_REMEDIATION_IMPLEMENTATION.md) dan [matriks blocker terkini](XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) untuk status PR, CI, dan kandidat terbaru. Daftar di bawah tetap menjadi catatan QA v1.16.

Daftar ini hanya berisi hal yang **hanya bisa kamu lakukan**: hal yang butuh Windows, MT5, akun Google, atau hak
admin GitHub. Urutannya disusun menurut jalur terpendek menuju backtest historis pertama yang kredibel. Jangan
kirim token, isi `client.oauth.json`, SID, ID Drive, jurnal, atau email akun ke GitHub, ChatGPT, Claude, atau Codex.

## A. GitHub (admin) — bisa dikerjakan sekarang, ±15 menit

**O-G1. Pasang branch protection di `main`.**
1. Buka GitHub → repo `Xauusd` → **Settings → Branches → Add branch ruleset** (atau *Add classic branch
   protection rule*).
2. Target: `main`. Centang:
   - **Require a pull request before merging**;
   - **Require status checks to pass**, lalu pilih check bernama **`uji`** (job dari workflow
     "Situs & Uji" di `pages.yml`);
   - **Block force pushes**.
3. Simpan.
4. **Jangan** dulu menjadikan `Main INT-CAL provenance` required check. Check itu baru ada setelah O-G3, dan harus
   pernah jalan hijau sekali dulu.
5. Cek hasilnya: buka `https://github.com/2013tib-droid/Xauusd/settings/rules`. Ruleset harus berstatus *Active*.

**O-G2. Tutup PR draft #13.** Perubahan workflow-nya identik dengan cabang bootstrap. Kalau PR ini di-merge
sekarang, log master (−212 baris) dan halaman progres justru mundur. PR #14 ditutup sesudah O-G3 selesai.

**O-G3. Buka PR dari `codex/targeted-workflow-bootstrap-v112` ke `main`.**
1. Tunggu check `uji` dan `Main INT-CAL provenance` jalan di PR itu.
2. Kalau keduanya hijau dan kamu setuju, merge.
3. Setelah itu tambahkan `Main INT-CAL provenance` sebagai required check di ruleset O-G1.

**O-G4. PR #11 (INT-CAL).** Secara engineering siap: trial merge bersih dan provenance terverifikasi terhadap
`main` sekarang. Keputusan merge sepenuhnya milikmu. Merge **sesudah** O-G1 dan O-G3. Klik *Update branch* dulu
supaya check jalan ulang di atas `main` terbaru.

**O-G5. Publikasikan dashboard progres.** Halaman live masih menampilkan log v1.4. Cabang QA
`claude/xauusd-qa-release-readiness-3emfij` hanya berisi dokumen. Buat PR dari cabang itu ke `main`, lalu merge.
Pages akan otomatis memperbarui `progres.html`.

## B. Google Drive OAuth — boleh mulai, ±1–2 jam, di laptop Windows

Engineering kandidat `81fde6ff7127bb13fc64e1e1db4a994ae5b09e01` lolos QA independen dengan catatan. Ikuti
`reports/XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md` di cabang `codex/phase-02b-google-drive-oauth`.

Saat runbook meminta SHA, masukkan **`81fde6ff7127bb13fc64e1e1db4a994ae5b09e01`**. Hanya bagian laporan yang
berbeda di `30ef676`. Kode di kedua SHA sama, jadi pakai SHA engineering.

**O-D1. Siapkan Python dan folder privat** (runbook bagian 1). Harapkan `OFFLINE_PREFLIGHT_OK`.

**O-D2. Konfigurasi Google satu kali** (runbook bagian 2):
- Buat klien **Desktop app**, aktifkan Drive API v3, dan pilih hanya lingkup `drive.file`.
- Jika memakai mode *Testing*, refresh token kedaluwarsa sekitar 7 hari. Itu wajar, bukan bug.

**O-D3. Otorisasi dan pemeriksaan baca saja** (runbook bagian 3):
- Jalankan `authorize`, lalu `inspect`.
- Harapkan `AUTHORIZATION_BOUND` dan `READ_ONLY_OK … folder=pending`.

**O-D4. Folder dan transfer sintetis** (runbook bagian 4). Masing-masing butuh persetujuanmu sendiri:
- `provision --approve CREATE_PRIVATE_ROOT`;
- lalu jalur interupsi: `interrupt --approve INTERRUPT_SYNTHETIC` → `resume --approve RESUME_SYNTHETIC`.
- Harapkan `SYNTHETIC_SHA256_VERIFIED`.
- Di Drive, cek **Share → General access → Restricted**.

**O-D5. Uji penyegaran lintas restart:**
1. Tutup terminal.
2. Keesokan harinya jalankan `refresh` lalu `reconcile`.
3. Harapkan `REFRESH_VERIFIED` dan `READ_ONLY_RECONCILED`.

**O-D6. Laporkan hasil** ke peninjau hanya dalam bentuk kode keluaran (mis. `SYNTHETIC_SHA256_VERIFIED`), versi
Windows/Python, dan tanggal. Jangan sertakan ID, email, atau isi folder privat.

Kalau muncul `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` (kode keluar 4), endpoint token sedang gangguan sesaat. Grant
tersimpan tidak berubah. Jangan otorisasi ulang; ulangi setelah koneksi stabil (OA-IQA-02, runbook OAuth §5). Versi
sebelum perubahan ini menampilkan gangguan yang sama sebagai `AUTHORIZATION_REQUIRED_OR_REFUSED`. Pada versi itu,
coba lagi sekali sebelum memutuskan otorisasi ulang.

## C. Data historis — butuh keputusanmu

**O-H1. Hak data.** Pastikan syarat XM (MT5) atau Dukascopy mengizinkan ekspor riwayat tick untuk riset pribadi.
Catat jawabannya, cukup "boleh/tidak" beserta sumbernya. Tanpa ini, kualifikasi provider tetap BLOCKED.

**O-H2. Izin tertulis pilot terbatas.** Kalau O-H1 "boleh", berikan izin tertulis untuk **satu jendela pilot
pendek**, misalnya satu bulan, lewat mode HDR2 bounded. Sebutkan rentang tanggal dan batas penyimpanan:
cadangan 20 GB di Windows dan 50 GB di Drive. Akuisisi penuh 2020–2026 butuh izin terpisah sesudah pilot
dikualifikasi.

**O-H3. Kalender berita.** Setujui satu sumber kalender historis yang diusulkan Codex (C5). Tanpa kalender
terverifikasi, aturan blackout §7 tidak bisa diuji secara historis.

## D. Riset modal kecil — fakta yang perlu kamu ketahui sekarang

Dengan modal **USD 100** dan lot minimum **0,01**, risiko yang direncanakan hanya bisa dipenuhi kalau jarak SL
sangat kecil:

| Risiko | Jarak SL maksimum |
|---|---|
| 0,5% | $0,20/oz |
| 1% | $0,70/oz |
| 2% | $1,70/oz |
| 3% | $2,70/oz |
| 5% | $4,70/oz |
| 7% | $6,70/oz |

Setup dengan SL lebih lebar dilewati, tidak dipaksa masuk. Akibatnya skenario 0,5–2% kemungkinan besar hampir
tidak menghasilkan transaksi, dan skenario yang paling sering bisa "jalan" justru 5–7% yang hanya untuk riset.

Ini aturan TRADING_PLAN §3.2. Faktanya disampaikan apa adanya, bukan masalah kode.

**O-R1.** Cek apakah broker menyediakan kontrak lebih kecil, misalnya akun cent atau lot 0,001 untuk GOLD.
Jawabannya mengubah desain riset. Jangan berasumsi tersedia.

## E. Realtime / collector — belum perlu sekarang

DC-IQA-01 menunggu pengukuran timing di Windows/MT5 milikmu (runbook native delta, 80 pasangan uji). Ini jalur
terpisah dari backtest historis. Tunda sampai jalur historis berjalan, kecuali kamu memang ingin pilot diagnostik
lebih dulu. Pilot itu butuh izin tertulis tersendiri.

## Yang tidak boleh

- Tidak ada trading live atau demo berbasis sinyal sistem ini.
- Tidak ada penghapusan data sumber selama backup independen belum terbukti (`BACKUP_NOT_ESTABLISHED`).
- Urutan TRADING_PLAN §8 tetap berlaku: backtest → demo → live 0,25% → risiko penuh.
