<#
  Tes L8-WRAP-01 tanpa Pester: klasifikasi proses terlarang pembungkus L8 dan parse semua skrip
  tools\owner\*.ps1. Jalan di Windows PowerShell 5.1 dan PowerShell 7 (Windows/Linux).
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\tests\uji_l8_proses.ps1
  Exit 0 = semua lulus, 1 = ada yang gagal.
#>
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$owner = Split-Path -Parent $PSScriptRoot
. (Join-Path $owner 'l8_proses.ps1')
$gagal = 0
function Cek([string]$nama, [bool]$ok) {
  if ($ok) { Write-Host "LULUS  $nama" } else { Write-Host "GAGAL  $nama"; $script:gagal++ }
}
function P([string]$n, [int]$id) { [pscustomobject]@{ ProcessName = $n; Id = $id } }

# 1. Kondisi run resmi 15 Des: chrome 16 + msedge 5 harus ditolak (dulu lolos).
$lima15 = @(1..16 | ForEach-Object { P 'chrome' (1000 + $_) }) + @(1..5 | ForEach-Object { P 'msedge' (2000 + $_) })
$t = Get-L8ProsesTerlarang -Proses $lima15
Cek 'run 15 Des (chrome=16, msedge=5) ditolak' ($t.Count -eq 1 -and $t[0].Kategori -eq 'peramban' -and $t[0].Nama -eq 'chrome=16,msedge=5')
Cek 'diagnostik memuat PID dan saran Startup boost' ($t[0].Pid -match '^1001,' -and $t[0].Saran -match 'Startup boost')

# 2. Host bersih: tidak ada temuan.
$bersih = @((P 'explorer' 1), (P 'svchost' 2), (P 'powershell' 3), (P 'msedgewebview2' 4), (P 'OneDrive' 5))
Cek 'host bersih tidak ditolak' ((Get-L8ProsesTerlarang -Proses $bersih).Count -eq 0)

# 3. WebView2 dikecualikan tetapi dicatat.
$wv = Get-L8ProsesDikecualikan -Proses $bersih
Cek 'msedgewebview2 dicatat sebagai pengecualian' ($wv.Count -eq 1 -and $wv[0] -eq 'msedgewebview2=1')

# 4. Semua kategori runbook, tanpa membedakan huruf besar/kecil.
$semua = @((P 'Code' 10), (P 'CLAUDE' 11), (P 'Firefox' 12), (P 'python' 13), (P 'pythonw' 14), (P 'terminal64' 15))
$t = Get-L8ProsesTerlarang -Proses $semua
$kat = ($t | ForEach-Object { $_.Kategori }) -join ','
Cek 'empat kategori terdeteksi berurutan' ($kat -eq 'agen,peramban,python,mt5')
Cek 'nama dinormalkan huruf kecil' (($t | Where-Object Kategori -eq 'agen').Nama -eq 'claude=1,code=1')
Cek 'python dan pythonw terhitung' (($t | Where-Object Kategori -eq 'python').Nama -eq 'python=1,pythonw=1')

# 4b. Selama run, kategori python diabaikan (paket memulai Python sendiri), kategori lain tetap.
$t = Get-L8ProsesTerlarang -Proses $semua -AbaikanKategori 'python'
Cek 'abaikan python selama run, lainnya tetap' ((($t | ForEach-Object { $_.Kategori }) -join ',') -eq 'agen,peramban,mt5')

# 5. Nama mirip tidak salah tangkap.
$mirip = @((P 'chromedriver' 20), (P 'msedge_proxy' 21), (P 'pythonservice' 22), (P 'codehelper' 23))
Cek 'nama mirip tidak ditolak' ((Get-L8ProsesTerlarang -Proses $mirip).Count -eq 0)

# 6. Masukan kosong/aneh tidak melempar.
Cek 'masukan kosong' ((Get-L8ProsesTerlarang -Proses @()).Count -eq 0)
Cek 'objek tanpa nama diabaikan' ((Get-L8ProsesTerlarang -Proses @([pscustomobject]@{ ProcessName = $null; Id = 1 })).Count -eq 0)

# 7. Format diagnostik satu baris per kategori.
$baris = @(Format-L8Temuan -Temuan (Get-L8ProsesTerlarang -Proses $semua))
Cek 'format satu baris per kategori' ($baris.Count -eq 4 -and $baris[1] -like 'peramban: firefox=1 (pid 12)*')

# 8. Semua skrip owner ter-parse tanpa galat (PS 5.1 dan 7).
foreach ($f in @(Get-ChildItem $owner -Filter *.ps1) + @(Get-ChildItem (Join-Path $owner 'tests') -Filter *.ps1)) {
  $tokens = $null; $errs = $null
  [System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tokens, [ref]$errs) | Out-Null
  Cek "parse $($f.Name)" ($errs.Count -eq 0)
}

