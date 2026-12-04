Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-PlainPath([string]$Path) {
    $current = Get-Item -LiteralPath $Path -Force
    while ($null -ne $current) {
        if ($current.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Tautan, junction, dan folder sinkronisasi tidak didukung.'
        }
        $current = $current.Parent
    }
}

function Assert-PrivateTree([string]$Path, [string]$OwnerSid) {
    Assert-PlainPath $Path
    $trusted = @($OwnerSid, 'S-1-5-18', 'S-1-5-32-544')
    $pending = New-Object 'System.Collections.Generic.Stack[System.IO.FileSystemInfo]'
    $pending.Push((Get-Item -LiteralPath $Path -Force))
    while ($pending.Count -gt 0) {
        $item = $pending.Pop()
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Folder privat berisi tautan atau junction.'
        }
        if ($item.Name -eq '.git') {
            throw 'Folder privat berisi repositori Git.'
        }
        $acl = Get-Acl -LiteralPath $item.FullName
        if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted) {
            throw 'Pemilik penyimpanan privat tidak dikenal.'
        }
        if ($item.FullName -eq $Path -and -not $acl.AreAccessRulesProtected) {
            throw 'Izin folder privat masih diwariskan.'
        }
        foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
            if ($rule.IdentityReference.Value -notin $trusted) {
                throw 'Izin penyimpanan privat mencakup pengguna lain.'
            }
        }
        if ($item.PSIsContainer) {
            foreach ($child in Get-ChildItem -LiteralPath $item.FullName -Force) {
                $pending.Push($child)
            }
        }
    }
}

function Initialize-PrivateRoot([string]$Path, [string]$OwnerSid) {
    Assert-PlainPath (Split-Path -Parent $Path)
    $drive = New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Path))
    if ($drive.DriveType -ne [IO.DriveType]::Fixed -or $drive.DriveFormat -ne 'NTFS' -or
        $drive.AvailableFreeSpace -lt 2GB) {
        throw 'Penyimpanan lokal NTFS dengan ruang kosong minimal 2 GiB diperlukan.'
    }
    if (-not (Test-Path -LiteralPath $Path)) {
        $acl = New-Object Security.AccessControl.DirectorySecurity
        $acl.SetAccessRuleProtection($true, $false)
        foreach ($sid in @($OwnerSid, 'S-1-5-18', 'S-1-5-32-544') | Select-Object -Unique) {
            $identity = New-Object Security.Principal.SecurityIdentifier $sid
            $rule = New-Object Security.AccessControl.FileSystemAccessRule(
                $identity, 'FullControl', 'ContainerInherit, ObjectInherit', 'None', 'Allow')
            $acl.AddAccessRule($rule)
        }
        New-Item -ItemType Directory -Path $Path | Out-Null
        Set-Acl -LiteralPath $Path -AclObject $acl
    }
    Assert-PrivateTree $Path $OwnerSid
}

function Find-Terminals {
    $programFiles = @($env:ProgramFiles, ${env:ProgramFiles(x86)}) | Where-Object { $_ } | Select-Object -Unique
    foreach ($folder in $programFiles) {
        foreach ($install in Get-ChildItem -LiteralPath $folder -Directory -ErrorAction SilentlyContinue) {
            if ($install.Name -match 'XM|MetaTrader') {
                $path = Join-Path $install.FullName 'terminal64.exe'
                if (Test-Path -LiteralPath $path -PathType Leaf) { $path }
            }
        }
    }
}

function Assert-Terminal([string]$Path) {
    if ($Path -notmatch '^[A-Za-z]:\\' -or $Path -match '[\r\n"]' -or
        (Split-Path -Leaf $Path) -ine 'terminal64.exe' -or
        -not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw 'Pilih berkas terminal64.exe lokal.'
    }
    Assert-PlainPath (Split-Path -Parent $Path)
    if ((Get-Item -LiteralPath $Path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Berkas terminal berupa tautan.'
    }
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid' -or
        $signature.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false) -notmatch '^MetaQuotes (Software Corp\.?|Ltd\.?)$') {
        throw 'Tanda tangan digital MetaQuotes tidak dapat diverifikasi.'
    }
}

function Read-Configuration {
    $paths = @(Find-Terminals)
    for ($i = 0; $i -lt $paths.Count; $i++) {
        Write-Host ("{0}. {1}" -f ($i + 1), $paths[$i])
    }
    $selection = Read-Host 'Nomor terminal di atas, atau jalur lengkap terminal64.exe'
    $number = 0
    $terminal = $selection.Trim().Trim('"')
    if ([int]::TryParse($selection, [ref]$number) -and $number -ge 1 -and $number -le $paths.Count) {
        $terminal = $paths[$number - 1]
    }
    Assert-Terminal $terminal
    $server = Read-Host 'Nama server XM persis seperti di MT5'
    $symbol = Read-Host 'Simbol spot XAU/USD persis seperti di Market Watch, termasuk akhiran'
    if ($server -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9._-]{0,127}\z' -or
        $symbol -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9._+#-]{0,63}\z') {
        throw 'Format server atau simbol tidak valid.'
    }
    @{ terminal = $terminal; server = $server; symbol = $symbol }
}

