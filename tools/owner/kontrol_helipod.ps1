# Dipanggil paket L8 sesudah preflight kandidat. Jangan campur XML kontrol dengan kandidat.
function Initialize-Kontrol {
  $ErrorActionPreference = 'Stop'
  $script:kontrolWt = 'C:\QuantLab\wt\kontrol-060ab8428049'
  $script:kontrolPy = 'C:\QuantLab\venv\kontrol-060ab8428049\Scripts\python.exe'
  $script:kontrolOut = "C:\QuantLab\evidence\dciqa-ab-$stamp"
  $basis = '060ab84280490f020d7751f6d1f950d6d7136c4f'
  $head = git -C $kontrolWt rev-parse HEAD
  if ($LASTEXITCODE -ne 0 -or $head -ne $basis) { throw 'SHA kontrol salah' }
  $dirty = git -C $kontrolWt status --porcelain
  if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Kontrol tidak bersih' }
  & $kontrolPy -c "import sys,platform; sys.exit(sys.version_info[:3] != (3,12,10) or platform.machine() != 'AMD64')"
  if ($LASTEXITCODE -ne 0) { throw 'Python kontrol salah' }
  & $kontrolPy -m pip check
  if ($LASTEXITCODE -ne 0) { throw 'pip check kontrol gagal' }
  New-Item -ItemType Directory $kontrolOut | Out-Null
  $summary.Add("kontrol=$basis kandidat=$Sha bukti=$kontrolOut")
  Say "Kontrol $basis bukti=$kontrolOut"
}

function Invoke-Kontrol([int]$i) {
  $tag = "kontrol-$i"
  Push-Location $kontrolWt -ErrorAction Stop
  try {
    $cpu = (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
    $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
    $start = [datetime]::UtcNow
    $basetemp = Join-Path $kontrolOut "tmp-$tag"
    $kontrolTemp.Add($basetemp)
    & $kontrolPy -m pytest -q -p no:cacheprovider "--basetemp=$basetemp" "--junitxml=$kontrolOut\$tag.xml" $dciqa *> "$kontrolOut\$tag.log"
    $rc = $LASTEXITCODE
    $end = [datetime]::UtcNow
    [pscustomobject]@{run=$tag; start=$start.ToString('o'); end=$end.ToString('o'); exit=$rc; cpu=$cpu; free_gib=$free} |
      Export-Csv "$kontrolOut\ringkasan.csv" -Append -NoTypeInformation -Encoding utf8 -ErrorAction Stop
    $summary.Add("$tag start=$($start.ToString('o')) exit=$rc sebelum idle-dciqa-$i")
    if ($rc -notin 0,1 -or !(Test-Path "$kontrolOut\$tag.xml")) { throw "Kontrol tidak sah: $tag" }
    [xml]$xml = Get-Content -Raw -LiteralPath "$kontrolOut\$tag.xml" -ErrorAction Stop
    $cases = $xml.SelectNodes('//testcase')
    if ($cases.Count -ne 1 -or $cases[0].name -ne ($dciqa -split '::')[-1] -or
        $xml.SelectNodes('//error|//skipped').Count -or $xml.SelectNodes('//failure').Count -ne $rc) {
      throw "JUnit kontrol tidak sah: $tag"
    }
    return $rc
  } finally { Pop-Location }
}
