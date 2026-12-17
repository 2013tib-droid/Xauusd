# Paket E — Native Laptop Migration Readiness · serah ke koordinator #130

Tanggal: 17 Desember 2026. Branch `sprint/20261217-e-laptop`.
Basis: `origin/main` `ea753ea` (merge #130), yang memuat baseline koordinasi `4bf945b` dan #125–#130.
Pelaksana: sesi Claude Code di **cloud (Linux)**. Tidak ada laptop owner yang terhubung ke sesi ini
(daftar folder komputer kosong), jadi sesi ini tidak bisa membaca berkas atau jam Windows di laptop.

Laporan ini hanya berisi dokumen. Tidak ada perubahan kode, gate, pin, konfigurasi, Master Log,
`web/progres.html` atau matriks blocker. Pencatatan diserahkan ke koordinator #130.

## 1. Ringkasan

- **Paket E sudah dijalankan native di laptop owner** pada draft PR
  [#131](https://github.com/2013tib-droid/Xauusd/pull/131) (`sprint/pre-vps-e-migration`, head `433c29b`,
  bukti penulis `d297846`). Ketujuh butir tugas tercakup di sana: inventaris, klasifikasi M/B/J/K/T, manifest
  lokal SHA-256, prosedur migrasi, grant OAuth baru, pembacaan jam dan checklist.
- Sesi cloud **tidak mengulang** inventaris laptop, manifest lokal atau pembacaan jam. Mengulangnya dari cloud
  hanya menghasilkan angka karangan. Yang dikerjakan di sini adalah **verifikasi silang dari repo** terhadap
  klaim #131 yang bisa diperiksa tanpa laptop (§3).
- Hasil: klaim #131 yang bisa diperiksa dari repo **cocok**. MIG-E-01 (lock VPS tanpa
  `requirements-low-storage-backup.txt`) **terkonfirmasi**. Ada satu catatan baru tentang hash lock (CLD-E-01) dan
  satu catatan koordinasi log (CLD-E-03).
- **Tidak ada blocker yang tertutup.** Fase 6 tetap 13/17, data 0/16 VERIFIED, riset 0/11 READY, B22 FAIL,
  B7 NOT ESTABLISHED, NO-GO.
- Verifikasi ini dikerjakan oleh sesi yang berbeda dari pelaksana #131, tetapi masih agen Claude. Hasilnya
  **bukan** review independen IQA dan bukan bukti native.

## 2. Sumber yang dibaca

| Sumber | Yang diambil |
|---|---|
| Pre-VPS A–D: #122, #121, #124, #123 (semua merged) | pipeline `ekspor-dev` dengan batas holdout, `deployment/vps/` (runbook, OAUTH_RESTORE, checklist V0–V8, lock, skrip manifest), riset C, rekonsiliasi D v1.82 |
| [Native 15 Des](native_delivery_20261215/README.md) (v1.79) | Drive lane A/B/C PASS (tidak diulang), L8 FAIL (tidak diulang), B22 FAIL, CLK-BOOT-01, WIN-PIN-01 |
| Koordinasi #130 (v1.83) | E menunggu perangkat owner, A satu-satunya penulis log selama sprint E–J |
| Draft #131 (head `433c29b`) | laporan native E 17 Des: README, PROSEDUR_MIGRASI, OAUTH_GRANT_VPS, CHECKLIST_PEMINDAHAN, `bukti/` |

## 3. Status tujuh butir

