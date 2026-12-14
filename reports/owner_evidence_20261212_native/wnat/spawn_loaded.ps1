$base = "C:\Users\Aitecf\AppData\Local\Programs\Python\Python312\python.exe"
$burn = "$env:LOCALAPPDATA\QuantLab\native-tmp-20261212\dciqa\burn.py"
$probe = "$env:LOCALAPPDATA\QuantLab\native-tmp-20261212\dciqa\spawn_probe.py"
Set-Location "$env:LOCALAPPDATA\QuantLab\native-20261212"; $env:PYTHONDONTWRITEBYTECODE = "1"
$procs = 1..7 | ForEach-Object { Start-Process -FilePath $base -ArgumentList "`"$burn`" 300" -PassThru -WindowStyle Hidden }
Start-Sleep -Seconds 2
try {
  "ram_free {0:N2} GiB" -f ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)
  & "$env:LOCALAPPDATA\QuantLab\wnat-060ab8428049\.venv\Scripts\python.exe" $probe 10 py312-cpuload
} finally { $procs | ForEach-Object { if (-not $_.HasExited) { Stop-Process -Id $_.Id -Force } }; "burners stopped" }
