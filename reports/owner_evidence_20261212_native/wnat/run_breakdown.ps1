param([string]$Py, [string]$Tag, [int]$N = 10)
$wd = "$env:LOCALAPPDATA\QuantLab\native-20261212"
$out = "$env:LOCALAPPDATA\QuantLab\native-tmp-20261212\dciqa"
Set-Location $wd
$env:PYTHONDONTWRITEBYTECODE = "1"
$test = "tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts"
for ($i = 1; $i -le $N; $i++) {
  $os = Get-CimInstance Win32_OperatingSystem
  $cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
  $t0 = Get-Date
  $log = "$out\$Tag-run$i.log"
  & $Py -m pytest $test -q -p no:cacheprovider --basetemp "$out\bt-$Tag-$i" --junitxml "$out\$Tag-run$i.xml" `
      -o log_cli=true --log-cli-level=DEBUG --log-cli-format="%(relativeCreated).0f %(name)s %(message)s" *> $log
  $code = $LASTEXITCODE
  $dt = ((Get-Date) - $t0).TotalSeconds
  $to = (Select-String -Path $log -Pattern "sdk_deadline" | Measure-Object).Count
  "{0} run{1,2} {2:HH:mm:ss} exit={3} {4:N1}s ram_free={5:N2}GiB cpu={6}% sdk_deadline_lines={7}" -f $Tag, $i, $t0, $code, $dt, ($os.FreePhysicalMemory/1MB), $cpu, $to
}