| # | Butir | Dikerjakan native di #131 | Verifikasi cloud di sesi ini |
|---|---|---|---|
| 1 | Inventaris data, konfigurasi, bukti, dependensi, storage | README §3: jejak ±10,7 GiB, bebas 159,6 GB, 10 venv, 2 instalasi MT5, tanpa konfigurasi collector | **Tidak bisa diverifikasi** (butuh laptop). Angka kebutuhan VPS cocok dengan `vps.config.example.psd1` (4 vCPU, 7,5 GiB, C: ≥ 40, D: ≥ 100 GiB) |
| 2 | Pisahkan yang dipindah dan tidak | README §4: kelas M/B/J/K/T. Rahasia, data akun, `bases` MT5 dan `data/*.csv` tidak dipindah | Klasifikasi konsisten dengan OAUTH_RESTORE dan batas holdout #122. Pola pengecualian `New-QuantLabManifest.ps1` (`*.dpapi`, `client*.json`, `token*.json`, `.env`) cocok dengan yang dikutip |
| 3 | Manifest SHA-256 artefak yang diizinkan | 280 + 1 entri (`9ad2f9d4…`, `c4bfbfc8…`), verifikasi read-only exit 0. Manifest penuh tetap di laptop | Manifest lokal **tidak bisa diverifikasi** dari cloud. `bukti/SHA256SUMS.txt` di #131: **3/3 cocok**. Opsi `-AllowExtra`, `-ExpectedManifestSha256`, kode keluar 0/1/2 dan offset `Substring(66)` (64 hex + 2 spasi) cocok dengan `Test-QuantLabManifest.ps1` |
| 4 | Prosedur migrasi MT5, Python, collector, Drive | PROSEDUR_MIGRASI §1–5 | Kunci config yang dirujuk (`Candidate.Sha`, `Paths.Data`, `Collector.Enabled=$false`, `Collector.Environment='DEMO LIVE'`, `Time.ApplyBootTuning=$false`, Python `0eb85c2d…`) **ada dan cocok** di template |
| 5 | OAuth grant baru di VPS tanpa menyalin token | OAUTH_GRANT_VPS §0–6: klien (a)/(b)/(c), folder privat ACL, verifikasi V0c | Token keluaran dan kode keluar cocok dengan `drive_diagnostic.py`: `AUTHORIZATION_REQUIRED_OR_REFUSED` = 2, `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` = 4, `CREDENTIAL_PROTECTION_REFUSED` = 2, `authorize` menolak tanpa TTY. `scripts/check_secrets_tracked.py` ada |
| 6 | Status jam Windows, read-only | README §6: lompatan beku +117.996 s, sinkron ±4 menit, offset 0,15–0,74 s, **B22 FAIL** | **Tidak bisa diverifikasi** (butuh laptop). Hash berkas bukti jam cocok (butir 3) |
| 7 | Checklist migrasi dan laporan delivery | CHECKLIST_PEMINDAHAN dan README | Laporan ini adalah serah ke #130 |

## 4. Temuan verifikasi cloud

