# XAUUSD QuantLab · Demo sintetis di Windows

Gunakan Git, Python 3.12 dengan Python Launcher (`py`), dan Node.js 22 atau lebih baru. Jalankan dari Windows PowerShell. Untuk checkout yang sudah ada, ambil branch lalu jalankan perintah mulai dari pembuatan virtual environment.

```powershell
git clone --branch codex/phase-05b-uat https://github.com/2013tib-droid/Xauusd.git
Set-Location .\Xauusd
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-data.txt -r requirements-realtime.txt
npm.cmd ci --prefix web/quantlab
npm.cmd run build --prefix web/quantlab
.\.venv\Scripts\python.exe -m web.quantlab.demo
```

Launcher membuat SQLite mock v2 baru di direktori sementara, menampilkan URL, dan membuka browser default setelah server siap. URL bawaan adalah `http://127.0.0.1:3000/`. Abaikan penawaran akses firewall untuk demo loopback. Gunakan `--no-browser` untuk membuka URL sendiri, atau `--port 3001` jika port 3000 dipakai. Untuk berhenti, tekan **Ctrl+C** di jendela PowerShell yang menjalankan launcher. SQLite sementara dibersihkan saat proses keluar normal.

Jam server berjalan normal. Feed fixture reguler akan terlihat **Stale feed**, dengan entry tertutup. Coba Overview, Signals, History, dan System. Gunakan menu timezone untuk beralih antara Asia/Jakarta dan UTC. **NO SIGNAL** pada Signals adalah eligibility saat ini. **NO TRADE** pada History adalah keputusan publikasi yang dicatat.

## Opsi HP di Wi-Fi lokal tepercaya

1. Hentikan demo loopback. Sambungkan HP dan PC ke Wi-Fi privat yang sama. Gunakan `ipconfig` dan catat IPv4 adapter Wi-Fi PC, misalnya `192.168.1.23`.
2. Jalankan launcher di PowerShell biasa. Ganti contoh IP dengan alamat Wi-Fi PC yang sebenarnya.

   ```powershell
   .\.venv\Scripts\python.exe -m web.quantlab.demo --host 192.168.1.23 --no-browser
   ```

3. Buka `http://192.168.1.23:3000/` di HP. Bila Windows Firewall memblokir, buat aturan sementara dari PowerShell **Administrator**. Ganti kedua contoh IP dengan alamat PC dan HP yang sebenarnya.

   ```powershell
   New-NetFirewallRule -Name "QuantLabDemo3000" -DisplayName "QuantLab demo from phone" `
     -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3000 -Profile Private `
     -LocalAddress 192.168.1.23 -RemoteAddress 192.168.1.42
   ```

4. Server memakai HTTP tanpa login. Batasi ke fixture sintetis dan HP yang dipercaya. Hindari Wi-Fi publik, port forwarding router, dan tunnel.
5. Saat selesai, tekan **Ctrl+C** di jendela server dan hapus aturan sementara dari PowerShell Administrator.

   ```powershell
   Remove-NetFirewallRule -Name "QuantLabDemo3000"
   ```

Jika HP belum tersambung, periksa IP PC dan HP, profil jaringan Windows **Private**, port, dan isolasi klien di Wi-Fi.
