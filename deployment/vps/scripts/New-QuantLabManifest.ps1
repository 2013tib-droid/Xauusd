<#
.SYNOPSIS
  Membuat manifest SHA-256 (format SHA256SUMS, kompatibel `sha256sum -c`) untuk satu folder.

.DESCRIPTION
  Read-only terhadap folder sumber. Menulis manifest ke -Output (wajib berkas baru, di luar -Root).
  Format: "<sha256 hex kecil><dua spasi><path relatif dengan '/'>", diurutkan ordinal, akhir baris LF,
  UTF-8 tanpa BOM. Sama dengan konvensi bukti repo (reports/**/SHA256SUMS.txt).
  Dipakai untuk restore lintas mesin: manifest dibuat di mesin asal, dibawa terpisah dari data,
  lalu diverifikasi di mesin tujuan dengan Test-QuantLabManifest.ps1.

  Berkas yang dikecualikan selalu: *.dpapi, client*.json, *.journal.json, token*.json, .env, *-wal,
  *-shm (sidecar SQLite yang sedang dipakai). Rahasia tidak boleh ikut manifest maupun transfer.
#>
param(
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $true)][string]$Output
)
$ErrorActionPreference = 'Stop'
$rootFull = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\', '/')
if (Test-Path -LiteralPath $Output) { throw "MANIFEST_EXISTS $Output (tidak ditimpa)" }
$outFull = [IO.Path]::GetFullPath($Output)
if ($outFull.StartsWith($rootFull + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'MANIFEST_INSIDE_ROOT (simpan manifest di luar folder yang di-hash)' }
$exclude = '(?i)(\.dpapi$|(^|[\\/])client[^\\/]*\.json$|\.journal\.json$|(^|[\\/])token[^\\/]*\.json$|(^|[\\/])\.env$|-wal$|-shm$)'
$lines = New-Object System.Collections.Generic.List[string]
$skipped = 0
$files = Get-ChildItem -LiteralPath $rootFull -Recurse -File -Force
$entries = foreach ($f in $files) {
    $rel = $f.FullName.Substring($rootFull.Length + 1).Replace('\', '/')
    if ($rel -match $exclude) { $skipped++; continue }
    [pscustomobject]@{ Rel = $rel; Full = $f.FullName }
}
$sorted = [string[]]@($entries | ForEach-Object { $_.Rel })
[Array]::Sort($sorted, [StringComparer]::Ordinal)
$map = @{}
foreach ($e in $entries) { $map[$e.Rel] = $e.Full }
foreach ($rel in $sorted) {
    if ($rel -match '[\r\n]') { throw "UNSUPPORTED_FILENAME $rel" }
    $h = (Get-FileHash -LiteralPath $map[$rel] -Algorithm SHA256).Hash.ToLowerInvariant()
    $lines.Add("$h  $rel")
}
$text = ($lines -join "`n") + "`n"
[IO.File]::WriteAllText($outFull, $text, (New-Object System.Text.UTF8Encoding($false)))
$self = (Get-FileHash -LiteralPath $outFull -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Host ("MANIFEST_WRITTEN files={0} excluded={1} manifest_sha256={2}" -f $lines.Count, $skipped, $self)
Write-Host 'Catat manifest_sha256 di kanal terpisah dari data (mis. log owner) untuk verifikasi di mesin tujuan.'
exit 0
