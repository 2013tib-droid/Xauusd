# Gate Unlock Paket B · Pembatasan RDP Helipod · 18 Des 2026

Sumber: prompt §B `reports/DELIVERY_GATE_UNLOCK_AE_20261218.md` (PR #152, draft) dan
`reports/continuation_helipod/VPS_SEC_01_DIAGNOSTIK_20261218.md` §5 (PR #150). Basis main `7002e6c`.
Pelaksana: sesi Claude VPS. Waktu = waktu host (UTC+8), diperiksa 21:04–21:08. Laporan ini bukan penerimaan manusia.

**Status: BLOCKED pada persetujuan owner (langkah 2 prompt §B).** Persiapan selesai; **tidak ada konfigurasi yang
diubah**. Firewall, aturan RDP, NLA/TLS, kebijakan akun, sandi, tugas terjadwal, dan pengaturan cloud tidak disentuh.
Aktivasi firewall dan tes reconnect yang sudah lulus (§5 PR #150) **tidak diulang**. Bukti hanya agregat, tanpa IP,
SID, ID instans, atau nama akun penyerang.

## 1. Keadaan saat ini (read-only)

| Butir | Temuan |
|---|---|
| Profil firewall | Domain/Private/Public **True/Block**, LogBlocked=True. VPS-SEC-01 tetap terpenuhi |
| RDP | NLA=1, SecurityLayer=2 (TLS), port 3389 |
| Aturan RDP bawaan (UserMode TCP/UDP, Shadow TCP) | Enabled, Allow, profil Any, **RemoteAddress Any** |
| Aturan allow lain yang efektif di Public dan dapat mencakup TCP 3389 dari Any | **0** |
| Tugas `\QuantLab\*` | tidak ada (dead-man sudah dibatalkan owner) |
| Platform | **Tencent Cloud Lighthouse** (metadata host), NIC privat di belakang NAT, profil jaringan Public |
| Jalur privat/VPN di host | **tidak ada** (tanpa Tailscale/WireGuard/ZeroTier/OpenVPN; RemoteAccess Disabled) |
| Kebijakan lockout | **Lockout threshold: Never**; panjang sandi minimum 0 |
| `rollback.ps1` lama (20:12) | **mematikan firewall** (`set allprofiles state off`) dan meng-import `.wfw` yang diambil saat OFF. **Jangan dipakai** untuk rollback pembatasan RDP |

## 2. Bukti keamanan (jendela 60 menit, 20:08–21:08)

| Ukuran | Nilai |
|---|---|
| 4625 per 10 menit | 20:20 406 · 20:30 402 · 20:40 372 · 20:50 376 · 21:00 308 (20:10 sebagian, 50, karena log mulai 20:18) |
| 4625 total / sumber berbeda / dari sumber owner | 1.914 / 3 / **0** |
| Tipe | semuanya tipe 3 NTLM; `0xc0000064` (akun tidak ada) 1.162; `0xc000006a` (sandi salah, akun admin bawaan) **752** |
| 4624 jarak jauh (tipe 3/10) | 3, **semuanya dari sumber owner**; dari sumber lain 0 |
| RCM 1149 (autentikasi jaringan RDP) | 3 dari sumber owner, sumber lain 0 (sejak 20:14 ada 4 total, semua dari sumber owner) |
| pfirewall DROP ke 3389 | 0, sesuai harapan karena RDP masih Any |
| Koneksi 3389 Established saat diperiksa | 1 dari owner, 2 dari satu sumber brute-force (handshake NLA) |
| Retensi | Security 20 MB circular, tertua **20:18**, hanya sekitar 50 menit. RCM 1 MB, tertua 20:16 |

Laju brute-force sebanding dengan §5 PR #150 (402 untuk 20:10–20:19). Firewall menutup SMB/RPC, tetapi tidak
menghentikan tebakan sandi lewat RDP/NLA. Tidak ada login sukses dari sumber yang tidak dikenal **dalam jendela retensi**.
Karena retensi Security log kurang dari 1 jam, hal ini **bukan bukti tidak ada intrusi** sejak host terbuka. Tidak ada
alasan untuk eskalasi, dan juga tidak ada dasar untuk menyatakan host bersih.

## 3. Opsi pembatasan (owner memilih, tanpa pembelian)

| Opsi | Akses HP | Catatan |
|---|---|---|
| **A. Allowlist di firewall Lighthouse (konsol cloud) + Windows firewall** untuk IP owner /32 | lewat Wi-Fi yang IP-nya diizinkan. Di data seluler (IP dinamis/CGNAT), tambah /32 HP sementara lewat aplikasi atau konsol Tencent Cloud, lalu hapus | Paket tercepat. Lalu lintas tak diizinkan dibuang sebelum ke host (cloud). Windows scope menjadi lapisan kedua. Jangan menebak rentang operator |
| A'. Hanya Windows firewall (skrip di bawah) | sama dengan A, tetapi IP HP harus ditambahkan dari dalam host | Bila konsol cloud tidak dipakai |
| B. Jalur privat WireGuard (host sebagai server, HP sebagai klien) | dari mana saja, IP dinamis tidak masalah | Butuh instalasi perangkat lunak dan kunci di host yang integritasnya belum pasti. Hanya UDP satu port yang terbuka publik. Keputusan terpisah |
| C. Tailscale/ZeroTier | dari mana saja | Butuh login/OAuth akun di host. **Tidak direkomendasikan** sebelum integritas host jelas (prompt §B langkah 3) |

Rekomendasi agen: **A sekarang** (perubahan kecil dan mudah dibalik), lalu B dipertimbangkan bila akses seluler sering.
Lockout akun dan rotasi sandi adalah **keputusan terpisah**:
- Usulan lockout: threshold 10, jendela 15 menit, durasi 15 menit. Efek DoS terhadap admin bawaan berkurang setelah
  allowlist aktif, karena penyerang tidak lagi mencapai NLA. Terapkan **setelah** allowlist, bukan sebelumnya.
- Rotasi sandi Administrator dilakukan dari perangkat tepercaya (752 tebakan per jam tanpa lockout sejak host terbuka).
- Pertimbangkan memperbesar Security log (misalnya 256 MB) agar bukti sebelum/sesudah dapat bertahan lebih dari 1 jam.

## 4. Jalur pemulihan dan rollback (firewall tetap ON)

1. **Konsol pemulihan:** login VNC/OrcaTerm Lighthouse di konsol Tencent Cloud. Jalur ini tidak melewati firewall
   host atau cloud. Owner **harus membukanya dan login sekali sebelum** perubahan, juga dari HP bila ingin
   memulihkan dari HP. Belum diverifikasi oleh agen karena agen tidak punya akses konsol cloud.
2. Rollback Windows: `C:\QuantLab\tools\Pulihkan-Rdp.ps1 -Cadangan <rdp-aturan-sebelum-*.json>` atau `-KeAny`.
   Skrip ini hanya mengembalikan RemoteAddress aturan RDP, tidak menyentuh status profil, dan tidak meng-import `.wfw` lama.
3. Rollback cloud (opsi A): kembalikan sumber aturan 3389 di firewall Lighthouse ke nilai semula yang dicatat owner sebelum mengubah.
4. Tidak ada tugas SYSTEM atau dead-man yang didaftarkan. Pengaman lock-out ada di skrip (§5).

## 5. Skrip yang disiapkan (tidak dijalankan dengan `-Terapkan`)

Salinan ada di `reports/gate_unlock_rdp/`, dan file aktif di `C:\QuantLab\tools\`.

| File | SHA-256 | Fungsi |
|---|---|---|
| `Batasi-Rdp.ps1` | `c05af1e33ab2f10db56e82a59aabdf52aa0433d94efd2f03c93e2a5e683ba837` | Default simulasi. `-Terapkan` mencadangkan aturan (JSON + `.wfw` saat firewall ON), lalu mengatur RemoteAddress ketiga aturan RDP |
| `Pulihkan-Rdp.ps1` | `17798dbf2f4e6fcae5189fb83aefe5e29476b6d2296646853bbce0bdd297afc5` | Rollback dengan firewall tetap ON |
| `Verifikasi-Rdp.ps1` | `976341c5f6b8472c0fc3e5c5ac41e2a9977da7c198f78ef534286f9ee17dba76` | Verifikasi read-only, keluaran tersanitasi (dipakai untuk §1–2) |

Uji simulasi (tanpa perubahan; aturan tetap `Any` sesudahnya):

| Kasus | Hasil |
|---|---|
| IP owner | rencana ditampilkan, "SIMULASI: tidak ada perubahan" |
| IP lain (bukan sesi owner) | **DITOLAK**, pengaman lock-out |
| `/16` | **DITOLAK**, prefix terlalu luas (minimal /29 IPv4, /64 IPv6) |
| `0.0.0.0/0` | **DITOLAK** |
| Pulihkan tanpa argumen | **DITOLAK** |

Perbaikan selama persiapan: versi pertama pengaman mewajibkan semua koneksi Established ke 3389 cocok dengan daftar
izin, dan menolak IP owner karena koneksi NLA penyerang juga Established. Versi akhir mensyaratkan sumber 1149 terakhir
dan minimal satu koneksi aktif berasal dari daftar izin.

## 6. Prosedur setelah owner menyetujui (owner yang menjalankan, interaktif)

1. Buka konsol VNC Lighthouse dan login, lalu biarkan terbuka. Catat aturan firewall Lighthouse saat ini.
2. Opsi A: di firewall Lighthouse, ubah sumber TCP/UDP 3389 dari `0.0.0.0/0` ke IP owner /32. Kemudian, di sesi RDP,
   jalankan `Batasi-Rdp.ps1 -IzinkanAlamat <IP owner>` (simulasi), lalu ulangi dengan `-Terapkan`.
3. Putus lalu sambung ulang dalam 1–5 menit dari jalur yang diizinkan. Hasil yang diharapkan: berhasil (1149 dan 25 baru).
4. Uji penolakan: dari HP dengan data seluler (bukan Wi-Fi yang diizinkan), RDP harus **gagal**. Setelah itu tambahkan
   /32 HP sementara bila ingin akses seluler, lalu uji lagi.
5. `Verifikasi-Rdp.ps1 -IzinkanAlamat <...> -Menit 60` pada jendela setara. Kriteria: ketiga profil True/Block, aturan RDP
   "alamat terbatas", aturan lain 0, 4625 dari sumber non-izin turun mendekati 0 (opsi A memblokir di cloud; opsi A'
   tampak sebagai DROP 3389 di pfirewall.log), dan 4624/1149 LAINNYA = 0.
6. Gagal atau terkunci: lakukan rollback lewat konsol VNC (§4). Jangan mematikan firewall.

## 7. Batas

Tidak ada perubahan konfigurasi, reboot, instalasi, login cloud atau OAuth oleh agen. Konsol pemulihan dan penolakan
akses publik belum diverifikasi, karena keduanya menunggu owner. K1 tetap GAGAL (S02/S03), K2 `ba16a0a`, B22 formal NOT
RUN, L8 NOT RUN di Helipod. Tidak ada Apply, V0–V8, collector, trading, pilot, historical backtest, holdout, eviction,
atau pembelian. Master Log, progres, dan matriks tidak disentuh. Laporan ini tidak memberi izin apa pun.
