<#
.SYNOPSIS
  Fungsi bersama skrip deployment Windows VPS QuantLab (Paket C).

.DESCRIPTION
  Kompatibel Windows PowerShell 5.1 (bawaan Windows Server) dan PowerShell 7.
  Prinsip:
    - Dry-run default. Perubahan hanya terjadi bila konteks dibuat dengan -Apply.
    - Idempotent. Setiap langkah memeriksa keadaan dulu (Test); hanya yang belum sesuai diubah.
    - Tanpa kredensial. Config yang memuat pola rahasia ditolak.
    - Simulasi. Bila $env:QUANTLAB_VPS_FACTS menunjuk berkas JSON, semua fakta sistem dibaca dari
      berkas itu (untuk uji sintetis di luar Windows). Simulasi + -Apply selalu ditolak.
#>

Set-StrictMode -Version 2.0

$script:Ctx = $null

$script:SecretPatterns = @(
    'GOCSPX-[\w-]{12,}',
    'ya29\.[\w.-]{12,}',
    '1//[\w-]{16,}',
    'AKIA[0-9A-Z]{16}',
    '-----BEGIN [A-Z ]*PRIVATE KEY-----',
    '(?i)(password|passwd|client_secret|refresh_token|access_token|secret_key)\s*=\s*[''"][^''"]+[''"]',
    '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+'
)

function Test-QlSecretText {
    param([Parameter(Mandatory = $true)][AllowEmptyString()][string]$Text)
    foreach ($p in $script:SecretPatterns) {
        if ($Text -match $p) { return $true }
    }
    return $false
}

function Get-QlMissingConfigKey {
    <#
      VPS-CFG-01. Mengembalikan jalur kunci (mis. 'Node', 'Node.Sha256') yang ada di template tetapi tidak ada
      di config. Hanya kunci yang diperiksa, nilainya tidak. Kunci tambahan di config dibiarkan.
    #>
    param(
        [Parameter(Mandatory = $true)][hashtable]$Template,
        [Parameter(Mandatory = $true)][hashtable]$Config,
        [string]$Prefix = ''
    )
    foreach ($key in @($Template.Keys | Sort-Object)) {
        $path = if ($Prefix) { "$Prefix.$key" } else { "$key" }
        if (-not $Config.ContainsKey($key)) { $path; continue }
        if ($Template[$key] -is [hashtable]) {
            if ($Config[$key] -is [hashtable]) { Get-QlMissingConfigKey -Template $Template[$key] -Config $Config[$key] -Prefix $path }
            else { $path }
        }
    }
}

