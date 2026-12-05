param([ValidateSet("5.1", "7")][string]$Version)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ($Version) {
    $observed = if ($Version -eq '5.1') { $PSVersionTable.PSVersion.ToString(2) } else { [string]$PSVersionTable.PSVersion.Major }
    if ($observed -ne $Version) { throw "Expected PowerShell $Version, got $observed" }
    Write-Host $PSVersionTable.PSVersion
}
if ($env:GITHUB_SHA -and (git -C $repo rev-parse HEAD) -ne $env:GITHUB_SHA) { throw 'Wrong candidate checkout' }
Get-ChildItem (Join-Path $repo 'scripts/windows/*.ps1') | ForEach-Object {
    $tokens = $null
    $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($_.FullName, [ref]$tokens, [ref]$errors)
    if ($errors) { throw ($errors -join [Environment]::NewLine) }
}
$private = Join-Path ([IO.Path]::GetTempPath()) ('IQA ' + [char]0x03A9 + '-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $private | Out-Null
$python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$preflight = Join-Path $repo 'scripts\windows\00_preflight.ps1'
$acquire = Join-Path $repo 'scripts\windows\02_xm_acquire.ps1'
$prepare = Join-Path $repo 'scripts\windows\03_jforex_prepare.ps1'

function Assert-Rejected($Launcher, $Pattern, $Parameters) {
    $ErrorActionPreference = 'Continue'
    $result = & $Launcher @Parameters 2>&1 | Out-String
    $code = $LASTEXITCODE
    if ($code -ne 2 -or $result -notmatch $Pattern) {
        throw "Expected exit 2 and '$Pattern'. Exit=$code Output=$result"
    }
    Write-Host "Observed exit 2 and $Pattern"
}

Push-Location -LiteralPath $private
try {
    Assert-Rejected $preflight 'Install Python 3.12' @{
        Root=$private; Python=(Join-Path $private 'no python.exe')
    }
    Assert-Rejected $preflight 'terminal64.exe path' @{
        Root=$private; Python=$python; Terminal=(Join-Path $private 'no terminal.exe')
    }
    Assert-Rejected $preflight 'Create the configured private root' @{
        Root=(Join-Path $private 'missing'); Python=$python
    }
    Assert-Rejected $acquire 'requires explicit' @{
        Root=$private; Python=$python; Server='XM-Demo'; Run='iqa'; Stage='Full'; Resume=$true
        AuthorizeFull='INVALID; Write-Output INJECTION'
    }
    Assert-Rejected $preflight 'Install official JForex' @{
        Root=$private; Python=$python; Provider='JForex'
    }
    Assert-Rejected $acquire 'requires explicit' @{
        Root=$private; Python=$python; Server='XM-Demo'; Run='iqa'; Stage='Full'
    }
    Assert-Rejected $acquire 'requires explicit' @{
        Root=$private; Python=$python; Server='XM-Demo'; Symbol='GOLD'; Run='iqa'; Stage='Pilot'
    }
    Assert-Rejected $prepare 'requires explicit' @{
        Root=$private; Python=$python; JForex=(Join-Path $private 'missing.exe')
        ApiJar=(Join-Path $private 'missing.jar'); Run='iqa'; Stage='Pilot'
    }
    if (Get-ChildItem -LiteralPath $private -Force) { throw 'Unexpected artifacts' }
    if ((Get-Location).Path -ne $private) { throw 'Launcher changed working directory' }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $private
}
exit 0
