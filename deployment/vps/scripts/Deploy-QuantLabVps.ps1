<#
.SYNOPSIS
  Provisioning Windows VPS QuantLab. DRY-RUN DEFAULT, idempotent, tanpa kredensial tertanam.

.DESCRIPTION
  Tanpa -Apply skrip hanya membaca keadaan dan mencetak rencana ([SESUAI]/[RENCANA]/[GAGAL]).
  Dengan -Apply (PowerShell "Run as Administrator") hanya langkah yang belum sesuai yang diubah;
  sesudah tiap perubahan keadaan diperiksa ulang. Setiap perubahan dicatat di
  State\deploy-history.jsonl beserta nilai lama (dasar rollback, lihat Remove-QuantLabVps.ps1).

  Yang TIDAK dilakukan skrip ini: membeli/menyewa VPS, memasang atau login MT5, membuat grant OAuth,
  menyalin token, mengunggah data, menjalankan collector, pilot, backtest atau trading.

  Kode keluar: 0 semua sesuai / berhasil, 1 ada langkah GAGAL, 10 dry-run dengan rencana perubahan.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File deployment\vps\scripts\Deploy-QuantLabVps.ps1 -ConfigPath C:\QuantLab\config\vps.config.psd1
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File deployment\vps\scripts\Deploy-QuantLabVps.ps1 -ConfigPath C:\QuantLab\config\vps.config.psd1 -Apply -Only S05,S07
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [switch]$Apply,
    [string[]]$Only = @(),
    [string]$PlanOut = ''
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$Only = @($Only | ForEach-Object { $_ -split ',' })
foreach ($step in $Only) {
    if ($step -notmatch '^S(0[1-9]|1[0-5])$') { throw "UNKNOWN_STEP $step" }
}
$ConfigPath = (Resolve-Path -LiteralPath $ConfigPath).Path
$repoRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$template = Join-Path (Split-Path -Parent $PSScriptRoot) 'config\vps.config.example.psd1'
$ctx = Initialize-QlContext -ConfigPath $ConfigPath -Apply:$Apply -RepoRoot $repoRoot -TemplatePath $template
$cfg = $ctx.Config
$P = $cfg.Paths
$user = $cfg.Account.ServiceUser
$w32Key = 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time'
$wuKey = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
$rdpKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp'
$sha = "$($cfg.Candidate.Sha)"
$validSha = $sha -match '^[0-9a-f]{40}$'
$short = ''; $wt = ''; $venv = ''
if ($validSha) {
    $short = Get-QlShaShort $sha
    $wt = Join-QlPath $P.Worktrees $short
    $venv = Join-QlPath $P.Venvs $short
}

function Want([string]$id) { return ($Only.Count -eq 0) -or ($Only -contains $id) }

if ($Apply -and -not $ctx.Simulated) {
    if (-not $validSha) { throw 'CANDIDATE_SHA_REQUIRED' }
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) { throw 'APPLY_REQUIRES_ADMINISTRATOR' }
}