function Initialize-QlContext {
    param(
        [Parameter(Mandatory = $true)][string]$ConfigPath,
        [switch]$Apply,
        [string]$RepoRoot = '',
        # Bila diisi: config wajib memuat semua kunci template SHA yang sama (VPS-CFG-01).
        [string]$TemplatePath = ''
    )
    if (-not (Test-Path -LiteralPath $ConfigPath)) { throw "CONFIG_NOT_FOUND $ConfigPath" }
    $raw = [IO.File]::ReadAllText((Resolve-Path -LiteralPath $ConfigPath).Path)
    # Komentar boleh menyebut kata "password"; yang ditolak adalah nilai yang tampak seperti rahasia.
    $code = ($raw -split "`n" | Where-Object { $_ -notmatch '^\s*#' }) -join "`n"
    if (Test-QlSecretText $code) { throw 'CONFIG_REFUSED_SECRET_PATTERN (config tidak boleh memuat kredensial atau email)' }
    $cfg = Import-PowerShellDataFile -LiteralPath $ConfigPath
    if ($cfg.SchemaVersion -ne 1) { throw "CONFIG_SCHEMA_UNSUPPORTED $($cfg.SchemaVersion)" }
    if ($TemplatePath) {
        if (-not (Test-Path -LiteralPath $TemplatePath)) { throw "CONFIG_TEMPLATE_NOT_FOUND $TemplatePath" }
        $missing = @(Get-QlMissingConfigKey -Template (Import-PowerShellDataFile -LiteralPath $TemplatePath) -Config $cfg)
        if ($missing.Count -gt 0) {
            throw ("CONFIG_MISSING_KEYS {0} (salin blok yang hilang dari {1}; nilai lain tidak berubah)" -f ($missing -join ', '), $TemplatePath)
        }
    }

    $factsFile = $env:QUANTLAB_VPS_FACTS
    $facts = $null
    if ($factsFile) {
        if ($Apply) { throw 'SIMULATION_REFUSES_APPLY (QUANTLAB_VPS_FACTS diset; -Apply tidak diizinkan)' }
        $facts = Get-Content -LiteralPath $factsFile -Raw | ConvertFrom-Json
    }
    $script:Ctx = [pscustomobject]@{
        Config    = $cfg
        Apply     = [bool]$Apply
        Simulated = [bool]$factsFile
        Facts     = $facts
        RepoRoot  = $RepoRoot
        Planned   = 0
        Changed   = 0
        Compliant = 0
        Failed    = 0
        Lines     = New-Object System.Collections.Generic.List[string]
    }
    $mode = 'DRY-RUN'
    if ($Apply) { $mode = 'APPLY' }
    if ($factsFile) { $mode = 'DRY-RUN SIMULASI' }
    Write-QlLine ("[INFO]    mode={0} config={1} utc={2}" -f $mode, $ConfigPath, (Get-QlUtcNow).ToString('o'))
    return $script:Ctx
}

function Get-QlContext {
    if (-not $script:Ctx) { throw 'CONTEXT_NOT_INITIALIZED' }
    return $script:Ctx
}

function Write-QlLine {
    param([Parameter(Mandatory = $true)][AllowEmptyString()][string]$Message)
    Write-Host $Message
    if ($script:Ctx) { $script:Ctx.Lines.Add($Message) }
}

function Get-QlUtcNow {
    if ($script:Ctx -and $script:Ctx.Simulated) {
        $p = $script:Ctx.Facts.PSObject.Properties['UtcNow']
        if ($p) { return ([datetime]::Parse($p.Value, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal -bor [Globalization.DateTimeStyles]::AssumeUniversal)) }
    }
    return (Get-Date).ToUniversalTime()
}

function Get-QlFact {
    <#
      Membaca satu fakta sistem. Di Windows menjalankan -Probe; dalam simulasi membaca nilai bernama
      sama dari berkas fakta. Fakta yang tidak ada di berkas simulasi = galat (uji harus lengkap).
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Probe
    )
    $ctx = Get-QlContext
    if ($ctx.Simulated) {
        $p = $ctx.Facts.PSObject.Properties[$Name]
        if (-not $p) { throw "SIMULATION_FACT_MISSING $Name" }
        return $p.Value
    }
    try { return (& $Probe) } catch { return $null }
}

