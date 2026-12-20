# Note milik pemanggil menambahkan waktu UTC ke berkas bukti pembungkus.
function Invoke-L8Pantau([string]$Tahap, [scriptblock]$Periksa) {
  try {
    & $Periksa 2>&1 | ForEach-Object {
      if ($_ -is [System.Management.Automation.ErrorRecord]) {
        Note "galat_pemantau tahap=$Tahap pesan=$($_.Exception.Message)"
      } else { ,$_ }
    }
  } catch {
    Note "galat_pemantau tahap=$Tahap pesan=$($_.Exception.Message)"
  }
}

# Hanya jalur persis yang dialokasikan run ini. Jangan menyapu folder bukti.
function Remove-L8Temp([string]$Jalur) {
  try {
    if ((Split-Path -Leaf $Jalur) -notmatch '^(?:(?:l8|ab)-tmp-\d{8}-\d{6}-[a-f0-9]{6}|tmp-kontrol-\d+)$') {
      throw "Nama basetemp tidak sah"
    }
    if (Test-Path -LiteralPath $Jalur -PathType Container -ErrorAction Stop) {
      Remove-Item -LiteralPath $Jalur -Recurse -Force -ErrorAction Stop
    }
  } catch {
    Write-Warning "Gagal membersihkan $Jalur : $_"
  }
}
