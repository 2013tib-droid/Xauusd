# Hosted smoke test for the real menu, isolated install, private ACLs, and JSON packaging.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Start-Hdr2.ps1')

$root = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'XauusdHdr2Ops'
if (Test-Path -LiteralPath $root) { throw 'Smoke test requires a clean hosted runner profile.' }
$script:answers = New-Object 'System.Collections.Generic.Queue[string]'
function Read-Host([string]$Prompt) {
    if ($script:answers.Count -eq 0) { throw 'Unexpected menu prompt.' }
    $script:answers.Dequeue()
}

foreach ($answer in @('8', 'TIDAK', '0')) { $script:answers.Enqueue($answer) }
Start-Hdr2
if (Test-Path -LiteralPath (Join-Path $root 'venv')) { throw 'Install ran without consent.' }

foreach ($answer in @('8', 'PASANG', '2', '6', '7', '0')) { $script:answers.Enqueue($answer) }
Start-Hdr2
$packet = Get-Content -Raw -LiteralPath (Join-Path $root 'evidence-review.json') | ConvertFrom-Json
if ($packet.candidate_sha -cne $env:GITHUB_SHA -or
    $packet.runtime.powershell -cne $PSVersionTable.PSVersion.ToString() -or
    $packet.runtime.dependencies.MetaTrader5 -cne '5.0.6231' -or
    $packet.acquisition.pilot.status -cne 'NOT VERIFIED' -or
    $packet.phase_04 -cne 'UNAUTHORIZED') {
    throw 'Invalid smoke-test evidence.'
}
Write-Host ('Windows launcher smoke PASS on PowerShell ' + $PSVersionTable.PSVersion)