| ID | Tingkat | Isi |
|---|---|---|
| **MIG-E-01** (dari #131) | MEDIUM, **terkonfirmasi** | `deployment/vps/pins/requirements-vps-win-py312.lock.txt` di `ea753ea` memuat 43 paket dengan `cryptography==51.0.1` dan tanpa `PyNaCl`. `requirements-low-storage-backup.txt` mematok `cryptography==50.0.0` dan `PyNaCl==1.6.2`. `scripts/low_storage/backup.py:62` mengimpor `nacl.bindings`. `test_lock_python_terpatok_dan_ber_hash` hanya memeriksa data, realtime dan drive-oauth. Lock tidak berubah sejak `4bf945b` (commit terakhir `a860c6d`). Lock harus dibuat ulang di repo dan direview sebelum S13 |
| CLD-E-01 | INFO | `bukti/dependensi_laptop_vs_lock_vps.txt` mencatat `sha256 L = 218b2cee…`. Itu hash salinan kerja **CRLF** di laptop (`core.autocrlf=true`, WIN-PIN-01). Hash blob Git (LF) adalah `24f1c4251262062fd524a89af6aee047d8fa53848302714ce18e649d1b77a8af`. Di VPS dengan `core.autocrlf=false` (S12), lock yang benar memiliki hash LF. Sebutkan line ending setiap kali hash lock dibandingkan |
| CLD-E-02 | INFO | `pytest deployment/vps/tests` di Linux: 5 lulus, 67 dilewati karena `pwsh` tidak tersedia. Ini bukan bukti Windows. Tes PowerShell bergantung pada CI Windows atau laptop |
| CLD-E-03 | LOW, koordinasi | #131 menulis ulang header v1.83 di Master Log, `web/progres.html` dan matriks blocker. Ia tidak menambahkan versi baru, padahal deskripsi PR-nya menyebut pencatatan diserahkan ke Paket D. Karena #130 sudah merged di v1.83, koordinator perlu memutuskan: #131 dikurangi menjadi laporan saja, atau entri log-nya dinaikkan ke versi berikutnya. Nomor versi harus dicek terhadap PR terbuka |
| CLD-E-04 | INFO | Pemindai `scripts/check_secrets_tracked.py` pada head #131: `SECRET_TRACKED_OK`. Pencarian pola (email, `C:\Users\<nama>`, `ya29.`, `GOCSPX`, `client_secret`, `refresh_token`, nomor 7–10 digit) di berkas baru #131 tidak menemukan kredensial atau nomor akun. Satu-satunya angka panjang adalah *reference id* NTP publik di bukti jam |

## 5. Checklist migrasi (ringkas, mengacu ke #131)

Checklist lengkap ada di `reports/pre_vps_e_migration_20261217/CHECKLIST_PEMINDAHAN.md` pada #131. Gate yang
harus dipenuhi sebelum prosedur itu dipakai:

- [ ] Review independen atas laporan dan prosedur #131 (penulis sama dengan pelaksana inventaris).
- [ ] MIG-E-01 diremediasi: lock dibuat ulang dengan `requirements-low-storage-backup.txt`, tes lock diperluas,
      lalu direview, **sebelum S13**. Tidak boleh ada `pip install` manual di VPS.
- [ ] Keputusan owner #131 §8: mandat transfer kelas M, status 25 berkas kelas K, sumber klien OAuth (a/b/c),
      grant laptop, instalasi MT5/EA lama.
- [ ] Keputusan sewa VPS (#118 §12). Tidak ada izin pembelian di paket ini.
- [ ] Laptop: transfer atau manifest baru hanya sesudah `w32tm` menunjukkan sinkron sesudah menyala (CLK-BOOT-01).
- [ ] VPS: bangun ulang dari SHA terpatok. Tidak ada `state.dpapi`, `client.oauth.json`, login MT5, `accounts.dat`,
      `bases` MT5 atau `data/*.csv` yang disalin (V0c).
- [ ] V5 adalah uji VPS-native dengan grant dan folder baru per lane, dan butuh izin per lane. V5 bukan pengulangan
      lane A/B/C laptop.
- [ ] Transfer bukti laptop bukan V6/B7.

## 6. Serah ke koordinator #130

Koordinator dapat mencatat:

- Paket E: eksekusi native ada di draft #131 (`433c29b`). Draft PR ini hanya verifikasi silang dari cloud, tanpa
  bukti native baru.
- Klaim #131 yang dapat diperiksa dari repo cocok. MIG-E-01 terkonfirmasi. Catatan baru: CLD-E-01 (hash lock
  CRLF vs LF) dan CLD-E-03 (versi log #131).
- Belum terverifikasi dari luar laptop: inventaris, manifest lokal 280 + 1 entri, pembacaan jam 17 Des.
- Tidak ada blocker tertutup: 13/17, 0/16, 0/11, B22 FAIL, B7 NOT ESTABLISHED, NO-GO.
- Saran: tangani #131 sebagai sumber utama Paket E. PR ini bisa ditutup tanpa merge bila koordinator
  memasukkan §4 ke review #131.

## 7. Yang tidak dilakukan

L8, Drive lane A/B/C, perintah `drive_diagnostic` apa pun, MT5, collector, backtest, pilot, trading, akses
holdout, ekspor atau pembacaan data pasar asli, transfer atau upload, perubahan pengaturan keamanan, perubahan jam
(`w32tm /resync`/`/config`), perubahan config/lock/pin/gate, dan penulisan Master Log.

## 8. Reproduksi verifikasi (cloud, read-only)

```bash
git fetch origin main sprint/pre-vps-e-migration
L=deployment/vps/pins/requirements-vps-win-py312.lock.txt
sha256sum "$L"                                  # 24f1c425… (LF)
sed 's/$/\r/' "$L" | sha256sum                  # 218b2cee… (CRLF, sama dengan bukti #131)
grep -iE '^(cryptography|pynacl)==' "$L"        # cryptography==51.0.1, tanpa PyNaCl
cat requirements-low-storage-backup.txt         # cryptography==50.0.0, PyNaCl==1.6.2
python3 -m pytest deployment/vps/tests -q       # 5 passed, 67 skipped (tanpa pwsh)
```
