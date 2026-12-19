# Runbook owner · Helipod · 19 Des 2026

Untuk: owner. Semua langkah di sini **dijalankan owner sendiri** di sesi RDP. Agen tidak menjalankan
`-Terapkan`, tidak mendaftarkan tugas SYSTEM, dan tidak mengubah firewall cloud. Waktu = waktu host (UTC+8).

Urutan yang disarankan: **A (RDP) → B (ukur CPU) → C (reboot B22)**. A paling mendesak, karena brute-force
RDP pagi ini sekitar 880 percobaan per 10 menit (§2 laporan).

---

## A. Batasi RDP ke IP owner (VPS-SEC-01 langkah 6, §12.4)

> **Status 19 Des: DITUNDA atas keputusan owner, risiko diterima** (laporan §10). Blocker tetap terbuka. Langkah di bawah
> tetap berlaku saat owner memutuskan menjalankannya.

Skrip sudah ada di `C:\QuantLab\tools\` dan hash-nya cocok dengan salinan di repo (`reports/gate_unlock_rdp/`,
#155): Batasi-Rdp `c05af1e3…`, Pulihkan-Rdp `17798dbf…`, Verifikasi-Rdp `976341c5…`.
Firewall saat ini: ketiga profil True/Block. Ketiga aturan RDP masih **Any**.

**Sebelum mulai**
1. Di HP atau laptop, buka konsol Tencent Cloud → Lighthouse → instans Helipod. Login lewat **VNC/OrcaTerm**
   dan biarkan tetap terbuka. Ini jalur pemulihan yang tidak melewati firewall mana pun.
2. Cari IP publik owner, misalnya di situs "what is my ip" dari perangkat yang dipakai untuk RDP. Catat sebagai
   `<IP>`. Jangan tulis IP ini di PR atau di chat publik.
3. Di konsol Lighthouse → Firewall, **catat** aturan 3389 yang sekarang berlaku (sumbernya mungkin `0.0.0.0/0`).
   Catatan ini dipakai untuk rollback.

**Langkah**
4. (Opsi A, cloud) Di firewall Lighthouse, ubah sumber TCP/UDP 3389 menjadi `<IP>/32`. Simpan.
5. Di sesi RDP, buka PowerShell **Run as Administrator**:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Batasi-Rdp.ps1 -IzinkanAlamat <IP>
   ```
   Ini hanya simulasi. Pastikan rencananya tampil dan tidak ada `DITOLAK`. Kalau ditolak dengan alasan "sumber
   sesi bukan daftar izin", berarti `<IP>` salah. Jangan lanjut.
6. Jalankan perubahannya:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Batasi-Rdp.ps1 -IzinkanAlamat <IP> -Terapkan
   ```
   Catat nama berkas cadangan `rdp-aturan-sebelum-*.json` yang dicetak skrip.
7. Putuskan RDP (disconnect, **bukan** sign out). Sambung lagi dalam 1–5 menit dari jaringan yang sama.
   Kalau berhasil masuk, lanjut ke langkah 8. Kalau gagal masuk, lihat **Rollback**.
8. Uji penolakan: dari HP lewat data seluler, bukan Wi-Fi yang diizinkan, RDP harus **gagal**.
9. Ambil bukti setelah ±60 menit:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Verifikasi-Rdp.ps1 -IzinkanAlamat <IP> -Menit 60 |
     Out-File C:\QuantLab\evidence\fase6_20261219\verifikasi-rdp-sesudah.txt
   ```
   Kriteria lulus: profil True/Block, ketiga aturan RDP "alamat terbatas", aturan lain 0, 4625 dari sumber lain
   turun mendekati 0, dan `4624/1149 LAINNYA = 0`. Keluarannya sudah tersanitasi (tanpa IP).
10. Beri tahu agen: "RDP dibatasi". Agen akan memeriksa berkas bukti, bukan IP.

