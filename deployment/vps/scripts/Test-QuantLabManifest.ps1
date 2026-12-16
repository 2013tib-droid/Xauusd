<#
.SYNOPSIS
  Verifikasi folder terhadap manifest SHA-256 (format SHA256SUMS). Read-only.

.DESCRIPTION
  - -ExpectedManifestSha256 (disarankan): hash berkas manifest yang dicatat di mesin asal lewat kanal
    terpisah. Bila tidak cocok, verifikasi berhenti sebelum membaca data (manifest bisa tertukar/rusak).
  - Setiap entri harus ada dan hash-nya sama. Berkas tambahan di folder yang tidak ada di manifest
    dilaporkan (EXTRA) dan menggagalkan verifikasi kecuali -AllowExtra.
  Kode keluar: 0 RESTORE_MANIFEST_VERIFIED, 1 ada MISMATCH/MISSING/EXTRA, 2 manifest ditolak.
#>
param(
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $true)][string]$Manifest,
    [string]$ExpectedManifestSha256 = '',
    [switch]$AllowExtra
)
$ErrorActionPreference = 'Stop'
$rootFull = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\', '/')
$mFull = (Resolve-Path -LiteralPath $Manifest).Path
$mHash = (Get-FileHash -LiteralPath $mFull -Algorithm SHA256).Hash.ToLowerInvariant()
if ($ExpectedManifestSha256) {
    if ($mHash -ne $ExpectedManifestSha256.ToLowerInvariant()) {
        Write-Host "MANIFEST_REFUSED manifest_sha256=$mHash expected=$ExpectedManifestSha256"
        exit 2
    }
} else {
    Write-Host "[INFO] manifest_sha256=$mHash (tanpa -ExpectedManifestSha256: keaslian manifest tidak diverifikasi)"
}
$raw = [IO.File]::ReadAllText($mFull)
if ($raw.Contains("`r")) { Write-Host 'MANIFEST_REFUSED akhir baris CRLF (manifest harus LF; periksa core.autocrlf/transfer)'; exit 2 }
$expected = @{}
$n = 0
foreach ($line in ($raw -split "`n")) {
    if ($line -eq '') { continue }
    $n++
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { Write-Host "MANIFEST_REFUSED baris $n tidak sah"; exit 2 }
    $rel = $Matches[2]
    if ($rel.StartsWith('/') -or $rel -match '(^|/)\.\.(/|$)' -or $rel -match '^[A-Za-z]:') { Write-Host "MANIFEST_REFUSED path tidak relatif/aman di baris $n"; exit 2 }
    if ($expected.ContainsKey($rel)) { Write-Host "MANIFEST_REFUSED entri ganda $rel"; exit 2 }
    $expected[$rel] = $Matches[1]
}
$bad = 0; $ok = 0
foreach ($rel in $expected.Keys) {
    $path = [IO.Path]::Combine($rootFull, $rel.Replace('/', [IO.Path]::DirectorySeparatorChar))
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { Write-Host "MISSING  $rel"; $bad++; continue }
    $h = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($h -ne $expected[$rel]) { Write-Host "MISMATCH $rel"; $bad++ } else { $ok++ }
}
$extra = 0
foreach ($f in (Get-ChildItem -LiteralPath $rootFull -Recurse -File -Force)) {
    $rel = $f.FullName.Substring($rootFull.Length + 1).Replace('\', '/')
    if (-not $expected.ContainsKey($rel)) { Write-Host "EXTRA    $rel"; $extra++ }
}
if (-not $AllowExtra) { $bad += $extra }
if ($bad -eq 0) {
    Write-Host ("RESTORE_MANIFEST_VERIFIED files={0} extra={1} manifest_sha256={2}" -f $ok, $extra, $mHash)
    exit 0
}
Write-Host ("RESTORE_MANIFEST_FAILED ok={0} bad={1} extra={2}" -f $ok, $bad, $extra)
exit 1