function Invoke-QlStep {
    <#
      -Test  : scriptblock, $true bila keadaan sudah sesuai.
      -Change: scriptblock yang mengubah sistem; hanya dijalankan pada -Apply.
      -Gate  : langkah pemeriksaan saja; bila Test gagal, langkah dicatat GAGAL (tanpa perubahan).
      -NoVerify: perubahan tanpa pemeriksaan ulang (hanya untuk pengembalian nilai lama).
      Mengembalikan $true bila sesuai/diubah, $false bila gagal atau baru direncanakan.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$Id,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Test,
        [scriptblock]$Change = $null,
        [switch]$Gate,
        [switch]$NoVerify
    )
    $ctx = Get-QlContext
    if ($ctx.Apply -and $ctx.Failed -gt 0 -and $ctx.RepoRoot) {
        throw "DEPLOY_STOPPED_BEFORE_$Id"
    }
    $ok = $false
    try { $ok = [bool](& $Test) } catch { $ok = $false; $Name = "$Name (pemeriksaan galat: $($_.Exception.Message))" }
    if ($ok) {
        $ctx.Compliant++
        Write-QlLine "[SESUAI]  $Id $Name"
        return $true
    }
    if ($Gate -or -not $Change) {
        $ctx.Failed++
        Write-QlLine "[GAGAL]   $Id $Name"
        return $false
    }
    if (-not $ctx.Apply) {
        $ctx.Planned++
        Write-QlLine "[RENCANA] $Id $Name"
        return $false
    }
    try {
        & $Change
        if ($NoVerify) { $after = $true } else { $after = [bool](& $Test) }
    } catch {
        $ctx.Failed++
        Write-QlLine "[GAGAL]   $Id $Name (perubahan galat: $($_.Exception.Message))"
        return $false
    }
    if ($after) {
        $ctx.Changed++
        Write-QlLine "[UBAH]    $Id $Name"
        Add-QlHistory -Event 'step-applied' -Data @{ id = $Id; name = $Name }
        return $true
    }
    $ctx.Failed++
    Write-QlLine "[GAGAL]   $Id $Name (sesudah perubahan pemeriksaan masih gagal)"
    return $false
}

function Write-QlJsonAtomic {
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)]$Object)
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $tmp = "$Path.tmp-$PID"
    $json = $Object | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($tmp, $json + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

function Read-QlJson {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    return (Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json)
}

function Add-QlHistory {
    <# Riwayat deploy (JSON Lines) di State. Dasar rollback; hanya ditulis pada -Apply. #>
    param([Parameter(Mandatory = $true)][string]$Event, [hashtable]$Data = @{})
    $ctx = Get-QlContext
    if (-not $ctx.Apply) { return }
    $state = $ctx.Config.Paths.State
    if (-not (Test-Path -LiteralPath $state)) { New-Item -ItemType Directory -Force -Path $state | Out-Null }
    $rec = [ordered]@{ utc = (Get-QlUtcNow).ToString('o'); event = $Event; host = $env:COMPUTERNAME }
    foreach ($k in $Data.Keys) { $rec[$k] = $Data[$k] }
    $line = ($rec | ConvertTo-Json -Compress -Depth 6)
    [IO.File]::AppendAllText((Join-QlPath $state 'deploy-history.jsonl'), $line + "`n", (New-Object System.Text.UTF8Encoding($false)))
}

function Get-QlSha256 {
    param([Parameter(Mandatory = $true)][string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Test-QlSha256 {
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)][string]$Expected)
    if (-not $Expected -or $Expected -notmatch '^[0-9a-fA-F]{64}$') { return $false }
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    return ((Get-QlSha256 $Path) -eq $Expected.ToLowerInvariant())
}

function Set-QlPrivateAcl {
    <#
      Pola ACL runbook native: tanpa pewarisan, FullControl untuk user layanan, ditambah
      Administrators dan SYSTEM agar owner tetap bisa memulihkan/membackup. Hanya Windows.
    #>
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)][string]$User)
    $acl = New-Object System.Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $inherit = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    $prop = [System.Security.AccessControl.PropagationFlags]::None
    foreach ($who in @("$env:COMPUTERNAME\$User", 'BUILTIN\Administrators', 'NT AUTHORITY\SYSTEM')) {
        $rule = New-Object System.Security.AccessControl.FileSystemAccessRule($who, 'FullControl', $inherit, $prop, 'Allow')
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Test-QlPrivateAcl {
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)][string]$User)
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $acl = Get-Acl -LiteralPath $Path
    if (-not $acl.AreAccessRulesProtected) { return $false }
    $allowed = @("$env:COMPUTERNAME\$User", 'BUILTIN\Administrators', 'NT AUTHORITY\SYSTEM') | ForEach-Object { $_.ToLowerInvariant() }
    foreach ($r in $acl.Access) {
        if ($allowed -notcontains $r.IdentityReference.Value.ToLowerInvariant()) { return $false }
    }
    return $true
}

