# Rollback, penghentian layanan, decommission

Semua skrip di sini **dry-run default** dan tidak pernah menghapus `Paths.Data` atau `Paths.Evidence`.

## 1. Penghentian

| Situasi | Perintah | Efek |
|---|---|---|
| Stop collector rutin (sebelum reboot/update) | `Stop-QuantLabServices.ps1 -ConfigPath $cfg -Apply` | tugas Collector nonaktif; Ctrl+C ke collector; tunggu 60 dtk; hard stop tercatat bila perlu |
| Stop darurat (curiga jam/feed/disk) | `Stop-QuantLabServices.ps1 -ConfigPath $cfg -Apply -IncludeTerminal -Latch -Reason "<alasan>"` | + terminal MT5 ditutup + latch HALT (collector tidak bisa jalan sampai owner menghapus latch) |
| Hentikan semuanya | `... -Apply -All -IncludeTerminal -Latch` | + tugas Health dan LogRotate nonaktif |

Hard stop tidak merusak journal (checkpoint atomik), tetapi dicatat `collector-hard-stop` di
`State\deploy-history.jsonl` dan harus disebut di laporan. Perilaku Ctrl+C lintas konsol belum
terverifikasi native; bila V8 menunjukkan Ctrl+C tidak bekerja, catat sebagai temuan (DEP-C-02).

## 2. Tingkat rollback

| Tingkat | Kapan | Cara |
|---|---|---|
| R1 config/tugas | config salah, tugas tidak diinginkan | perbaiki config → `Deploy -Apply -Only S15`; atau Stop + nonaktifkan |
| R2 SHA | SHA baru bermasalah | Stop → nonaktifkan Collector.Enabled dan Mt5.AutoStart, arsipkan mandat di luar State → `Remove-QuantLabVps.ps1 -Mode Rollback -ToSha <sha40 lama> -Apply` → set `Candidate.Sha` ke SHA lama → `Deploy -Apply -Only S15`. Verifikasi dry-run penuh exit 0 dan path tindakan tugas menunjuk SHA tujuan. Perlu mandat baru sebelum aktivasi |
| R3 sistem | perubahan Windows dari Deploy perlu dibatalkan | `Remove-QuantLabVps.ps1 -Mode RevertSystem` (tinjau rencana) lalu `-Apply`. Nilai diambil dari event `previous-value` pertama per langkah |
| R4 snapshot | OS rusak | restore snapshot volume sistem di konsol penyedia (bukan skrip). Volume data tidak ikut di-restore kecuali disengaja; sesudahnya dry-run Deploy + V0 ulang |
| R5 decommission | VPS tidak dipakai lagi | §3 |

Worktree dan venv per SHA tidak dihapus otomatis, sehingga R2 selalu punya target. Owner membersihkan SHA
lama secara manual bila ruang dibutuhkan (`git -C C:\QuantLab\repo worktree remove ...`), sesudah memastikan
SHA itu tidak dibutuhkan lagi sebagai bukti.

## 3. Decommission

```powershell
$s = 'C:\QuantLab\wt\<sha12>\deployment\vps\scripts'
powershell -NoProfile -File "$s\Remove-QuantLabVps.ps1" -ConfigPath $cfg -Mode Decommission          # rencana
powershell -NoProfile -File "$s\Remove-QuantLabVps.ps1" -ConfigPath $cfg -Mode Decommission -Apply   # Administrator
```

Skrip: stop semua + latch HALT → manifest akhir `Data` dan `Evidence` di `State\final-*.SHA256SUMS` →
hapus registrasi tugas `\QuantLab\*`. Lalu checklist manual owner (urut):

1. **M1** salin Evidence (dan Data bila lisensi/mandat mengizinkan) lewat kanal yang disetujui; manifest
   dibawa terpisah.
2. **M2** verifikasi di mesin tujuan: `Test-QuantLabManifest.ps1 -ExpectedManifestSha256` →
   `RESTORE_MANIFEST_VERIFIED`. Tanpa M2 lulus, jangan lanjut ke M5.
3. **M3** cabut grant OAuth VPS; hapus klien OAuth khusus VPS bila ada.
4. **M4** hapus akun dari terminal MT5 VPS; ganti password demo bila pernah disimpan di terminal.
5. **M5** hapus instans, volume, snapshot dan IP statis di penyedia. Periksa tagihan bulan berikutnya
   (IP publik dan snapshot sering tetap ditagih bila terlupa).
6. **M6** catat decommission di Master Log lewat PR oleh sesi yang berwenang.