# ------------------------------------------------------------------ fakta (dibaca ulang tiap pemeriksaan)
function F-OsBuild { [int](Get-QlFact 'OsBuild' { [Environment]::OSVersion.Version.Build }) }
function F-OsArch { "$(Get-QlFact 'OsArch' { $env:PROCESSOR_ARCHITECTURE })" }
function F-OsProductType { [int](Get-QlFact 'OsProductType' { (Get-CimInstance Win32_OperatingSystem).ProductType }) }
function F-Cpu { [int](Get-QlFact 'LogicalCpu' { (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors }) }
function F-RamGiB { [double](Get-QlFact 'RamGiB' { (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB }) }
function F-SysFree { [double](Get-QlFact 'SystemFreeGiB' { (Get-PSDrive ($env:SystemDrive.TrimEnd(':'))).Free / 1GB }) }
function F-DataFree { $l = $P.Data.Substring(0, 1); [double](Get-QlFact 'DataFreeGiB' { $d = Get-PSDrive $l -ErrorAction SilentlyContinue; if ($d) { $d.Free / 1GB } else { -1 } }) }
# Volume data = volume sistem (profil volume tunggal, keputusan owner 19 Des 2026). Dalam simulasi dibaca dari fakta.
function F-DataShared { [bool](Get-QlFact 'DataOnSystemVolume' { $s = "$env:SystemDrive"; ($s.Length -ge 1) -and ($P.Data.Substring(0, 1) -ieq $s.Substring(0, 1)) }) }
function F-DataFs { $l = $P.Data.Substring(0, 1); "$(Get-QlFact 'DataFileSystem' { (Get-Volume -DriveLetter $l -ErrorAction SilentlyContinue).FileSystemType })" }
function F-UserExists { [bool](Get-QlFact 'ServiceUserExists' { [bool](Get-LocalUser -Name $user -ErrorAction SilentlyContinue) }) }
function F-UserIsAdmin { [bool](Get-QlFact 'ServiceUserIsAdmin' { [bool](Get-LocalGroupMember -Group 'Administrators' -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "*\$user" }) }) }
function Get-QlTempDir { if ($env:TEMP) { return $env:TEMP }; return [IO.Path]::GetTempPath() }
function Get-QlServiceUserSid {
    try { $u = Get-LocalUser -Name $user } catch { return '' }
    if ($u -and $u.SID) { return [string]$u.SID.Value }
    return ''
}
function Get-QlBatchRightValue {
    # Nilai SeBatchLogonRight dari kebijakan lokal efektif (secedit /export), '' bila tidak ada.
    $f = Join-QlPath (Get-QlTempDir) ("ql-s04c-export-{0}.inf" -f [guid]::NewGuid().ToString('N'))
    try {
        secedit /export /cfg $f /areas USER_RIGHTS /quiet | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "SECEDIT_EXPORT_FAILED $LASTEXITCODE" }
        $line = @(Get-Content -LiteralPath $f | Where-Object { $_ -match '^\s*SeBatchLogonRight\s*=' }) | Select-Object -First 1
        if (-not $line) { return '' }
        return ($line -split '=', 2)[1].Trim()
    } finally { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }
}
function F-UserBatchRight {
    [bool](Get-QlFact 'ServiceUserHasBatchLogonRight' {
        $sid = Get-QlServiceUserSid
        if (-not $sid) { return $false }
        $entries = @((Get-QlBatchRightValue) -split ',' | ForEach-Object { $_.Trim() })
        # secedit menulis SID dengan bintang; akun yang bisa diresolusi kadang ditulis dengan nama.
        [bool]($entries | Where-Object { $_ -eq "*$sid" -or $_ -eq $user -or $_ -eq "$env:COMPUTERNAME\$user" })
    })
}
function F-Dir([string]$key) {
    $path = $P[$key]
    "$(Get-QlFact "Dir_$key" { if (Test-Path -LiteralPath $path) { if (Test-QlPrivateAcl -Path $path -User $user) { 'private' } else { 'open' } } else { 'missing' } })"
}
function F-Standby {
    [int](Get-QlFact 'StandbyTimeoutAcMin' {
        $o = (powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE 2>$null) -join ' '
        if ($o -match 'Current AC Power Setting Index:\s*0x([0-9a-fA-F]+)') { [Convert]::ToInt32($Matches[1], 16) / 60 } else { -1 }
    })
}
function F-Hibernate { [bool](Get-QlFact 'HibernateEnabled' { (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power' -Name HibernateEnabled -ErrorAction SilentlyContinue).HibernateEnabled -eq 1 }) }
function F-W32Start { "$(Get-QlFact 'W32TimeStartType' { (Get-Service w32time).StartType.ToString() })" }
function F-W32Delayed { [bool](Get-QlFact 'W32TimeDelayedStart' { (Get-ItemProperty $w32Key -Name DelayedAutostart -ErrorAction SilentlyContinue).DelayedAutostart -eq 1 }) }
function F-W32Ntp { "$(Get-QlFact 'W32TimeNtpServer' { (Get-ItemProperty "$w32Key\Parameters" -Name NtpServer).NtpServer })" }
function F-W32Type { "$(Get-QlFact 'W32TimeType' { (Get-ItemProperty "$w32Key\Parameters" -Name Type).Type })" }
function F-W32Poll { [int](Get-QlFact 'W32TimeSpecialPollInterval' { (Get-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name SpecialPollInterval).SpecialPollInterval }) }
function F-W32Backoff { [int](Get-QlFact 'W32TimeResolvePeerBackoffMinutes' { (Get-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name ResolvePeerBackoffMinutes).ResolvePeerBackoffMinutes }) }
function F-Vmic { [bool](Get-QlFact 'VmIcTimeProviderEnabled' { (Get-ItemProperty "$w32Key\TimeProviders\VMICTimeProvider" -Name Enabled -ErrorAction SilentlyContinue).Enabled -eq 1 }) }
function F-WuAu { "$(Get-QlFact 'WuAUOptions' { (Get-ItemProperty $wuKey -Name AUOptions -ErrorAction SilentlyContinue).AUOptions })" }
function F-WuNoReboot { "$(Get-QlFact 'WuNoAutoReboot' { (Get-ItemProperty $wuKey -Name NoAutoRebootWithLoggedOnUsers -ErrorAction SilentlyContinue).NoAutoRebootWithLoggedOnUsers })" }
function F-Nla { "$(Get-QlFact 'RdpNla' { (Get-ItemProperty $rdpKey -Name UserAuthentication).UserAuthentication })" }
function F-DashboardRules {
    @(Get-QlFact 'InboundDashboardRules' {
        @(Get-NetFirewallPortFilter -Protocol TCP -ErrorAction SilentlyContinue | Where-Object { @('3000', '8000') -contains "$($_.LocalPort)" } |
            Get-NetFirewallRule | Where-Object { $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' -and $_.Action -eq 'Allow' } | ForEach-Object { $_.DisplayName })
    })
}
function F-PyVer {
    $pyExe = Join-QlPath $P.Python 'python.exe'
    "$(Get-QlFact 'PythonVersion' { if (Test-Path -LiteralPath $pyExe) { (& $pyExe -c "import sys, platform; print(sys.version.split()[0], platform.machine())").Trim() } else { '' } })"
}
function F-NodeVer {
    $nodeExe = Join-QlPath $cfg.Node.InstallDir 'node.exe'
    "$(Get-QlFact 'NodeVersion' { if (Test-Path -LiteralPath $nodeExe) { (& $nodeExe --version).Trim() } else { '' } })"
}
function F-GitVer { "$(Get-QlFact 'GitVersion' { $o = (git --version 2>$null); if ($o -match '(\d+\.\d+\.\d+)') { $Matches[1] } else { '' } })" }
function F-Head { "$(Get-QlFact 'WorktreeHead' { if (Test-Path -LiteralPath (Join-QlPath $wt '.git')) { (git -C $wt rev-parse HEAD 2>$null).Trim() } else { '' } })" }
function F-Dirty { [bool](Get-QlFact 'WorktreeDirty' { if (Test-Path -LiteralPath (Join-QlPath $wt '.git')) { [bool](git -C $wt status --porcelain --untracked-files=no 2>$null) } else { $false } }) }
function F-Venv {
    $vpy = Join-QlPath $venv 'Scripts\python.exe'
    $lock = Join-QlPath $wt $cfg.Python.Lock
    "$(Get-QlFact 'VenvState' {
        if (-not (Test-Path -LiteralPath $vpy)) { 'missing' }
        else {
            $v = (& $vpy -c "import sys, platform; print(sys.version.split()[0], platform.machine())").Trim()
            & $vpy -m pip check --disable-pip-version-check | Out-Null
            $chk = $LASTEXITCODE
            $marker = Join-QlPath $venv 'quantlab-lock.sha256'
            $lockOk = (Test-Path -LiteralPath $marker) -and (Test-Path -LiteralPath $lock) -and ((Get-Content -LiteralPath $marker -Raw).Trim() -eq (Get-QlSha256 $lock))
            if ($v -eq "$($cfg.Python.Version) AMD64" -and $chk -eq 0 -and $lockOk) { 'ok' } else { "stale(py=$v pipcheck=$chk lock=$lockOk)" }
        }
    })"
}
function F-Current { "$(Get-QlFact 'CurrentPointerSha' { $c = Get-QlCurrent; if ($c) { $c.sha } else { '' } })" }
function F-Mt5Sig {
    $term = Join-QlPath $cfg.Mt5.InstallDir 'terminal64.exe'
    "$(Get-QlFact 'Mt5Signature' { if (Test-Path -LiteralPath $term) { $s = Get-AuthenticodeSignature -LiteralPath $term; "$($s.Status)|$($s.SignerCertificate.Subject)" } else { 'missing' } })"
}
function F-Mt5Ver {
    $term = Join-QlPath $cfg.Mt5.InstallDir 'terminal64.exe'
    "$(Get-QlFact 'Mt5FileVersion' { if (Test-Path -LiteralPath $term) { (Get-Item -LiteralPath $term).VersionInfo.FileVersion } else { '' } })"
}
function F-Task([string]$tn) {
    "$(Get-QlFact "Task_$tn" {
        $x = Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName $tn -ErrorAction SilentlyContinue
        if (-not $x) { return 'missing' }
        if (@($x.Actions).Count -ne 1 -or $x.Actions[0].Execute -ne $exe -or
            "$($x.Actions[0].Arguments)" -ne $t.Args -or $x.Actions[0].WorkingDirectory -ne $wd) { return 'stale' }
        if ("$($x.State)" -eq 'Disabled') { 'disabled' } else { 'enabled' }
    })"
}

# ------------------------------------------------------------------ S01-S03 pemeriksaan host (gate)
if (Want 'S01') {
    Invoke-QlStep -Gate -Id 'S01' -Name ("OS Windows Server x64: build {0} (diizinkan {1}), arch {2}, ProductType {3} (3 = server)" -f (F-OsBuild), ($cfg.Requirements.AllowedOsBuilds -join '/'), (F-OsArch), (F-OsProductType)) -Test {
        ($cfg.Requirements.AllowedOsBuilds -contains (F-OsBuild)) -and ((F-OsArch) -eq 'AMD64') -and ((F-OsProductType) -eq 3)
    } | Out-Null
}
if (Want 'S02') {
    # Keputusan owner 19 Des 2026 (log v2.02): jumlah core bukan lagi syarat kelayakan. Kelayakan CPU diputuskan
    # L8/DC-IQA-01 di host ini (V3, deadline 150 ms dan idle 0/30 tidak berubah). Lantai 2 CPU logis tetap, karena
    # profil beban L8 memakai burner CPU/2 (L1) dan CPU-1 (L2); di 1 CPU profil L2 tidak punya burner.
    $cpuFloor = [math]::Max(2, [int]$cfg.Requirements.MinLogicalCpu)
    Invoke-QlStep -Gate -Id 'S02' -Name ("sumber daya: {0} CPU logis (lantai {1}; kelayakan CPU diputuskan L8 di host ini), RAM {2:N1} GiB (min {3})" -f (F-Cpu), $cpuFloor, (F-RamGiB), $cfg.Requirements.MinRamGiB) -Test {
        ((F-Cpu) -ge $cpuFloor) -and ((F-RamGiB) -ge $cfg.Requirements.MinRamGiB)
    } | Out-Null
    Write-QlLine '[INFO]    S02 jumlah CPU bukan bukti kelayakan: L8/DC-IQA-01 (V3: deadline 150 ms, idle 0/30) wajib lulus di host ini sebelum collector atau pilot.'
}
if (Want 'S03') {
    if (F-DataShared) {
        # Profil volume tunggal: data berupa folder di volume sistem. Ambang sistem dan data TIDAK dijumlahkan:
        # MinDataFreeGiB adalah ruang bebas total yang dibutuhkan volume itu, termasuk cadangan model 20 GiB yang
        # di volume tunggal sama dengan titik henti collector (Collector.MinFreeMiB) dan CRIT sistem.
        $H = $cfg.Health
        $stopGiB = [double]$cfg.Collector.MinFreeMiB / 1024
        Invoke-QlStep -Gate -Id 'S03' -Name ("ruang volume tunggal: folder data {0} di volume sistem, bebas {1:N1} GiB (min sistem {2}, min data {3}; tidak dijumlahkan), FS {4} (wajib NTFS lokal)" -f $P.Data, (F-SysFree), $cfg.Requirements.MinSystemFreeGiB, $cfg.Requirements.MinDataFreeGiB, (F-DataFs)) -Test {
            ((F-SysFree) -ge $cfg.Requirements.MinSystemFreeGiB) -and ((F-SysFree) -ge $cfg.Requirements.MinDataFreeGiB) -and ((F-DataFs) -eq 'NTFS')
        } | Out-Null
        Invoke-QlStep -Gate -Id 'S03b' -Name ("alarm volume tunggal: WARN data {0} < min data {1}; CRIT data {2} < WARN; CRIT data > henti collector {3:N0} GiB >= CRIT sistem {4}" -f $H.WarnDataFreeGiB, $cfg.Requirements.MinDataFreeGiB, $H.CritDataFreeGiB, $stopGiB, $H.CritSystemFreeGiB) -Test {
            ([double]$H.WarnDataFreeGiB -lt [double]$cfg.Requirements.MinDataFreeGiB) -and
            ([double]$H.CritDataFreeGiB -lt [double]$H.WarnDataFreeGiB) -and
            ([double]$H.CritDataFreeGiB -gt $stopGiB) -and
            ($stopGiB -ge [double]$H.CritSystemFreeGiB)
        } | Out-Null
    } else {
        Invoke-QlStep -Gate -Id 'S03' -Name ("ruang: sistem {0:N1} GiB (min {1}); volume data {2}: {3:N1} GiB (min {4}), FS {5} (wajib NTFS lokal)" -f (F-SysFree), $cfg.Requirements.MinSystemFreeGiB, $P.Data.Substring(0, 1), (F-DataFree), $cfg.Requirements.MinDataFreeGiB, (F-DataFs)) -Test {
            ((F-SysFree) -ge $cfg.Requirements.MinSystemFreeGiB) -and ((F-DataFree) -ge $cfg.Requirements.MinDataFreeGiB) -and ((F-DataFs) -eq 'NTFS')
        } | Out-Null
    }
}

# ------------------------------------------------------------------ S04 user layanan non-admin
if (Want 'S04') {
    Invoke-QlStep -Id 'S04' -Name "user lokal '$user' ada (sekarang $(F-UserExists))" -Test { F-UserExists } -Change {
        $pw = Read-Host -AsSecureString "Password baru untuk user lokal '$user' (diketik owner, tidak disimpan skrip)"
        New-LocalUser -Name $user -Password $pw -AccountNeverExpires -Description 'QuantLab service user (Paket C)' | Out-Null
        Add-LocalGroupMember -Group 'Remote Desktop Users' -Member $user
        Add-QlHistory -Event 'user-created' -Data @{ user = $user }
    } | Out-Null
    Invoke-QlStep -Gate -Id 'S04b' -Name "user '$user' BUKAN anggota Administrators" -Test { -not (F-UserIsAdmin) } | Out-Null
    # DEPLOY-S15-01: tugas S4U (S15) butuh hak "Log on as a batch job". Hanya hak itu yang ditulis
    # (SID lama dipertahankan); keanggotaan grup tidak diubah.
    Invoke-QlStep -Id 'S04c' -Name "user '$user' punya hak SeBatchLogonRight (Log on as a batch job) untuk tugas S4U (sekarang $(F-UserBatchRight))" -Test { F-UserBatchRight } -Change {
        $sid = Get-QlServiceUserSid
        if (-not $sid) { throw "SERVICE_USER_SID_NOT_FOUND $user" }
        $id = [guid]::NewGuid().ToString('N')
        $inf = Join-QlPath (Get-QlTempDir) "ql-s04c-$id.inf"
        $db = Join-QlPath (Get-QlTempDir) "ql-s04c-$id.sdb"
        try {
            $value = Get-QlBatchRightValue
            $sids = @()
            if ($value) { $sids = @($value -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }
            if ($sids -notcontains "*$sid") { $sids += "*$sid" }
            $lines = @('[Unicode]', 'Unicode=yes', '[Version]', 'signature="$CHICAGO$"', 'Revision=1', '[Privilege Rights]',
                ('SeBatchLogonRight = {0}' -f ($sids -join ',')))
            Set-Content -LiteralPath $inf -Value $lines -Encoding Unicode
            secedit /configure /db $db /cfg $inf /areas USER_RIGHTS /quiet | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "SECEDIT_CONFIGURE_FAILED $LASTEXITCODE" }
        } finally {
            Remove-Item -LiteralPath $inf, $db, ($db -replace '\.sdb$', '.jfm') -Force -ErrorAction SilentlyContinue
        }
        Add-QlHistory -Event 'batch-right-granted' -Data @{ user = $user; sid = $sid }
    } | Out-Null
}

# ------------------------------------------------------------------ S05 folder + ACL privat
if (Want 'S05') {
    foreach ($key in @('Root', 'Repo', 'Worktrees', 'Venvs', 'Python', 'Downloads', 'State', 'Logs', 'Evidence', 'Data')) {
        $k = $key
        Invoke-QlStep -Id 'S05' -Name ("folder {0} = {1} dengan ACL privat (sekarang {2})" -f $k, $P[$k], (F-Dir $k)) -Test { (F-Dir $k) -eq 'private' } -Change {
            if (-not (Test-Path -LiteralPath $P[$k])) { New-Item -ItemType Directory -Force -Path $P[$k] | Out-Null }
            Set-QlPrivateAcl -Path $P[$k] -User $user
            Add-QlHistory -Event 'dir-private' -Data @{ path = $P[$k] }
        } | Out-Null
    }
}

# ------------------------------------------------------------------ S06 daya: tanpa sleep/hibernate
if (Want 'S06') {
    Invoke-QlStep -Id 'S06' -Name ("daya: standby AC {0} menit (target 0), hibernate {1} (target False)" -f (F-Standby), (F-Hibernate)) -Test { ((F-Standby) -eq 0) -and (-not (F-Hibernate)) } -Change {
        Add-QlHistory -Event 'previous-value' -Data @{ id = 'S06'; standby_ac_min = (F-Standby); hibernate = (F-Hibernate) }
        powercfg /change standby-timeout-ac 0 | Out-Null
        powercfg /hibernate off | Out-Null
    } | Out-Null
}

# ------------------------------------------------------------------ S07 jam: W32Time (B22)
if (Want 'S07') {
    # Automatic, bukan Delayed: CLK-BOOT-01 (15 Des) menunjukkan Delayed + backoff 15 menit memperlambat sinkron.
    Invoke-QlStep -Id 'S07' -Name ("W32Time StartType {0}, delayed={1} (target Automatic, tidak delayed)" -f (F-W32Start), (F-W32Delayed)) -Test { ((F-W32Start) -eq 'Automatic') -and (-not (F-W32Delayed)) } -Change {
        Add-QlHistory -Event 'previous-value' -Data @{ id = 'S07'; start_type = (F-W32Start); delayed = (F-W32Delayed) }
        Set-Service w32time -StartupType Automatic
        Set-ItemProperty $w32Key -Name DelayedAutostart -Value 0 -Type DWord
        Start-Service w32time
    } | Out-Null
    Invoke-QlStep -Id 'S07b' -Name ("W32Time Type={0} NtpServer='{1}' SpecialPollInterval={2} (target NTP / '{3}' / {4})" -f (F-W32Type), (F-W32Ntp), (F-W32Poll), $cfg.Time.NtpServers, $cfg.Time.SpecialPollInterval) -Test {
        ((F-W32Type) -eq 'NTP') -and ((F-W32Ntp) -eq $cfg.Time.NtpServers) -and ((F-W32Poll) -eq $cfg.Time.SpecialPollInterval)
    } -Change {
        Add-QlHistory -Event 'previous-value' -Data @{ id = 'S07b'; type = (F-W32Type); ntp_server = (F-W32Ntp); special_poll_interval = (F-W32Poll) }
        w32tm /config "/manualpeerlist:$($cfg.Time.NtpServers)" /syncfromflags:manual /update | Out-Null
        Set-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name SpecialPollInterval -Value $cfg.Time.SpecialPollInterval -Type DWord
        Restart-Service w32time
    } | Out-Null
    if (F-Vmic) { Write-QlLine '[INFO]    S07 VMICTimeProvider (jam hypervisor) aktif. Tidak diubah otomatis; hasil V1 menentukan perlu tidaknya keputusan owner.' }
    if ($cfg.Time.ApplyBootTuning) {
        Invoke-QlStep -Id 'S07c' -Name ("CLK-BOOT-01 ResolvePeerBackoffMinutes {0} (target {1}; diizinkan ApplyBootTuning)" -f (F-W32Backoff), $cfg.Time.ResolvePeerBackoffMinutes) -Test { (F-W32Backoff) -eq $cfg.Time.ResolvePeerBackoffMinutes } -Change {
            Add-QlHistory -Event 'previous-value' -Data @{ id = 'S07c'; resolve_peer_backoff_minutes = (F-W32Backoff) }
            Set-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name ResolvePeerBackoffMinutes -Value $cfg.Time.ResolvePeerBackoffMinutes -Type DWord
            Set-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name ResolvePeerBackoffMaxTimes -Value $cfg.Time.ResolvePeerBackoffMaxTimes -Type DWord
            Restart-Service w32time
        } | Out-Null
    }
}

# ------------------------------------------------------------------ S08 Windows Update tanpa reboot otomatis
if (Want 'S08') {
    Invoke-QlStep -Id 'S08' -Name ("Windows Update AUOptions='{0}' NoAutoRebootWithLoggedOnUsers='{1}' (target {2}/{3}; pasang manual di jendela Sabtu)" -f (F-WuAu), (F-WuNoReboot), $cfg.WindowsUpdate.AUOptions, $cfg.WindowsUpdate.NoAutoRebootWithLoggedOnUsers) -Test {
        ((F-WuAu) -eq "$($cfg.WindowsUpdate.AUOptions)") -and ((F-WuNoReboot) -eq "$($cfg.WindowsUpdate.NoAutoRebootWithLoggedOnUsers)")
    } -Change {
        Add-QlHistory -Event 'previous-value' -Data @{ id = 'S08'; au_options = (F-WuAu); no_auto_reboot = (F-WuNoReboot) }
        if (-not (Test-Path $wuKey)) { New-Item -Path $wuKey -Force | Out-Null }
        Set-ItemProperty $wuKey -Name AUOptions -Value $cfg.WindowsUpdate.AUOptions -Type DWord
        Set-ItemProperty $wuKey -Name NoAutoRebootWithLoggedOnUsers -Value $cfg.WindowsUpdate.NoAutoRebootWithLoggedOnUsers -Type DWord
    } | Out-Null
}

# ------------------------------------------------------------------ S09 RDP NLA; dashboard tidak terbuka
if (Want 'S09') {
    Invoke-QlStep -Id 'S09' -Name ("RDP Network Level Authentication aktif (sekarang '{0}')" -f (F-Nla)) -Test { (F-Nla) -eq '1' } -Change {
        Add-QlHistory -Event 'previous-value' -Data @{ id = 'S09'; rdp_nla = (F-Nla) }
        Set-ItemProperty $rdpKey -Name UserAuthentication -Value 1 -Type DWord
    } | Out-Null
    Invoke-QlStep -Gate -Id 'S09b' -Name ("tidak ada aturan firewall inbound untuk dashboard 3000/8000 (ditemukan: '{0}'); dashboard hanya loopback" -f ((F-DashboardRules) -join ', ')) -Test { @(F-DashboardRules).Count -eq 0 } | Out-Null
}

# ------------------------------------------------------------------ S10 Python 3.12.10 terpatok hash
if (Want 'S10') {
    $want = "$($cfg.Python.Version) AMD64"
    Invoke-QlStep -Id 'S10' -Name ("Python '{0}' di {1} (sekarang '{2}'); paket NuGet SHA-256 {3}" -f $want, $P.Python, (F-PyVer), $cfg.Python.Sha256) -Test { (F-PyVer) -eq $want } -Change {
        $pkg = Join-QlPath $P.Downloads ('python.{0}.nupkg' -f $cfg.Python.Version)
        if (-not (Test-QlSha256 -Path $pkg -Expected $cfg.Python.Sha256)) {
            Invoke-WebRequest -Uri $cfg.Python.Url -OutFile $pkg -UseBasicParsing
        }
        if (-not (Test-QlSha256 -Path $pkg -Expected $cfg.Python.Sha256)) { throw 'PYTHON_PACKAGE_HASH_MISMATCH (berkas dibiarkan untuk diperiksa)' }
        $stage = Join-QlPath $P.Downloads ("python-stage-{0}" -f $PID)
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($pkg, $stage)
        Copy-Item -Path (Join-QlPath $stage 'tools\*') -Destination $P.Python -Recurse -Force
        Remove-Item -LiteralPath $stage -Recurse -Force
        Add-QlHistory -Event 'python-installed' -Data @{ version = $cfg.Python.Version; sha256 = $cfg.Python.Sha256 }
    } | Out-Null
}

# ------------------------------------------------------------------ S10b Node.js portabel terpatok hash
if (Want 'S10') {
    $wantNode = "v$($cfg.Node.Version)"
    Invoke-QlStep -Id 'S10b' -Name ("Node.js '{0}' di {1} (sekarang '{2}'); zip resmi SHA-256 {3}; untuk build dist suite penuh V3" -f $wantNode, $cfg.Node.InstallDir, (F-NodeVer), $cfg.Node.Sha256) -Test { (F-NodeVer) -eq $wantNode } -Change {
        $zip = Join-QlPath $P.Downloads ('node-v{0}-win-x64.zip' -f $cfg.Node.Version)
        if (-not (Test-QlSha256 -Path $zip -Expected $cfg.Node.Sha256)) {
            Invoke-WebRequest -Uri $cfg.Node.Url -OutFile $zip -UseBasicParsing
        }
        if (-not (Test-QlSha256 -Path $zip -Expected $cfg.Node.Sha256)) { throw 'NODE_ZIP_HASH_MISMATCH (berkas dibiarkan untuk diperiksa)' }
        $stage = Join-QlPath $P.Downloads ("node-stage-{0}" -f $PID)
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $stage)
        New-Item -ItemType Directory -Force -Path $cfg.Node.InstallDir | Out-Null
        Copy-Item -Path (Join-QlPath $stage ('node-v{0}-win-x64\*' -f $cfg.Node.Version)) -Destination $cfg.Node.InstallDir -Recurse -Force
        Remove-Item -LiteralPath $stage -Recurse -Force
        Add-QlHistory -Event 'node-installed' -Data @{ version = $cfg.Node.Version; sha256 = $cfg.Node.Sha256 }
    } | Out-Null
}

# ------------------------------------------------------------------ S11 Git
if (Want 'S11') {
    $gitOk = { $v = F-GitVer; ($v -ne '') -and ([version]$v -ge [version]$cfg.Git.MinVersion) }
    if ($cfg.Git.InstallerFile) {
        Invoke-QlStep -Id 'S11' -Name ("Git >= {0} (sekarang '{1}'); installer {2} terverifikasi SHA-256" -f $cfg.Git.MinVersion, (F-GitVer), $cfg.Git.InstallerFile) -Test $gitOk -Change {
            $inst = Join-QlPath $P.Downloads $cfg.Git.InstallerFile
            if (-not (Test-QlSha256 -Path $inst -Expected $cfg.Git.InstallerSha256)) { throw 'GIT_INSTALLER_HASH_MISMATCH_OR_MISSING' }
            $p = Start-Process -FilePath $inst -ArgumentList '/VERYSILENT', '/NORESTART', '/NOCANCEL', '/SP-' -Wait -PassThru
            if ($p.ExitCode -ne 0) { throw "GIT_INSTALL_EXIT_$($p.ExitCode)" }
            $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
            Add-QlHistory -Event 'git-installed' -Data @{ installer_sha256 = $cfg.Git.InstallerSha256 }
        } | Out-Null
    } else {
        Invoke-QlStep -Gate -Id 'S11' -Name ("Git >= {0} terpasang (sekarang '{1}'); bila belum, pasang manual dengan verifikasi SHA-256" -f $cfg.Git.MinVersion, (F-GitVer)) -Test $gitOk | Out-Null
    }
}

# ------------------------------------------------------------------ S12-S13 worktree + venv per SHA
if (((Want 'S12') -or (Want 'S13')) -and -not $validSha) {
    Invoke-QlStep -Gate -Id 'S12' -Name 'Candidate.Sha berisi SHA40 yang dipatok owner (kosong = worktree, venv dan tugas tidak dibuat)' -Test { $false } | Out-Null
}
if ((Want 'S12') -and $validSha) {
    Invoke-QlStep -Id 'S12' -Name ("worktree terlepas {0} pada {1}, bersih (HEAD sekarang '{2}', kotor={3})" -f $wt, $short, (F-Head), (F-Dirty)) -Test { ((F-Head) -eq $sha) -and (-not (F-Dirty)) } -Change {
        if (F-Dirty) { throw 'WORKTREE_DIRTY_REFUSED (tidak ditimpa; periksa manual)' }
        if (-not (Test-Path -LiteralPath (Join-QlPath $P.Repo 'HEAD'))) {
            # core.autocrlf=false: WIN-PIN-01, checkout CRLF menggagalkan pin protokol riset.
            git -c core.autocrlf=false clone --bare $cfg.Candidate.Remote $P.Repo
            if ($LASTEXITCODE -ne 0) { throw 'GIT_CLONE_FAILED' }
            git -C $P.Repo config core.autocrlf false
        }
        git -C $P.Repo fetch origin $cfg.Candidate.FetchRef
        if ($LASTEXITCODE -ne 0) { throw 'GIT_FETCH_FAILED' }
        git -C $P.Repo cat-file -e "$sha^{commit}"
        if ($LASTEXITCODE -ne 0) { throw 'CANDIDATE_SHA_NOT_FOUND_AFTER_FETCH' }
        if (-not (Test-Path -LiteralPath $wt)) {
            git -C $P.Repo worktree add --detach $wt $sha
            if ($LASTEXITCODE -ne 0) { throw 'GIT_WORKTREE_ADD_FAILED' }
        }
        Add-QlHistory -Event 'worktree-added' -Data @{ sha = $sha; worktree = $wt }
    } | Out-Null
}
if ((Want 'S13') -and $validSha) {
    Invoke-QlStep -Id 'S13' -Name ("venv {0} dari lock ber-hash, pip check bersih (sekarang {1})" -f $venv, (F-Venv)) -Test { (F-Venv) -eq 'ok' } -Change {
        $vpy = Join-QlPath $venv 'Scripts\python.exe'
        $lock = Join-QlPath $wt $cfg.Python.Lock
        if (-not (Test-Path -LiteralPath $lock)) { throw 'LOCK_FILE_MISSING_IN_WORKTREE (kandidat harus memuat deployment/vps)' }
        $base = Join-QlPath $P.Python 'python.exe'
        if (-not (Test-Path -LiteralPath $vpy)) { & $base -m venv $venv; if ($LASTEXITCODE -ne 0) { throw 'VENV_CREATE_FAILED' } }
        & $vpy -m pip install --disable-pip-version-check --require-hashes --no-deps --only-binary=:all: -r $lock
        if ($LASTEXITCODE -ne 0) { throw 'PIP_INSTALL_FAILED' }
        & $vpy -m pip check --disable-pip-version-check
        if ($LASTEXITCODE -ne 0) { throw 'PIP_CHECK_FAILED' }
        (& $vpy -m pip freeze --all) | Set-Content -LiteralPath (Join-QlPath $P.Evidence ("pip-freeze-{0}.txt" -f $short)) -Encoding ASCII
        [IO.File]::WriteAllText((Join-QlPath $venv 'quantlab-lock.sha256'), (Get-QlSha256 $lock), (New-Object System.Text.UTF8Encoding($false)))
        Add-QlHistory -Event 'venv-installed' -Data @{ sha = $sha; venv = $venv; lock_sha256 = (Get-QlSha256 $lock) }
    } | Out-Null
    Invoke-QlStep -Id 'S13b' -Name ("penunjuk State\current.json = {0} (sekarang '{1}'); SHA berubah = mandat collector lama tidak berlaku" -f $short, (F-Current)) -Test { (F-Current) -eq $sha } -Change {
        $prev = Get-QlCurrent
        $prevSha = ''; if ($prev) { $prevSha = $prev.sha }
        Add-QlHistory -Event 'current-switched' -Data @{ previous = $prevSha; next = $sha }
        Write-QlJsonAtomic -Path (Join-QlPath $P.State 'current.json') -Object ([ordered]@{ sha = $sha; worktree = $wt; venv = $venv; deployed_utc = (Get-QlUtcNow).ToString('o') })
    } | Out-Null
}

# ------------------------------------------------------------------ S14 MT5 (dipasang owner, hanya diverifikasi)
if (Want 'S14') {
    Invoke-QlStep -Gate -Id 'S14' -Name ("MT5 terminal64.exe di {0}, tanda tangan valid oleh {1} (sekarang '{2}', versi '{3}'). Instal + login demo oleh owner" -f $cfg.Mt5.InstallDir, $cfg.Mt5.ExpectedSigner, (F-Mt5Sig), (F-Mt5Ver)) -Test {
        $s = F-Mt5Sig
        ($s -like 'Valid|*') -and ($s -like "*$($cfg.Mt5.ExpectedSigner)*")
    } | Out-Null
}

# ------------------------------------------------------------------ S15 tugas terjadwal
$batchReady = $true
# DEPLOY-S15-02: Administrator mendaftarkan S4U untuk akun lain.
# https://learn.microsoft.com/windows/win32/taskschd/security-contexts-for-running-tasks
function Register-QlS4uTask($TaskName, $Definition, $Account) {
    if ($TaskName -notin @('Health', 'LogRotate')) { throw 'S15_UNEXPECTED_TASK' }
    $xmlText = Export-ScheduledTask -InputObject $Definition -ErrorAction Stop
    $identity = ([xml]$xmlText).Task.Principals.Principal
    if ($identity.LogonType -ne 'S4U' -or $identity.RunLevel -ne 'LeastPrivilege') {
        throw 'S15_EXPECTED_S4U_LIMITED'
    }
    $scheduler = New-Object -ComObject 'Schedule.Service'
    $scheduler.Connect()
    $root = $scheduler.GetFolder('\')
    $secret = Read-Host -AsSecureString "S15 $TaskName - password lokal $Account (owner, hanya untuk registrasi S4U)"
    try {
        if (-not $secret -or $secret.Length -eq 0) { throw 'S15_PASSWORD_REQUIRED' }
        try {
            # TASK_CREATE_OR_UPDATE = 6 (setara -Force), TASK_LOGON_S4U = 2.
            # COM memerlukan BSTR. Jangan simpan plaintext atau teruskan pesan galat mentah.
            $root.RegisterTask("\QuantLab\$TaskName", $xmlText, 6, $Account,
                ([pscredential]::new($Account, $secret)).GetNetworkCredential().Password, 2, $null) | Out-Null
        } catch {
            throw ('S15_S4U_REGISTRATION_FAILED 0x{0:X8}' -f $_.Exception.GetBaseException().HResult)
        }
    } finally {
        if ($null -ne $secret) { $secret.Dispose() }
    }
}

if ((Want 'S15') -and $validSha) {
    if ($Apply -and ((F-Current) -ne $sha -or (F-Head) -ne $sha -or (F-Dirty) -or (F-Venv) -ne 'ok')) {
        throw 'TASK_TARGET_NOT_READY'
    }
    # DEPLOY-S15-01: hak batch diperlukan saat tugas S4U dijalankan.
    # Periksa sebelum registrasi pertama, supaya tidak ada tugas yang terdaftar sebagian.
    if ($Apply) {
        $batchReady = Invoke-QlStep -Gate -Id 'S15' -Name "user '$user' punya SeBatchLogonRight untuk tugas S4U Health/LogRotate (bila belum: -Apply -Only S04 untuk S04c; DEPLOY-S15-01)" -Test { F-UserBatchRight }
    }
}
if ((Want 'S15') -and $validSha -and $batchReady) {
    $scripts = Join-QlPath $wt 'deployment\vps\scripts'
    $ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $common = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File'
    $tasks = @(
        @{ Name = 'Health'; Args = "$common `"$scripts\Watch-QuantLabHealth.ps1`" -ConfigPath `"$ConfigPath`""; Kind = 'Repeat'; Logon = 'S4U'; Enabled = $true },
        @{ Name = 'LogRotate'; Args = "$common `"$scripts\Invoke-QuantLabLogRotation.ps1`" -ConfigPath `"$ConfigPath`" -Apply"; Kind = 'Daily'; Logon = 'S4U'; Enabled = $true },
        @{ Name = 'Collector'; Args = "$common `"$scripts\Start-QuantLabCollector.ps1`" -ConfigPath `"$ConfigPath`" -Apply"; Kind = 'AtLogon'; Logon = 'Interactive'; Enabled = [bool]$cfg.Collector.Enabled },
        @{ Name = 'MT5Terminal'; Args = ''; Kind = 'AtLogon'; Logon = 'Interactive'; Enabled = [bool]$cfg.Mt5.AutoStart }
    )
    foreach ($task in $tasks) {
        $t = $task
        $exe = $ps
        $wd = $P.Root
        if ($t.Name -eq 'MT5Terminal') {
            $wd = $cfg.Mt5.InstallDir
            $exe = Join-QlPath $wd 'terminal64.exe'
            if ($cfg.Mt5.Portable) { $t.Args = '/portable' }
        }
        $want = 'disabled'; if ($t.Enabled) { $want = 'enabled' }
        Invoke-QlStep -Id 'S15' -Name ("tugas \QuantLab\{0} ({1}, logon {2}) = {3} (sekarang {4})" -f $t.Name, $t.Kind, $t.Logon, $want, (F-Task $t.Name)) -Test { (F-Task $t.Name) -eq $want } -Change {
            $action = New-ScheduledTaskAction -Execute $exe -Argument $t.Args -WorkingDirectory $wd
            switch ($t.Kind) {
                'Repeat' { $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $cfg.Health.IntervalMinutes) }
                'Daily' { $trigger = New-ScheduledTaskTrigger -Daily -At '00:15' }
                'AtLogon' { $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:COMPUTERNAME\$user"; $trigger.Delay = 'PT2M' }
            }
            $logonType = 'S4U'; if ($t.Logon -eq 'Interactive') { $logonType = 'Interactive' }
            $principal = New-ScheduledTaskPrincipal -UserId "$env:COMPUTERNAME\$user" -LogonType $logonType -RunLevel Limited
            # Satu instans. Collector/terminal tanpa batas waktu; tugas pendek dibatasi 15 menit.
            $limit = New-TimeSpan -Minutes 15
            if ($t.Kind -eq 'AtLogon') { $limit = New-TimeSpan -Seconds 0 }
            $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit $limit -StartWhenAvailable -DontStopOnIdleEnd -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
            if ($t.Name -eq 'Collector') {
                # Restart terbatas. Pembungkus menolak dengan exit 0 bila latch HALT, mandat atau jam tidak sah,
                # sehingga restart Task Scheduler tidak pernah melewati gate keselamatan.
                $settings.RestartCount = 3
                $settings.RestartInterval = 'PT5M'
            }
            $settings.Enabled = $t.Enabled
            if ($logonType -eq 'S4U') {
                $definition = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings
                Register-QlS4uTask -TaskName $t.Name -Definition $definition -Account "$env:COMPUTERNAME\$user"
            } else {
                Register-ScheduledTask -TaskPath '\QuantLab\' -TaskName $t.Name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
            }
            Add-QlHistory -Event 'task-registered' -Data @{ task = $t.Name; enabled = $t.Enabled }
        } | Out-Null
    }
}

$code = Complete-QlRun -Title 'Deploy'
if ($PlanOut) { $ctx.Lines | Out-File -LiteralPath $PlanOut -Encoding utf8 }
if ($Apply) { Add-QlHistory -Event 'deploy-finished' -Data @{ exit = $code; changed = $ctx.Changed; failed = $ctx.Failed } }
exit $code
