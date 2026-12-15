param([string]$E)
# Ekstrak bukti read-only untuk Tugas 1 dan 2. Tidak mengubah apa pun.
$since = Get-Date '2026-12-01'
function Line($e) { "{0} | id={1} | {2} | {3}" -f $e.TimeCreated.ToString('o'), $e.Id, $e.ProviderName, (($e.Message -replace '\s+', ' ').Trim()) }

& { "== sc qc / query / qtriggerinfo / registry ({0})" -f (Get-Date).ToString('o')
    sc.exe qc w32time; sc.exe query w32time; sc.exe qtriggerinfo w32time
    Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\W32Time | Select-Object Start, DelayedAutostart | Format-List
    "== w32tm /query /status"; w32tm /query /status
    "== Fast Startup HiberbootEnabled"; (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled
    "== powercfg /a"; powercfg /a
    "== boot"; (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
    Add-Type -Namespace K -Name U -MemberDefinition '[DllImport("kernel32.dll")] public static extern bool QueryUnbiasedInterruptTime(out ulong t);'
    $u = 0; [K.U]::QueryUnbiasedInterruptTime([ref]$u) | Out-Null; "unbiased_interrupt_time_h={0:N2} (tidak termasuk sleep/hibernate)" -f ($u / 1e7 / 3600)
    "== baterai"; Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus | Select-Object PowerOnline, Charging, Discharging, RemainingCapacity | Format-List
    Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity | Select-Object FullChargedCapacity | Format-List
    "== BIOS/model"; Get-CimInstance Win32_BIOS | Select-Object Manufacturer, SMBIOSBIOSVersion, ReleaseDate | Format-List
    Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model | Format-List
    "== tugas terjadwal Time Synchronization"
    Get-ScheduledTask -TaskPath '\Microsoft\Windows\Time Synchronization\' | ForEach-Object { $i = $_ | Get-ScheduledTaskInfo; "{0} state={1} last={2:o} result={3}" -f $_.TaskName, $_.State, $i.LastRunTime, $i.LastTaskResult }
} 2>&1 | Out-File -Encoding utf8 "$E\t1_w32time_konfigurasi.txt"

& { "== SCM 7040 Windows Time (perubahan start type) sejak 1 Des"
    Get-WinEvent -FilterHashtable @{LogName = 'System'; ProviderName = 'Service Control Manager'; Id = 7040; StartTime = $since } -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'Windows Time' } | Sort-Object TimeCreated | ForEach-Object { Line $_ }
    "== Kernel-General id=1 (jam sistem diubah) sejak 1 Des; reason 1=aplikasi/layanan, 2=sinkron dengan jam perangkat keras"
    Get-WinEvent -FilterHashtable @{LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 1; StartTime = $since } -ErrorAction SilentlyContinue | Sort-Object TimeCreated | ForEach-Object {
        $x = [xml]$_.ToXml(); $d = @{}; $x.Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
        $delta = ([datetime]$d['NewTime'] - [datetime]$d['OldTime']).TotalSeconds
        "{0} | old={1} | new={2} | delta_s={3:N1} | reason={4}" -f $_.TimeCreated.ToString('o'), $d['OldTime'], $d['NewTime'], $delta, $d['Reason'] }
    "== Time-Service sejak 1 Des (tanpa 158 VMICTimeProvider)"
    Get-WinEvent -FilterHashtable @{LogName = 'System'; ProviderName = 'Microsoft-Windows-Time-Service'; StartTime = $since } -ErrorAction SilentlyContinue | Where-Object Id -ne 158 | Sort-Object TimeCreated | ForEach-Object { Line $_ }
    "== Boot/shutdown/sleep (6005/6006/6008/6013/1074/41/42/107, Power-Troubleshooter 1) sejak 1 Des"
    Get-WinEvent -FilterHashtable @{LogName = 'System'; Id = 6005, 6006, 6008, 6013, 1074, 41, 42, 107, 1; StartTime = $since } -ErrorAction SilentlyContinue |
      Where-Object { $_.ProviderName -in 'EventLog', 'User32', 'Microsoft-Windows-Kernel-Power', 'Microsoft-Windows-Power-Troubleshooter' } | Sort-Object TimeCreated | ForEach-Object { Line $_ }
} 2>&1 | Out-File -Encoding utf8 "$E\t1_eventlog_jam.txt"

$d = "$env:APPDATA\MetaQuotes\Terminal\D0E8209F77C8CF37AD8BF550E51FF075\bases\XMGlobal-MT5 2"
& { "== Inventaris cache MT5 (metadata: nama, ukuran, waktu buat/tulis). Isi berkas tidak dibuka. {0}" -f (Get-Date).ToString('o')
    "== ticks/GOLD"; Get-ChildItem "$d\ticks\GOLD" -File | Sort-Object Name | ForEach-Object { "{0} | {1} | c={2:yyyy-MM-ddTHH:mm:ss} | w={3:yyyy-MM-ddTHH:mm:ss}" -f $_.Name, $_.Length, $_.CreationTime, $_.LastWriteTime }
    "== history/GOLD"; Get-ChildItem "$d\history\GOLD" -File | Sort-Object Name | ForEach-Object { "{0} | {1} | c={2:yyyy-MM-ddTHH:mm:ss} | w={3:yyyy-MM-ddTHH:mm:ss}" -f $_.Name, $_.Length, $_.CreationTime, $_.LastWriteTime }
    "== ringkasan per data dir"
    Get-ChildItem "$env:APPDATA\MetaQuotes\Terminal" -Directory | Where-Object Name -match '^[0-9A-F]{32}$' | ForEach-Object {
      $b = Join-Path $_.FullName 'bases'; $o = Get-Content (Join-Path $_.FullName 'origin.txt') -Encoding Unicode -TotalCount 1 -ErrorAction SilentlyContinue
      "{0} ({1}) bases={2:N1} MB" -f $_.Name.Substring(0, 4), $o, ((Get-ChildItem $b -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB) }
} 2>&1 | Out-File -Encoding utf8 "$E\t2_inventaris_cache_mt5.txt"
