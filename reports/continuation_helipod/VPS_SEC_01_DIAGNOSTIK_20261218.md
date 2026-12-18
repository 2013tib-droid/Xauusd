# Paket B · VPS-SEC-01 diagnostik read-only Helipod · 18 Des 2026

Sumber: prompt §B di `reports/DELIVERY_CONTINUATION_ABCD_20261218.md` (PR #148). Basis main `ebd7429`.
Waktu yang dicantumkan adalah waktu host (UTC+8), diperiksa pukul 19:50. Pelaksana adalah sesi Claude VPS.
Laporan ini bukan penerimaan dari manusia.

**Batas:** semua pemeriksaan bersifat read-only. Firewall, RDP, NLA, tugas terjadwal, kebijakan akun, NTP dan patch
tidak diubah. Host tidak di-reboot. Tidak ada benchmark, S02/S03, tes 145/93, Apply/S13, B22 formal, V0–V8, L8,
MT5/collector, OAuth/Drive, data atau trading. Tidak ada yang dibeli. Bukti hanya berupa hitungan agregat, tanpa IP,
SID, nama akun penyerang atau kredensial.

## 1. Status saat ini

| Butir | Temuan | Arti |
|---|---|---|
| Host | Windows Server 2022, 2 vCPU logis, RAM 8 GB, boot 11:06 | Helipod, sama dengan ronde 4–5 |
| Profil firewall | Domain/Private/Public **Enabled=False** (default inbound Block, belum berlaku) | **VPS-SEC-01 tetap TERBUKA** |
| RDP | fDenyTSConnections=0, port 3389, **NLA=1**, SecurityLayer=2 (TLS), MinEncryptionLevel=2 | NLA aktif |
| Aturan RDP bawaan | User Mode TCP/UDP 3389 + Shadow: Enabled, Allow, profil Any, remote Any | prasyarat skrip terpenuhi |
| Aturan inbound Block aktif | 0. Tidak ada kebijakan firewall GPO (RSOP kosong) | tidak ada yang menimpa allow RDP |
| Profil jaringan | Public | tercakup aturan RDP (profil Any) |
| Tugas `\QuantLab\FirewallDeadman` | masih terdaftar, sekali jalan (13:40:08) dan **sudah berjalan** (13:40:40, hasil 0), tidak ada jadwal berikutnya | sisa yang tidak berbahaya; skrip memakai `Register -Force` sehingga tidak menghalangi |

## 2. Rekonstruksi dua percobaan aktivasi (event 2003, LSM, pfirewall.log)

| Waktu | Kejadian |
|---|---|
| 12:19:48 | **Percobaan 1**: firewall ON (akun admin via WMI) |
| 12:38:23 | sesi RDP terputus (24) |
| 12:39:47 | firewall OFF oleh SYSTEM/netsh (dead-man 20 menit). Tidak ada reconnect saat firewall aktif |
| 13:03–13:07 | reconnect saat firewall OFF |
| 13:10:09 | **Percobaan 2**: `Aktifkan-Firewall.ps1 -Menit 30` |
| 13:23:20 | sesi RDP terputus (24) |
| 13:39:15 | pemantau: `TIDAK TERVERIFIKASI` karena tidak ada koneksi RDP baru |
| 13:40:08 | dead-man mematikan firewall |
| 15:02:45 | reconnect berikutnya (25), hampir 1,5 jam sesudah firewall OFF |

**Drop log percobaan 2 (13:10–13:40):** logging blokir berfungsi (±500 drop per 10 menit tercatat, terutama ICMP dan UDP
port tinggi), tetapi **0 drop TCP 3389** dan juga **0 drop TCP 445**.

**Kesimpulan:** percobaan 2 **tidak konklusif**, bukan gagal karena blokir. Tidak ada event reconnect (21/25) dalam jendela
dan tidak ada SYN RDP yang ditolak firewall. Penyebab yang paling mungkin: owner tidak menyambung ulang sebelum
dead-man berjalan. Kemungkinan kegagalan di sisi klien atau jaringan owner tidak dapat disingkirkan. Prasyarat §12.4
langkah 5 (memeriksa aturan RDP bawaan sebelum mengulang) **sudah terpenuhi** oleh §1.

Pengamatan sampingan: saat percobaan 1, ketika sesi owner masih aktif, ada 2.924 drop UDP 3389 inbound. Pada
percobaan 2 tidak ada. Klien RDP lazim kembali ke TCP, jadi ini tidak menjelaskan percobaan 2. Dicatat, bukan
disimpulkan.

Event RCM 1149/261 dan Security untuk 12:00–14:00 **tidak lagi tersedia** karena log bergulir (RCM paling tua 19:18,
Security 18:51). Hitungan 4625 = 0 untuk jendela tersebut **tidak bermakna**.

## 3. Temuan baru: brute-force aktif terhadap host tanpa firewall

| Ukuran (60 menit terakhir, 18:51–19:50) | Nilai |
|---|---|
| 4625 (logon gagal), tipe 3, NtLmSsp/NTLM | **3.477**, stabil ±600 per 10 menit (±1 per detik) |
| Sumber berbeda | 3 (alamat tidak dicatat) |
| Sampel 200: sub-status `0xc000006a` (sandi salah, akun admin bawaan) | 77 |
| Sampel 200: sub-status `0xc0000064` (nama akun tidak ada) | 123 |
| 4624 tipe 10 yang tercakup log | 0 (log bergulir ±1 jam, jadi ini bukan bukti tidak ada intrusi) |
| Kebijakan lockout akun | **Lockout threshold: Never** |

Listener yang terbuka ke semua antarmuka selama firewall OFF: TCP 135, **445 (SMB)**, 3389, **5985/47001 (WinRM)** dan
RPC dinamis, serta UDP 123, 500 dan 3389. Jika firewall diaktifkan, 135/445 tertutup (tidak ada aturan allow Public),
WinRM 5985 dibatasi LocalSubnet, dan RDP 3389 tetap terbuka untuk Any sampai langkah 6 (pembatasan IP, izin terpisah).

Implikasi: firewall saja **tidak** menghentikan percobaan sandi lewat RDP/NLA. Firewall menutup SMB/RPC. Penahan
brute-force RDP adalah langkah 6 (batasi IP) dan/atau kebijakan lockout. Keduanya perlu **keputusan owner tersendiri**
dan tidak dijalankan sesi ini.

## 4. Status dan tindakan owner

**Status pukul 19:50: VPS-SEC-01 OPEN, BLOCKED pada owner.** Sesi agen tidak boleh dan tidak mengubah firewall/RDP secara sepihak. Status terbaru ada di §5.

1. **Ulangi §12.4 ronde 5 sekarang, interaktif** (laporan VPS ronde 5). Prasyarat langkah 5 terpenuhi. Pastikan jalur pemulihan
   konsol web provider bisa dibuka **sebelum** mulai. Sesudah disconnect, **sambung ulang dalam 1–5 menit** dan
   tetap berada di jendela 30 menit. Ini titik gagal percobaan 2.
2. Sesudah berhasil masuk: batalkan dead-man dan simpan `verifikasi-owner.txt` sesuai langkah 4. Sesi berikutnya
   memverifikasi file itu secara read-only.
3. Keputusan terpisah (tidak termasuk paket ini): (a) batasi aturan RDP ke IP owner (langkah 6); (b) ambang lockout
   akun; (c) penggantian sandi admin bila ada keraguan, mengingat ±1 tebakan per detik tanpa lockout sejak host terbuka.
   Alternatifnya mempercepat keputusan nasib sewa (§12.6 poin 5).

Tidak ada uji native delta yang dijalankan. Host belum aman, dan tidak ada PR baru yang memerlukannya. K1 tetap
GAGAL (S02/S03), K2 tetap `ba16a0a`, B22 formal NOT RUN, L8 tidak berubah. Laporan ini tidak memberi izin apa pun.

## 5. Pembaruan 20:24: §12.4 dijalankan owner, firewall LULUS

Owner menjalankan `Aktifkan-Firewall.ps1 -Menit 30` sendiri di sesi RDP-nya. Hasilnya diverifikasi agen secara read-only.

| Waktu | Bukti |
|---|---|
| 20:12:19 | event 2003: ketiga profil Enabled=Yes (WMI, akun admin). Cadangan `firewall-sebelum-20261218-201214.wfw`, dead-man 20:42 |
| 20:13:20 / 20:14:14–16 | disconnect (24), lalu **reconnect saat firewall aktif**: 1149 (autentikasi jaringan RDP) + 25 |
| 20:17:40 / 20:22:55–56 | disconnect kedua, lalu **reconnect kedua**: 1149 + 25 |
| 20:23:38 | owner menyimpan `C:\QuantLab\state\firewall\verifikasi-owner.txt`: Domain/Private/Public True/Block, 5 event RCM 261 |
| 20:24:05 | profil masih True/Block. **Tugas `FirewallDeadman` sudah tidak ada** (dibatalkan owner). Tidak ada event 2003 OFF sesudah 20:12:19 |

**VPS-SEC-01 (firewall + RDP lewat firewall): LULUS.** RDP terbukti berfungsi dua kali melalui firewall aktif tanpa dead-man.
Rollback tetap tersedia lewat `rollback.ps1` (dibuat 20:12) dan konsol provider.

Yang masih terbuka (keputusan owner terpisah, tidak dijalankan):

- Percobaan sandi masih berlanjut lewat RDP/NLA, yang tetap terbuka untuk Any: 4625 tercatat 402 pada 20:10–20:19 dan 168 pada 20:20–20:24.
  SMB 445 dan RPC 135 kini tertutup.
- Langkah 6 (batasi RDP ke IP owner) dan ambang lockout akun direkomendasikan sebagai langkah berikutnya.

Ini tidak mengubah K1 (GAGAL S02/S03), K2 `ba16a0a`, B22 formal (NOT RUN) atau L8. Tidak ada izin deploy.