function Join-QlPath {
    <# Penggabung path tanpa memeriksa keberadaan drive (Join-Path menolak C: di host uji non-Windows). #>
    param([Parameter(Mandatory = $true)][string]$Path, [Parameter(Mandatory = $true)][string]$Child)
    return [IO.Path]::Combine($Path, $Child)
}

function Get-QlShaShort {
    param([Parameter(Mandatory = $true)][string]$Sha)
    return $Sha.Substring(0, 12)
}

function Get-QlCurrent {
    <# Penunjuk deployment aktif: State\current.json {sha, worktree, venv, deployed_utc}. #>
    $ctx = Get-QlContext
    return (Read-QlJson (Join-QlPath $ctx.Config.Paths.State 'current.json'))
}

function Get-QlClockOffset {
    param([string]$Peer)
    Get-QlFact 'ClockOffsetS' {
        $strip = (w32tm /stripchart "/computer:$Peer" /dataonly /samples:1 2>&1) -join "`n"
        if ($LASTEXITCODE -ne 0) { return $null }
        if ($strip -match ',[ \t]*([+-][0-9]+[.,][0-9]+)s\s*\z') {
            $value = [double]::Parse($Matches[1].Replace(',', '.'), [Globalization.CultureInfo]::InvariantCulture)
            if (-not [double]::IsInfinity($value)) { return $value }
        }
        return $null
    }
}

function Get-QlSeriesBootUtc {
    # Event 12 disimpan Windows sekali per boot, tetap sama sesudah koreksi jam.
    $boot = Get-QlFact 'LastBootUtc' {
        $event12 = Get-WinEvent -FilterHashtable @{
            LogName = 'System'
            ProviderName = 'Microsoft-Windows-Kernel-General'
            Id = 12
        } -MaxEvents 1 -ErrorAction Stop
        if (-not $event12) { return $null }
        $event12.TimeCreated.ToUniversalTime().ToString('o')
    }
    if (-not $boot) { throw 'BOOT_EVENT_12_UNAVAILABLE' }
    return $boot
}

function Get-QlClockStatus {
    param([switch]$StatusOnly)
    <#
      Status jam dari W32Time. Mengembalikan objek {Source, Synced, OffsetS}. OffsetS diambil dari satu
      sampel stripchart ke server NTP pertama; $null bila tidak terukur.
    #>
    $status = Get-QlFact 'W32TimeStatus' {
        $lines = w32tm /query /status 2>$null
        if ($LASTEXITCODE -eq 0) { $lines -join "`n" }
    }
    $source = ''
    if ($status -match '(?m)^[ \t]*Source:[ \t]*([^\r\n]+)') { $source = $Matches[1].Trim() }
    $peers = @($script:Ctx.Config.Time.NtpServers -split '\s+' | ForEach-Object { ($_ -split ',')[0] })
    $leap = 'unknown'
    if ($status -match '(?m)^[ \t]*Leap Indicator:[ \t]*([0-3])(?=[(\s]|$)') { $leap = $Matches[1] }
    $synced = ($peers -contains ($source -split ',')[0]) -and ($leap -in '0','1','2')
    $offset = if (-not $StatusOnly) { Get-QlClockOffset -Peer $peers[0] }
    return [pscustomobject]@{ Source = $source; Leap = $leap; Synced = $synced; OffsetS = $offset }
}

function Complete-QlRun {
    <# Ringkasan dan kode keluar: 0 = sesuai/berhasil, 1 = ada GAGAL, 10 = dry-run dengan rencana perubahan. #>
    param([string]$Title = 'Selesai')
    $ctx = Get-QlContext
    Write-QlLine ''
    Write-QlLine ("{0}: sesuai={1} rencana={2} diubah={3} gagal={4}" -f $Title, $ctx.Compliant, $ctx.Planned, $ctx.Changed, $ctx.Failed)
    if ($ctx.Failed -gt 0) { return 1 }
    if ($ctx.Planned -gt 0) { return 10 }
    return 0
}

Export-ModuleMember -Function *-Ql*
