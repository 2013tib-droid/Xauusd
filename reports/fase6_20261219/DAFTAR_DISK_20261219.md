# Daftar ruang C: yang bisa dibebaskan · Helipod · 19 Des 2026

Untuk: owner, yang menyetujui **per item**. Agen belum menghapus apa pun. Ukuran diukur read-only pukul ±03:45–04:05 UTC
(byte persis = jumlah berkas rekursif; GiB = byte / 2^30). C: bebas saat itu 46,0 GiB.

Cara menyetujui: tulis misalnya "setuju D01, D02, D05". Sesudah item dihapus, agen mengukur ulang C: dan mencatat hasilnya.

## A. Dampak rendah

| ID | Path | Byte | GiB | Dampak bila dihapus |
|---|---|---:|---:|---|
| D01 | `C:\Users\Administrator\.vscode\extensions\openai.chatgpt-26.1215.22330-win32-x64` | 1.309.500.696 | 1,220 | Versi **lama** ekstensi Codex/ChatGPT yang sudah ditandai usang di `.obsolete`. Versi aktif 26.1215.40051 tidak terpengaruh. VS Code akan menghapusnya sendiri saat restart |
| D02 | `…\.vscode\extensions\openai.codex-audio-26.1212.42035` dan `…-26.1215.22330` | 9.710.742 | 0,009 | Dua versi lama codex-audio yang juga usang; versi aktif tetap ada |
| D03 | `C:\Users\Administrator\AppData\Roaming\Code\CachedExtensionVSIXs\openai.chatgpt-26.1215.22330-win32-x64` + dua `openai.codex-audio` lama | 477.775.704 | 0,445 | Cache unduhan (VSIX) versi lama; tidak dipakai |
| D04 | `…\CachedExtensionVSIXs\` sisa: claude-code 2.1.352, powershell 2025.4.0, chatgpt 26.1215.40051, codex-audio 26.1215.40051, `.trash` | 677.837.664 | 0,631 | Cache VSIX versi aktif. Ekstensi tetap jalan; perbaikan atau pasang ulang ekstensi akan mengunduh ulang |
| D05 | `C:\Users\Administrator\Downloads\VSCodeUserSetup-x64-1.151.0.exe` | 261.864.608 | 0,244 | Installer VS Code yang sudah terpasang. Untuk pasang ulang perlu unduh lagi |
| D06 | `C:\Users\Administrator\Downloads\Git-2.56.1.2-64-bit.exe` | 75.244.576 | 0,070 | Duplikat; hash SHA-256 sama dengan `C:\QuantLab\_installers\Git-2.56.1.2-64-bit.exe`, yang tetap disimpan |
| D07 | `C:\QuantLab\diag\bt-pr142` | 230.922.474 | 0,215 | Folder sementara pytest dari uji native #142 (18 Des). Ringkasan sudah diarsipkan di repo (`reports/vps_deploy_20261218/pr142-native-ringkas.txt`, `pr142-junit.xml`). Berkas mentah antar-tes hilang |
| D08 | `C:\QuantLab\diag\bt-smoke` | 211.155.174 | 0,197 | Folder sementara pytest smoke 18 Des; ringkasan ada di `reports/vps_deploy_20261218/smoke-ringkas.txt` |
| D09 | Worktree git lama: `C:\QuantLab\diag\wt-pr142`, `C:\QuantLab\dev-cfg01`, `C:\QuantLab\wt-gate-rdp` | 63.278.364 | 0,059 | Ketiganya bersih dan commit-nya sudah masuk main. Dihapus dengan `git worktree remove`; branch remote tetap ada |
| D10 | `C:\Users\Administrator\AppData\Local\pip` | 88.452.017 | 0,082 | Cache pip; instalasi berikutnya mengunduh ulang. S13 memakai lock ber-hash, jadi hasilnya tetap sama |
| D11 | `C:\Users\Administrator\AppData\Local\Temp` (yang tidak terkunci) | ≤ 76.309.095 | ≤ 0,071 | Berkas sementara. Yang sedang dipakai proses dilewati |
| | **Subtotal A** | **≈ 3.482.051.114** | **≈ 3,24** | |

## B. Ditahan atau berdampak sedang

| ID | Path / tindakan | Byte | GiB | Dampak |
|---|---|---:|---:|---|
| D12 | `C:\QuantLab\diag\venv-29c9f44cb7e5` | 343.068.663 | 0,320 | **Tahan sampai §B ukur CPU selesai**: `Ukur-CpuBersih.ps1` memakai Python dari venv ini. Sesudah itu aman; S13 akan membuat venv baru per SHA |
| D14 | Ekstensi aktif Codex/ChatGPT: `…\.vscode\extensions\openai.chatgpt-26.1215.40051-win32-x64` + `openai.codex-audio-26.1215.40051` (lewat `code --uninstall-extension`) | 1.314.356.058 | 1,224 | Codex di VS Code VPS ini tidak bisa dipakai lagi sampai dipasang ulang. Keputusan owner, karena lane Codex memakai alat ini |
| D15 | `Dism /Online /Cleanup-Image /StartComponentCleanup` (WinSxS) | tidak pasti | tidak pasti | DISM melaporkan *Cache and Temporary Data* 5,95 GB, *Backups and Disabled Features* 2,57 GB, dan *Reclaimable Packages* **0**, jadi hasil nyatanya tidak bisa diprediksi dan bisa kecil. Proses berat CPU dan disk 10–60 menit: jangan dijalankan saat §B atau L8. Pembaruan yang digantikan tidak bisa di-uninstall lagi. **Tanpa** `/ResetBase` |

## C. Tidak disarankan

| Path | GiB | Alasan |
|---|---:|---|
| `C:\Program Files (x86)\Microsoft\Edge`, `EdgeCore`, `EdgeUpdate` | 3,33 | Komponen sistem; uninstall di Server tidak didukung dan bisa terpasang lagi lewat update |
| `C:\ProgramData\Microsoft\Windows Defender` | 1,35 | Dikelola Defender (definisi dan cadangan); menghapus manual merusak proteksi |
| `C:\pagefile.sys` | 1,25 | Dibutuhkan saat tekanan memori (RAM 8 GB) dan untuk crash dump |
| `C:\Recovery` | 0,70 | WinRE; jalur pemulihan host |
| `C:\Windows\WinSxS` (hapus manual) | 13,8 | Jangan pernah dihapus manual; gunakan D15 |
| `C:\Users\Administrator\.local\bin\claude.exe`, `.local\share\claude`, ekstensi `anthropic.claude-code` | 0,93 | Dipakai agen Claude |
| `C:\QuantLab\_installers` | 0,11 | Installer Git/gh/Python yang dipakai di host ini; disimpan sebagai sumber pasang ulang (duplikatnya dihapus lewat D06) |

## D. Hitungan terhadap kebutuhan

| Skenario | C: bebas (GiB) |
|---|---:|
| Sekarang | 46,0 |
| + A (3,24) | ≈ 49,2 |
| + A + D12 + D14 (4,79) | ≈ 50,8 |
| Sesudah `-Apply` + MT5, estimasi runbook §10 (−5,1 sampai −5,9) dengan A saja | ≈ 43,3–44,1 |
| Sesudah `-Apply` + MT5 dengan A + D12 + D14 | ≈ 44,9–45,7 |

Kesimpulan: dengan semua item A dan B, preflight L8 (≥ 40 GiB) punya margin sekitar 5 GiB. **S03 (≥ 46 GiB) pada dry-run
ulang sesudah `-Apply` tetap gagal** kecuali D15 membebaskan ≥ 0,3–1,1 GiB. Itu tidak bisa dijamin. Untuk lulus stabil
tetap perlu perluasan disk atau keputusan gate terpisah. Estimasi instalasi akan diganti dengan angka terukur sesudah
`-Apply`.

## E. Ukur ulang 19 Des sekitar 04:58 UTC (C: bebas 47,8 GiB)

| ID | Status | Byte | GiB |
|---|---|---:|---:|
| D01–D03 | **Sudah hilang**: dihapus otomatis oleh VS Code (versi usang) saat dibuka ulang, bukan oleh agen | 0 | 0 |
| D04 | Cache VSIX versi aktif (`.trash` sudah hilang) | 676.942.147 | 0,630 |
| D05 | Installer VS Code di Downloads | 261.864.608 | 0,244 |
| D06 | Installer Git duplikat di Downloads | 75.244.576 | 0,070 |
| D07 | `diag\bt-pr142` | 230.922.474 | 0,215 |
| D08 | `diag\bt-smoke` | 211.155.174 | 0,197 |
| D09 | Tiga worktree lama | 63.278.364 | 0,059 |
| D10 | Cache pip | 88.452.017 | 0,082 |
| D11 | Temp | 19.104.664 | 0,018 |
| D12 | `diag\venv-29c9f44cb7e5` (probe sudah selesai, kini boleh) | 343.068.663 | 0,320 |
| D14 | Ekstensi Codex aktif | 1.314.356.058 | 1,224 |
| D15 | DISM StartComponentCleanup | tidak pasti | — |

## F. Penghapusan disetujui owner (D04–D11)

Owner: "Setuju D04–D11. D12, D14 dan D15 jangan dulu." Dihapus agen 05:02:29–05:02:41 UTC ([log](bukti/hapus-disk-D04-D11.txt)): semua item OK. D06 dihapus setelah hash dicek sama dengan salinan di `_installers`. D09 dihapus lewat `git worktree remove` sesudah status bersih dicek. D11 hanya berkas Temp yang lebih tua dari 60 menit, di luar folder sesi agen (25 berkas, 14.259.769 B). C: bebas **47,818 → 49,341 GiB** (+1,523 GiB). D12, D14 dan D15 tidak disentuh.
