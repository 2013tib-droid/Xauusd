function Invoke-Winprep {
    param([string]$Python, [string[]]$Arguments)
    $ErrorActionPreference = 'Stop'
    if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem -or
        $PSVersionTable.PSVersion -lt [version]'5.1') {
        Write-Output 'Use 64-bit Windows with PowerShell 5.1 or later.'
        exit 2
    }
    $exe = Get-Command $Python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $exe -or $exe.Source -like '*\WindowsApps\*') {
        Write-Output 'Install Python 3.12 x64 from python.org and pass -Python with the full python.exe path.'
        exit 2
    }
    $repo = Join-Path $PSScriptRoot '..\..'
    $previous = $env:WINPREP_POWERSHELL
    $previousBytecode = $env:PYTHONDONTWRITEBYTECODE
    $env:PYTHONDONTWRITEBYTECODE = "1"
    $env:WINPREP_POWERSHELL = $PSVersionTable.PSVersion.ToString()
    Push-Location -LiteralPath $repo
    try {
        & $exe.Source -B -m scripts.windows.winprep @Arguments
        exit $LASTEXITCODE
    } finally {
        Pop-Location
        $env:WINPREP_POWERSHELL = $previous
        $env:PYTHONDONTWRITEBYTECODE = $previousBytecode
    }
}
