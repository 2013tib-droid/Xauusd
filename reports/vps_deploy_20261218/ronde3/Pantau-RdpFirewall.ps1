# Menunggu koneksi RDP baru sesudah aktivasi firewall. Membatalkan dead-man HANYA bila:
#  (a) event 1149 (autentikasi jaringan RDP) dan 25/21 (reconnect/logon) muncul sesudah aktivasi, dan
#  (b) pada saat itu ketiga profil firewall masih Enabled.
param([Parameter(Mandatory)][datetime]$Aktivasi, [Parameter(Mandatory)][string]$Stempel, [int]$BatasMenit = 29)
$st  = 'C:\QuantLab\state\firewall'
$out = "$st\verifikasi-rdp-$Stempel.txt"
$akhir = $Aktivasi.AddMinutes($BatasMenit)
while ((Get-Date) -lt $akhir) {
    $p = Get-NetFirewallProfile
    if ($p | Where-Object { -not $_.Enabled }) { "GAGAL $(Get-Date -f o): profil firewall tidak lagi Enabled sebelum verifikasi" | Tee-Object $out; exit 2 }
    $a = Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational'; Id=1149; StartTime=$Aktivasi} -ErrorAction SilentlyContinue
    $b = Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-TerminalServices-LocalSessionManager/Operational'; Id=21,25; StartTime=$Aktivasi} -ErrorAction SilentlyContinue
    if ($a -and $b) {
        Unregister-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'FirewallDeadman' -Confirm:$false
        $ada = [bool](Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'FirewallDeadman' -ErrorAction SilentlyContinue)
        @(
            "LULUS $(Get-Date -f o): koneksi RDP baru berhasil saat firewall aktif"
            "aktivasi      : $($Aktivasi.ToString('o'))"
            "event 1149    : " + (($a | ForEach-Object { $_.TimeCreated.ToString('HH:mm:ss') }) -join ', ')
            "event 21/25   : " + (($b | ForEach-Object { "$($_.Id)@$($_.TimeCreated.ToString('HH:mm:ss'))" }) -join ', ')
            "profil        : " + (($p | ForEach-Object { "$($_.Name)=$($_.Enabled)/$($_.DefaultInboundAction)" }) -join ', ')
            "dead-man ada  : $ada"
        ) | Tee-Object $out
        exit 0
    }
    Start-Sleep -Seconds 10
}
"TIDAK TERVERIFIKASI $(Get-Date -f o): tidak ada koneksi RDP baru dalam $BatasMenit menit; dead-man akan mematikan firewall" | Tee-Object $out
exit 1
