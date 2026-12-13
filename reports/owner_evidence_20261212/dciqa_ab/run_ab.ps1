# DC-IQA-01 A/B diagnostik: kode 060ab84 apa adanya, hanya interpreter berbeda.
# Rancangan ditetapkan sebelum run: 10 x 3.12 dan 10 x 3.13, berselang-seling, tanpa ulangan.
$ErrorActionPreference = 'Continue'
$wt  = "$env:LOCALAPPDATA\QuantLab\wnat-060ab8428049"
$out = "$env:LOCALAPPDATA\QuantLab\dciqa-ab-20261212"
$py  = @{ '312' = "$wt\.venv\Scripts\python.exe"; '313' = "$env:LOCALAPPDATA\QuantLab\venv313-dciqa-diag\Scripts\python.exe" }
$test = 'tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts'
$env:PYTHONDONTWRITEBYTECODE = '1'; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'; $env:PYTHONTZPATH = ''
Set-Location $wt
$rows = @()
foreach ($i in 1..10) {
  foreach ($k in @('312','313')) {
    $tag = "py$k-r$i"
    $os = Get-CimInstance Win32_OperatingSystem
    $free = [math]::Round($os.FreePhysicalMemory/1MB, 2)
    $cpu = (Get-CimInstance Win32_Processor).LoadPercentage
    $t0 = Get-Date
    & $py[$k] -m pytest -q -p no:cacheprovider --basetemp="$out\tmp-$tag" --junitxml="$out\$tag.xml" $test *> "$out\$tag.log"
    $rc = $LASTEXITCODE
    $dt = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    $timeouts = (Select-String -Path "$out\$tag.log" -Pattern 'SDK_TIMEOUT' -AllMatches | Measure-Object).Count
    $rows += [pscustomobject]@{ run=$tag; start=$t0.ToString('HH:mm:ss'); exit=$rc; sec=$dt; free_gib=$free; cpu=$cpu; sdk_timeout_lines=$timeouts }
    $rows[-1] | Format-Table -HideTableHeaders | Out-String | Write-Host
  }
}
$rows | Export-Csv "$out\ringkasan.csv" -NoTypeInformation -Encoding utf8
$rows | Format-Table -AutoSize | Out-String -Width 160