# 9. Pembungkus memakai klasifikasi ini, memeriksa ulang tepat sebelum paket, dan memantau selama run.
$wrap = Get-Content -Raw (Join-Path $owner 'l8_tanpa_agen.ps1')
Cek 'pembungkus dot-source l8_proses.ps1' ($wrap -match "l8_proses\.ps1")
Cek 'pembungkus cek ulang sesudah jeda tenang' ($wrap -match 'Periksa-Larangan\s+''sesudah_jeda''')
Cek 'pembungkus memantau selama run' ($wrap -match 'Periksa-Larangan\s+''selama_run''')
Cek 'pembungkus memakai pemantauan yang diuji' ($wrap -match 'if \(Update-L8Kontaminasi ')
Cek 'pemeriksaan awal tidak mengecualikan python' ($wrap -notmatch "AbaikanKategori 'python'")
Cek 'pembungkus tidak membunuh proses' ($wrap -notmatch 'Stop-Process|taskkill')

# 10. Satu putaran pemantauan dengan proses sintetis di bawah StrictMode.
$catatan = @{}
$ubah = Update-L8Kontaminasi -Proses ($bersih + (P 'python' 13)) -Kontaminasi $catatan
Cek 'run bersih termasuk python paket' (-not $ubah -and $catatan.Count -eq 0)

$ubah = Update-L8Kontaminasi -Proses $lima15 -Kontaminasi $catatan
Cek 'run satu kategori' ($ubah -and $catatan.Count -eq 1 -and $catatan.peramban -eq 'chrome=16,msedge=5')

$catatan = @{}
$dua = @((P 'Code' 10), (P 'Firefox' 12))
$ubah = Update-L8Kontaminasi -Proses $dua -Kontaminasi $catatan
Cek 'run dua kategori terpisah' ($ubah -and $catatan.Count -eq 2 -and
  $catatan.agen -eq 'code=1' -and $catatan.peramban -eq 'firefox=1')
Cek 'putaran berikutnya tidak mencatat ulang' (-not (Update-L8Kontaminasi -Proses $dua -Kontaminasi $catatan))

# 11. Uji pencatatan dengan fungsi Note asli tanpa menjalankan pembungkus.
. (Join-Path $owner 'l8_bukti.ps1')
$out = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $out | Out-Null
try {
  $meta = Join-Path $out 'pembungkus.txt'
  foreach ($skrip in 'l8_tanpa_agen.ps1', 'ab_dciqa.ps1') {
    $sumber = Get-Content -LiteralPath (Join-Path $owner $skrip)
    . ([scriptblock]::Create(($sumber -match '^function Note\(') -join "`n"))
    $log = if ($skrip -eq 'ab_dciqa.ps1') { Join-Path $out 'ringkasan.txt' } else { $meta }
    $nilai = Invoke-L8Pantau 'uji' {
      Write-Error 'pertama' -ErrorAction Continue
      throw 'kedua'
    }
    $baris = @(Get-Content -LiteralPath $log)
    Cek "$skrip dua galat UTC tanpa keluaran ke pemanggil" ($null -eq $nilai -and $baris.Count -eq 2 -and
      $baris[0] -match 'T[0-9:.]+Z .*galat_pemantau.*pertama' -and $baris[1] -match 'Z .*galat_pemantau.*kedua')
    foreach ($contoh in @($bersih, $lima15, $dua)) {
      $lanjut = Invoke-L8Pantau 'lanjut' { Get-L8ProsesTerlarang -Proses $contoh }
      Cek "$skrip lanjut dengan bentuk array asli" ($lanjut -is [array] -and
        $lanjut.Count -eq (Get-L8ProsesTerlarang -Proses $contoh).Count)
    }
  }

  # 12. Hapus hanya basetemp run ini, termasuk isi bersarang.
  $bukti = Join-Path $out 'dciqa-ab-uji'
  New-Item -ItemType Directory $bukti | Out-Null
  foreach ($nama in 'kontrol-1.log','kontrol-1.xml','ringkasan.csv','SHA256SUMS.txt') {
    Set-Content -LiteralPath (Join-Path $bukti $nama) -Value 'tetap'
  }
  $lain = Join-Path $bukti 'tmp-kontrol-10'
  New-Item -ItemType Directory $lain | Out-Null
  foreach ($nama in 'l8-tmp-20261220-120000-abcdef','ab-tmp-20261220-120000-abcdef','tmp-kontrol-1') {
    $jalur = Join-Path $bukti $nama
    New-Item -ItemType Directory (Join-Path $jalur 'anak') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $jalur 'anak/data') -Value 'sementara'
    Remove-L8Temp $jalur
    Cek "bersih $nama" (-not (Test-Path -LiteralPath $jalur))
  }
  Cek 'folder lain tetap ada' (Test-Path -LiteralPath $lain)
  Cek 'semua bukti utuh' (@(Get-ChildItem $bukti -File | Where-Object {
    (Get-Content -LiteralPath $_.FullName) -eq 'tetap'
  }).Count -eq 4)
} finally { Remove-Item -LiteralPath $out -Recurse -Force }

if ($gagal -gt 0) { Write-Host "$gagal tes GAGAL"; exit 1 }
Write-Host 'Semua tes lulus'
exit 0
