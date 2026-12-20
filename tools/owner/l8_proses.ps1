<#
.SYNOPSIS
  Daftar proses latar yang dilarang selama run resmi L8 (L8-WRAP-01). Di-dot-source oleh
  tools\owner\l8_tanpa_agen.ps1 dan oleh tes tools\owner\tests\uji_l8_proses.ps1.

.DESCRIPTION
  Sumber aturan: docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md bagian 0 ("Chrome, VS Code, dan proses Python lain
  ditutup; MT5 tertutup") dan laporan native 15 Des (run resmi berjalan dengan chrome=16, msedge=5).
  Berkas ini hanya MENGKLASIFIKASI; ia tidak pernah menutup atau membunuh proses. Owner yang menutup.

  Dikecualikan dengan sengaja (dicatat, tidak ditolak):
    - msedgewebview2 : runtime WebView2 milik komponen Windows/aplikasi lain, bukan peramban.
  Nama proses dibandingkan tanpa membedakan huruf besar/kecil, tanpa ".exe".
#>

$script:L8Larangan = [ordered]@{
  agen     = @{ Nama = @('Code', 'Code - Insiders', 'claude');
                Saran = 'Tutup VS Code dan aplikasi/CLI Claude (termasuk ikon tray), lalu ulangi.' }
  peramban = @{ Nama = @('chrome', 'msedge', 'firefox', 'brave', 'opera', 'vivaldi');
                Saran = ('Tutup semua jendela peramban. Bila proses tetap ada sesudah jendela ditutup: ' +
                         'Chrome "Continue running background apps" atau Edge "Startup boost"/' +
                         '"Continue running background extensions" masih aktif. Akhiri lewat Task Manager.') }
  python   = @{ Nama = @('python', 'pythonw', 'py', 'pyw');
                Saran = 'Hentikan proses Python lain (Jupyter, skrip, venv lain). Paket L8 memulai Python-nya sendiri.' }
  mt5      = @{ Nama = @('terminal64', 'terminal', 'metaeditor64', 'metatester64');
                Saran = 'Tutup terminal MT5/MetaEditor. Run L8 sintetis tidak boleh berbarengan dengan MT5.' }
}

$script:L8Dikecualikan = @('msedgewebview2')

function Get-L8ProsesTerlarang {
  <#
    Masukan: objek proses dengan properti ProcessName dan Id (keluaran Get-Process, atau objek
    sintetis untuk tes). Keluaran: satu objek per kategori yang dilanggar, berisi Kategori, Nama
    (nama=jumlah), Pid dan Saran. Kosong berarti tidak ada pelanggaran. -AbaikanKategori dipakai
    pembungkus SELAMA run untuk kategori 'python', karena paket L8 sendiri menjalankan Python
    (pytest, worker spawn, burner); sebelum run kategori itu tetap ditegakkan.
  #>
  param([object[]]$Proses = @(), [string[]]$AbaikanKategori = @())
  $temuan = @()
  foreach ($kategori in $script:L8Larangan.Keys) {
    if ($AbaikanKategori | Where-Object { $_ -ieq $kategori }) { continue }
    $aturan = $script:L8Larangan[$kategori]
    # Perbandingan eksplisit (tanpa -in) agar sama di PowerShell 5.1 dan 7.
    $cocok = @()
    foreach ($p in $Proses) {
      if (-not $p -or -not $p.ProcessName) { continue }
      $nama = [string]$p.ProcessName
      if ($script:L8Dikecualikan | Where-Object { $_ -ieq $nama }) { continue }
      if ($aturan.Nama | Where-Object { $_ -ieq $nama }) { $cocok += $p }
    }
    if ($cocok.Count -gt 0) {
      $ringkas = ($cocok | Group-Object { ([string]$_.ProcessName).ToLowerInvariant() } |
                  Sort-Object Name | ForEach-Object { "$($_.Name)=$($_.Count)" }) -join ','
      $pids = ($cocok | ForEach-Object { $_.Id } | Sort-Object) -join ','
      $temuan += [pscustomobject]@{ Kategori = $kategori; Nama = $ringkas; Pid = $pids; Saran = $aturan.Saran }
    }
  }
  return ,$temuan
}

function Get-L8ProsesDikecualikan {
  param([object[]]$Proses = @())
  $hasil = @()
  foreach ($p in $Proses) {
    if (-not $p -or -not $p.ProcessName) { continue }
    $nama = [string]$p.ProcessName
    if ($script:L8Dikecualikan | Where-Object { $_ -ieq $nama }) { $hasil += $nama.ToLowerInvariant() }
  }
  return ,(@($hasil | Group-Object | ForEach-Object { "$($_.Name)=$($_.Count)" }))
}

function Format-L8Temuan {
  param([object[]]$Temuan = @())
  foreach ($t in $Temuan) { "{0}: {1} (pid {2}). {3}" -f $t.Kategori, $t.Nama, $t.Pid, $t.Saran }
}

function Update-L8Kontaminasi {
  param([object[]]$Proses, [hashtable]$Kontaminasi)
  # Get-L8ProsesTerlarang sudah mengembalikan array, termasuk saat kosong.
  $temuanRun = Get-L8ProsesTerlarang -Proses $Proses -AbaikanKategori 'python'
  $baru = @($temuanRun | Where-Object { -not $Kontaminasi.ContainsKey($_.Kategori) })
  foreach ($t in $baru) { $Kontaminasi[$t.Kategori] = $t.Nama }
  return ($baru.Count -gt 0)
}
