# Grant OAuth Google Drive baru di VPS, tanpa menyalin token

Melengkapi [`deployment/vps/docs/OAUTH_RESTORE.md`](../../deployment/vps/docs/OAUTH_RESTORE.md) §1–2 dan
[runbook OAuth owner](../XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md) §1–3 dengan sisi laptop, pilihan klien dan
verifikasi V0c. Semua langkah dikerjakan **owner** dengan izin tertulis. Agen tidak mengetik email, tidak
menyentuh layar persetujuan, dan tidak menjalankan `authorize`.

## 0. Mengapa grant baru, bukan salinan

| Artefak laptop | Terikat pada | Keputusan |
|---|---|---|
| `state.dpapi` (4 store) | user Windows + mesin laptop (DPAPI) | tidak bisa dipakai di VPS. **Jangan disalin** |
| `client.oauth.json` (4 store) | proyek Google Cloud owner (rahasia klien Desktop) | jangan disalin. Di VPS diunduh langsung atau dibuat klien baru (§1) |
| `installation.locked`, `installation.guard` | instalasi lokal | dibuat ulang oleh alat di VPS |
| `*.archive.json`, `*.published.json` | ID objek Drive privat | tetap di laptop. Jangan dipublikasikan |
| refresh token di Google | grant laptop | tidak dipindah. Status ditentukan owner (§6) |

Redirect OAuth memakai loopback `127.0.0.1` di mesin yang menjalankan perintah. Peramban untuk persetujuan
**harus** berjalan di VPS, dalam sesi RDP yang sama. Menyelesaikan persetujuan dari peramban laptop tidak akan
kembali ke VPS dan bisa memindahkan kode otorisasi antarmesin.

## 1. Keputusan owner: sumber klien

| Pilihan | Langkah | Akibat |
|---|---|---|
| (a) unduh ulang klien yang sama | Console → Credentials → klien Desktop yang ada → unduh JSON **dari peramban VPS** | satu klien untuk dua mesin. Mencabut atau mengganti klien memutus keduanya |
| **(b) klien Desktop baru khusus VPS** (disarankan OAUTH_RESTORE) | Console → proyek yang **sama** → Credentials → *Create OAuth client ID* → *Desktop app*, nama mis. `QuantLab VPS` → unduh JSON dari peramban VPS | bisa dicabut terpisah. Akses objek `drive.file` buatan klien laptop belum diverifikasi (MIG-E-04) |
| (c) tanpa Drive di VPS | tidak ada grant | V5 dan V6 tidak bisa dijalankan di VPS |

Untuk (a) dan (b): layar persetujuan tetap mode yang sama (Testing: owner sebagai satu-satunya test user), cakupan
hanya `https://www.googleapis.com/auth/drive.file`, tanpa service account atau billing. Pada mode Testing, refresh
token umumnya kedaluwarsa 7 hari sesudah grant, artinya RDP mingguan untuk `reauthorize`. Mengubah status
publikasi adalah keputusan terpisah.

## 2. Di laptop, sebelum VPS (read-only)

- [ ] Tidak ada store `DriveOAuth*` yang disalin, dikompres, diunggah atau difoto. Store lane A/B/C tetap seperti
  15 Des.
- [ ] Owner mencatat di **catatan pribadi** (bukan repo): proyek Cloud dan nama klien yang dipakai laptop, agar
  pilihan (a)/(b) memakai proyek yang sama.
- [ ] Grant laptop **tidak** dicabut sebelum grant VPS terbukti (`READ_ONLY_OK`) dan owner memutuskan (§6).

## 3. Di VPS: folder privat, preflight, authorize, inspect

Masuk RDP sebagai **`quantlab`**, bukan Administrator. DPAPI terikat user, jadi grant harus dibuat oleh user
yang nanti menjalankan Drive. Buka Windows PowerShell 5.1 biasa, interaktif, tanpa agen atau IDE di host.

```powershell
$c   = Import-PowerShellDataFile -LiteralPath 'C:\QuantLab\config\vps.config.psd1'
$sha12 = $c.Candidate.Sha.Substring(0,12)
$wt  = "C:\QuantLab\wt\$sha12"; $py = "C:\QuantLab\venv\$sha12\Scripts\python.exe"
Set-Location -LiteralPath $wt

# 1. Folder privat sekali saja (blok ACL runbook owner §1): satu ACE pemilik, tanpa pewarisan
$priv = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth'
if (Test-Path -LiteralPath $priv) { throw 'Folder sudah ada. Periksa ACL, jangan buat ulang.' }
New-Item -ItemType Directory -Path $priv -Force | Out-Null
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [System.Security.AccessControl.DirectorySecurity]::new()
$acl.SetOwner($sid)
$acl.SetAccessRuleProtection($true, $false)
$inherit = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', $inherit, 'None', 'Allow'))
Set-Acl -LiteralPath $priv -AclObject $acl -ErrorAction Stop
icacls "$priv"          # harapkan hanya <VPS>\quantlab:(OI)(CI)(F)

# 2. Unduh client.oauth.json (pilihan a/b) LANGSUNG dari peramban VPS ke $priv

& $py -m scripts.low_storage.drive_diagnostic preflight    # OFFLINE_PREFLIGHT_OK
& $py -m scripts.low_storage.drive_diagnostic authorize    # owner mengetik email, persetujuan di peramban VPS
& $py -m scripts.low_storage.drive_diagnostic inspect      # READ_ONLY_OK free_bytes=… folder=pending
```