function Start-Hdr2 {
    if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or
        $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or -not [Environment]::Is64BitProcess) {
        throw 'Gunakan Windows x64 dan PowerShell x64.'
    }
    $null = Get-Command git.exe -CommandType Application
    $controller = Join-Path $PSScriptRoot 'controller.py'
    $lock = Join-Path $PSScriptRoot 'requirements-windows.lock'
    $shell = $PSVersionTable.PSVersion.ToString()
    $local = [Environment]::GetFolderPath('LocalApplicationData')
    if (-not $local) { throw 'Folder Local AppData tidak tersedia.' }
    $root = Join-Path $local 'XauusdHdr2Ops'
    $owner = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $prefix = @()
    if ($launcher) {
        $prefix = @('-3.12')
    } else {
        $launcher = Get-Command python.exe -CommandType Application | Select-Object -First 1
        if ($launcher.Source -match '\\WindowsApps\\') { throw 'Pasang Python 3.12 x64 dari python.org.' }
    }
    $base = $launcher.Source
    & $base @prefix -I $controller prepare $root $shell
    if ($LASTEXITCODE -ne 0) { throw 'Pemeriksaan Python atau dependensi Git gagal.' }
    Initialize-PrivateRoot $root $owner

    $venv = Join-Path $root 'venv'
    $python = Join-Path $venv 'Scripts\python.exe'
    $config = $null
    $menu = @{
        '2' = 'preflight'
        '3' = 'pilot'
        '4' = 'validate'
        '5' = 'probes'
        '6' = 'status'
        '7' = 'evidence'
    }
    while ($true) {
        Write-Host @'

HDR2 Windows | QA independen masih tertunda
1. Atur terminal, server, dan simbol
2. Periksa koneksi dan simbol
3. Ambil atau lanjutkan pilot satu jam
4. Validasi hasil pilot
5. Jalankan atau lanjutkan sampel lima bulan
6. Lihat status, jumlah, ukuran, dan cakupan teramati
7. Buat JSON bukti untuk ditinjau
8. Pasang dependensi dengan persetujuan
0. Keluar
'@
        $choice = Read-Host 'Pilihan'
        if ($choice -eq '0') { return }
        $sessionLock = $null
        try {
            if ($choice -eq '1') {
                $config = $null
                $config = Read-Configuration
                continue
            }
            Assert-PrivateTree $root $owner
            $sessionLock = [IO.File]::Open((Join-Path $root '.launcher.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
            if ($choice -eq '8') {
                Write-Host 'PyPI | MetaTrader5 5.0.6231 dan numpy 2.5.5 | venv privat'
                if ((Read-Host 'Ketik PASANG untuk mengizinkan unduhan dan pemasangan') -cne 'PASANG') { continue }
                & $base @prefix -I $controller prepare $root $shell
                if ($LASTEXITCODE -ne 0) { throw 'Pemeriksaan dependensi Git gagal.' }
                if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
                    & $base @prefix -I -m venv $venv
                    if ($LASTEXITCODE -ne 0) { throw 'Pembuatan venv gagal.' }
                }
                & $python -I -m pip --isolated --disable-pip-version-check install --no-cache-dir --no-deps --only-binary=:all: --require-hashes --index-url https://pypi.org/simple -r $lock
                if ($LASTEXITCODE -ne 0) { throw 'Pemasangan gagal.' }
                continue
            }
            if (-not $menu.ContainsKey($choice)) { continue }
            if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
                throw 'Venv belum tersedia. Gunakan pilihan 8.'
            }
            $operation = $menu[$choice]
            if ($operation -in @('preflight', 'pilot', 'probes')) {
                if ($null -eq $config) { throw 'Atur terminal, server, dan simbol terlebih dahulu.' }
                Assert-Terminal $config.terminal
                if ((Read-Host 'Pastikan MT5 sudah login, Algo Trading mati, dan akses diizinkan. Ketik LANJUT') -cne 'LANJUT') { continue }
            }
            $settings = 'null'
            if ($null -ne $config) { $settings = ConvertTo-Json -InputObject $config -Compress }
            $previousSettings = [Environment]::GetEnvironmentVariable('XAUUSD_HDR2_OPS_SETTINGS', 'Process')
            try {
                [Environment]::SetEnvironmentVariable('XAUUSD_HDR2_OPS_SETTINGS', $settings, 'Process')
                & $python -I -X utf8 $controller $operation $root $shell
                $operationResult = $LASTEXITCODE
            } finally {
                [Environment]::SetEnvironmentVariable('XAUUSD_HDR2_OPS_SETTINGS', $previousSettings, 'Process')
            }
            if ($operationResult -ne 0) { Write-Host 'Operasi belum berhasil diverifikasi.' }
            elseif ($operation -eq 'evidence') {
                Write-Host ('Tinjau sebelum berbagi: ' + (Join-Path $root 'evidence-review.json'))
            }
        } catch {
            Write-Host $_.Exception.Message
        } finally {
            if ($null -ne $sessionLock) { $sessionLock.Dispose() }
        }
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    Start-Hdr2
}
