$py3 = "C:\Users\Aitecf\AppData\Local\QuantLab\venv313-dciqa-diag\Scripts\python.exe"
$base = "C:\Users\Aitecf\AppData\Local\Programs\Python\Python312\python.exe"
$burn = "$env:LOCALAPPDATA\QuantLab\native-tmp-20261212\dciqa\burn.py"
$procs = 1..7 | ForEach-Object { Start-Process -FilePath $base -ArgumentList "`"$burn`" 360" -PassThru -WindowStyle Hidden }; $procs | ForEach-Object { $_.PriorityClass = "Idle" }; "priority: " + (($procs | ForEach-Object { (Get-Process -Id $_.Id).PriorityClass }) -join ",")
"burners started: " + ($procs.Id -join ",")
Start-Sleep -Seconds 2
try {
  & "$env:LOCALAPPDATA\QuantLab\native-tmp-20261212\dciqa\run_breakdown.ps1" -Py $py3 -Tag py313idleload -N 5
} finally {
  $procs | ForEach-Object { if (-not $_.HasExited) { Stop-Process -Id $_.Id -Force } }
  "burners stopped"
}