| Keluaran | Tindakan |
|---|---|
| `OFFLINE_PREFLIGHT_OK` | lanjut `authorize` |
| `AUTHORIZATION_BOUND` | lanjut `inspect` |
| `READ_ONLY_OK … folder=pending` | grant VPS berfungsi. Berhenti di sini kecuali ada izin `provision` |
| `AUTHORIZATION_REQUIRED_OR_REFUSED` (exit 2) | cek akun, test user, callback localhost. Ulangi `authorize` hanya dengan persetujuan |
| `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` (exit 4) | jaringan atau endpoint. **Jangan** reauthorize. Tunggu lalu `refresh` |
| `CREDENTIAL_PROTECTION_REFUSED` | ACL atau pemilik folder salah. Periksa `icacls`, jangan longgarkan ACL |

`provision --approve CREATE_PRIVATE_ROOT` membuat root privat baru untuk instalasi VPS dan butuh izin terpisah.
Lane V5 memakai store lane sendiri (`--lane a|b|c`) dengan grant per lane, persis pola laptop 15 Des, dan izin per
lane. Itu bukan pengulangan lane laptop.

## 4. Verifikasi V0c: tidak ada kredensial laptop di VPS

Bukti disimpan ke `C:\QuantLab\evidence\v0c\` (tanpa isi berkas rahasia):

- [ ] `icacls` folder `DriveOAuth*` di profil `quantlab`: satu ACE pemilik `quantlab`.
- [ ] Daftar berkas store (nama, ukuran, `CreationTimeUtc`). Semua dibuat **sesudah** provisioning VPS dan
  `state.dpapi` sesudah waktu `authorize`. Tidak ada berkas dengan waktu pembuatan sebelum VPS ada.
- [ ] Google Account → Security → *Third-party access*: aplikasi tercatat dengan waktu grant VPS (tangkapan layar
  di catatan owner, tidak di repo).
- [ ] Pernyataan owner: tidak ada `state.dpapi`, `client.oauth.json` atau login MT5 yang disalin dari laptop.
  Untuk pilihan (a), `client.oauth.json` diunduh ulang dari Console di VPS, bukan disalin.
- [ ] Tidak ada store, token atau ID Drive di worktree VPS (`git status` bersih,
  `python scripts\check_secrets_tracked.py` lulus).

## 5. Operasi rutin

- `inspect` adalah perintah rutin dan bisa menyegarkan token tanpa peramban.
- Kedaluwarsa (mode Testing, ±7 hari) muncul sebagai exit 2 `AUTHORIZATION_REQUIRED_OR_REFUSED`. Jalankan
  `inspect` dulu, lalu `reauthorize` lewat RDP interaktif dengan persetujuan, memakai klien yang sama dengan grant
  pertama instalasi VPS.
- Jangan pernah menjalankan `authorize`/`reauthorize` dari Task Scheduler, skrip otomatis atau agen.

## 6. Grant laptop dan pencabutan

- Grant laptop (Testing) diperkirakan kedaluwarsa ±17 Des (v1.79). Bila laptop tidak lagi dipakai untuk Drive,
  owner boleh membiarkannya kedaluwarsa. Reauthorize laptop hanya dengan keputusan (MIG-E-06). Store laptop tidak
  dihapus.
- VPS dihentikan atau dicurigai bocor, pilihan (b): hapus klien `QuantLab VPS` di Console. Itu mencabut hanya
  VPS. Store `DriveOAuth*` di profil `quantlab` dihapus hanya sesudah grant dicabut dan bukti disalin
  ([ROLLBACK_DECOMMISSION.md](../../deployment/vps/docs/ROLLBACK_DECOMMISSION.md)).
- Pencabutan lewat Google Account → *Third-party access* umumnya berlaku untuk seluruh aplikasi (proyek Cloud).
  Pada pilihan (a) maupun (b), cara ini memutus laptop dan VPS sekaligus. Perilaku ini belum diuji di proyek owner,
  jadi pertimbangkan dampaknya ke laptop sebelum mencabut.
- Pada pilihan (a), satu-satunya cara mencabut hanya VPS adalah mengganti klien. Ini salah satu alasan (b)
  disarankan.