**Rollback** (firewall tetap ON, jangan pakai `state\firewall\rollback.ps1` lama)
- Lewat konsol VNC: `C:\QuantLab\tools\Pulihkan-Rdp.ps1 -Cadangan C:\QuantLab\state\firewall\rdp-aturan-sebelum-<ts>.json`
  (atau `-KeAny`), lalu kembalikan aturan 3389 di Lighthouse ke nilai yang dicatat di langkah 3.

**Sesudah A lulus (keputusan terpisah, disarankan)**
- Ganti sandi Administrator dari perangkat tepercaya. Sejak host terbuka sudah ada ribuan tebakan sandi untuk akun ini.
- Lockout akun: threshold 10, jendela 15 menit, durasi 15 menit. Terapkan **sesudah** allowlist aktif.
- Perbesar log Security (misalnya 256 MB). Retensi sekarang kurang dari 1 jam.

---

## B. Ukur CPU bersih (VPS-L8-01, karakterisasi, bukan L8)

Skrip: `C:\QuantLab\tools\Ukur-CpuBersih.ps1` (salinan `reports/fase6_20261219/Ukur-CpuBersih.ps1`). Skrip ini
read-only dan memakai `probe_jeda_cpu.py` (hash sama dengan repo `6b402afa…`). Waktu total ±6 menit.

1. Simpan pekerjaan. **Tutup VS Code (termasuk Claude), semua peramban, MT5**, dan terminal Python atau Node.
   Seri jam B22 tetap berjalan. Itu dua proses `powershell.exe` ringan yang mengambil sampel 5 menit sekali, dan
   skrip tidak menolaknya. Jangan hentikan.
2. Buka PowerShell (Administrator tidak wajib):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Ukur-CpuBersih.ps1
   ```
   Kalau muncul `DITOLAK`, tutup proses yang disebut lalu ulangi.
3. Jangan menyentuh VPS sampai tampil `SELESAI. Hasil: C:\QuantLab\evidence\probe-bersih-<ts>`.
4. Buka lagi VS Code + Claude dan tulis: **"probe bersih selesai"**. Agen akan menganalisis `probe.json`,
   `counter.csv` dan `SHA256SUMS.txt`.

Hasil probe **tidak** meluluskan atau menggagalkan L8. Probe hanya memperlihatkan apakah jeda > 150 ms masih muncul
saat host sepi (pembanding diagnostik 18 Des: 218–331 ms).

---

## C. Reboot terjadwal untuk B22 (V1)

Seri jam sudah berjalan sejak **2026-12-19 03:23:58 UTC** (`C:\QuantLab\evidence\b22-20261219\`). V1 menuntut
≥ 24 jam data **termasuk satu reboot terjadwal**, dengan sinkron otomatis setelah boot.

1. Pilih waktu reboot sesudah A dan B selesai, idealnya dalam jendela perawatan Sabtu atau Minggu, saat pasar tutup.
   Seri pertama berhenti sendiri sekitar 09:24 UTC tanggal 20 Des (30 jam). Reboot sebaiknya sebelum itu. Kalau
   terlambat, data tetap dipakai: jalankan langkah 3 untuk melanjutkan.
2. Reboot: `shutdown /r /t 60 /c "B22 reboot terjadwal"`.
3. Login RDP lagi, lalu buka PowerShell:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Mulai-SeriJam.ps1 -Hours 26
   ```
   Seri dilanjutkan secara append. **Jangan** menjalankan `w32tm /resync`, karena sinkron otomatis adalah bagian
   yang diuji (CLK-BOOT-01).
4. Beri tahu agen jam reboot. Analisis B22 dilakukan sesudah ≥ 24 jam data dan minimal 24 jam sesudah titik awal.

---

## D. Yang belum boleh dijalankan

- `Deploy-QuantLabVps.ps1 -Apply`: menunggu persetujuan owner **dan** keputusan ruang disk (laporan §3).
- L8/V3: menunggu K4 ditandatangani, K5 (izin L8 resmi), `-Apply` (S12/S13), dan C: ≥ 40 GiB **sesudah** instalasi.
- Collector, pilot, historical backtest, holdout, order dan trading: **NO-GO**.
