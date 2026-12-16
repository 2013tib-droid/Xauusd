<#
.SYNOPSIS
  Rollback dan decommission QuantLab VPS. DRY-RUN DEFAULT. Tidak pernah menghapus data atau bukti.

.DESCRIPTION
  -Mode Rollback -ToSha <sha40>
      Kembali ke deployment sebelumnya yang worktree dan venv-nya masih ada. Collector harus sudah
      berhenti. current.json dipindah ke SHA tujuan; tugas terjadwal diregistrasi ulang
      dengan Deploy -Only S15. Mandat collector lama otomatis tidak
      berlaku (SHA berbeda), jadi collector tidak jalan sampai owner menulis mandat baru.
  -Mode RevertSystem
      Mengembalikan nilai sistem yang diubah Deploy (daya, W32Time, Windows Update, RDP NLA) ke nilai
      lama yang tercatat di State\deploy-history.jsonl (event previous-value pertama per langkah).
  -Mode Decommission
      Stop semua layanan + latch HALT, buat manifest akhir Data dan Evidence, hapus registrasi tugas
      \QuantLab\*. Langkah sesudahnya (transfer bukti, cabut OAuth, hapus instans di penyedia) dicetak
      sebagai checklist manual owner; skrip tidak menyentuh akun penyedia, Google atau broker.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [Parameter(Mandatory = $true)][ValidateSet('Rollback', 'RevertSystem', 'Decommission')][string]$Mode,
    [string]$ToSha = '',
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath -Apply:$Apply
$cfg = $ctx.Config
$P = $cfg.Paths
$w32Key = 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time'

function Test-CollectorStopped {
    $info = Read-QlJson (Join-QlPath $P.State 'collector.pid.json')
    if (-not $info) { return $true }
    $cpid = [int]$info.pid
    return (-not [bool](Get-QlFact 'CollectorAlive' { [bool](Get-Process -Id $cpid -ErrorAction SilentlyContinue) }))
}

if ($Mode -eq 'Rollback') {
    if ($ToSha -notmatch '^[0-9a-f]{40}$') { throw 'ROLLBACK_REQUIRES_SHA40' }
    $short = Get-QlShaShort $ToSha
    $wt = Join-QlPath $P.Worktrees $short
    $venv = Join-QlPath $P.Venvs $short
    Invoke-QlStep -Gate -Id 'B01' -Name 'collector tidak berjalan (jalankan Stop-QuantLabServices.ps1 -Apply dulu)' -Test { Test-CollectorStopped } | Out-Null
    Invoke-QlStep -Gate -Id 'B02' -Name "worktree $wt ada pada $short dan bersih" -Test {
        $head = "$(Get-QlFact 'RollbackWorktreeHead' { if (Test-Path -LiteralPath $wt) { (git -C $wt rev-parse HEAD 2>$null).Trim() } else { '' } })"
        $dirty = [bool](Get-QlFact 'RollbackWorktreeDirty' { if (Test-Path -LiteralPath $wt) { [bool](git -C $wt status --porcelain --untracked-files=no 2>$null) } else { $true } })
        ($head -eq $ToSha) -and (-not $dirty)
    } | Out-Null
    Invoke-QlStep -Gate -Id 'B03' -Name "venv $venv ada" -Test { [bool](Get-QlFact 'RollbackVenvExists' { Test-Path -LiteralPath (Join-QlPath $venv 'Scripts\python.exe') }) } | Out-Null
    if ($ctx.Failed -eq 0) {
        Invoke-QlStep -Id 'B04' -Name "current.json menunjuk $short" -Test { $c = Get-QlCurrent; $c -and ("$($c.sha)" -eq $ToSha) } -Change {
            $prev = Get-QlCurrent
            $prevSha = ''; if ($prev) { $prevSha = $prev.sha }
            Add-QlHistory -Event 'rollback' -Data @{ previous = $prevSha; next = $ToSha }
            Write-QlJsonAtomic -Path (Join-QlPath $P.State 'current.json') -Object ([ordered]@{ sha = $ToSha; worktree = $wt; venv = $venv; deployed_utc = (Get-QlUtcNow).ToString('o'); via = 'rollback' })
        } | Out-Null
        Write-QlLine '[INFO]    Tugas terjadwal memanggil skrip di worktree SHA lama. Jalankan Deploy-QuantLabVps.ps1 -Apply -Only S15 dengan Candidate.Sha = SHA tujuan agar tugas diregistrasi ulang.'
        Write-QlLine '[INFO]    Mandat collector lama tidak berlaku untuk SHA ini. Collector baru jalan setelah mandat baru ditulis owner.'
    }
}

if ($Mode -eq 'RevertSystem') {
    $histPath = Join-QlPath $P.State 'deploy-history.jsonl'
    $first = @{}
    if (Test-Path -LiteralPath $histPath) {
        foreach ($line in (Get-Content -LiteralPath $histPath)) {
            if (-not $line) { continue }
            $r = $line | ConvertFrom-Json
            if ($r.event -eq 'previous-value' -and -not $first.ContainsKey($r.id)) { $first[$r.id] = $r }
        }
    }
    if ($first.Count -eq 0) { Write-QlLine '[INFO]    tidak ada nilai lama yang tercatat; tidak ada yang dikembalikan' }
    foreach ($id in ($first.Keys | Sort-Object)) {
        $r = $first[$id]
        switch ($id) {
            'S06' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan daya: standby AC {0} menit, hibernate {1}" -f $r.standby_ac_min, $r.hibernate) -Test { $false } -NoVerify -Change {
                    if ([int]$r.standby_ac_min -ge 0) { powercfg /change standby-timeout-ac ([int]$r.standby_ac_min) | Out-Null }
                    if ([bool]$r.hibernate) { powercfg /hibernate on | Out-Null }
                } | Out-Null
            }
            'S07' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan W32Time StartType {0}, delayed {1}" -f $r.start_type, $r.delayed) -Test { $false } -NoVerify -Change {
                    Set-Service w32time -StartupType $r.start_type
                    $d = 0; if ([bool]$r.delayed) { $d = 1 }
                    Set-ItemProperty $w32Key -Name DelayedAutostart -Value $d -Type DWord
                } | Out-Null
            }
            'S07b' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan W32Time Type {0}, NtpServer '{1}', SpecialPollInterval {2}" -f $r.type, $r.ntp_server, $r.special_poll_interval) -Test { $false } -NoVerify -Change {
                    Set-ItemProperty "$w32Key\Parameters" -Name Type -Value $r.type
                    Set-ItemProperty "$w32Key\Parameters" -Name NtpServer -Value $r.ntp_server
                    Set-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name SpecialPollInterval -Value ([int]$r.special_poll_interval) -Type DWord
                    Restart-Service w32time
                } | Out-Null
            }
            'S07c' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan ResolvePeerBackoffMinutes {0}" -f $r.resolve_peer_backoff_minutes) -Test { $false } -NoVerify -Change {
                    Set-ItemProperty "$w32Key\TimeProviders\NtpClient" -Name ResolvePeerBackoffMinutes -Value ([int]$r.resolve_peer_backoff_minutes) -Type DWord
                    Restart-Service w32time
                } | Out-Null
            }
            'S08' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan Windows Update AUOptions '{0}', NoAutoReboot '{1}'" -f $r.au_options, $r.no_auto_reboot) -Test { $false } -NoVerify -Change {
                    $k = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
                    if ("$($r.au_options)" -eq '') { Remove-ItemProperty $k -Name AUOptions -ErrorAction SilentlyContinue } else { Set-ItemProperty $k -Name AUOptions -Value ([int]$r.au_options) -Type DWord }
                    if ("$($r.no_auto_reboot)" -eq '') { Remove-ItemProperty $k -Name NoAutoRebootWithLoggedOnUsers -ErrorAction SilentlyContinue } else { Set-ItemProperty $k -Name NoAutoRebootWithLoggedOnUsers -Value ([int]$r.no_auto_reboot) -Type DWord }
                } | Out-Null
            }
            'S09' {
                Invoke-QlStep -Id "U-$id" -Name ("kembalikan RDP NLA '{0}'" -f $r.rdp_nla) -Test { $false } -NoVerify -Change {
                    Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name UserAuthentication -Value ([int]$r.rdp_nla) -Type DWord
                } | Out-Null
            }
        }
    }
}

if ($Mode -eq 'Decommission') {
    $stop = Join-Path $PSScriptRoot 'Stop-QuantLabServices.ps1'
    Write-QlLine '[INFO]    D01 hentikan semua layanan + latch HALT (Stop-QuantLabServices.ps1 -All -IncludeTerminal -Latch)'
    if ($Apply) { & $stop -ConfigPath $ConfigPath -Apply -All -IncludeTerminal -Latch -Reason 'decommission' }
    else { $ctx.Planned++; Write-QlLine '[RENCANA] D01 (dry-run; jalankan dengan -Apply)' }

    $stamp = (Get-QlUtcNow).ToString('yyyyMMddTHHmmssZ')
    foreach ($key in @('Data', 'Evidence')) {
        $k = $key
        $manifest = Join-QlPath $P.State ("final-{0}-{1}.SHA256SUMS" -f $k.ToLowerInvariant(), $stamp)
        Invoke-QlStep -Id 'D02' -Name "manifest akhir $k -> $manifest" -Test { Test-Path -LiteralPath $manifest } -Change {
            & (Join-Path $PSScriptRoot 'New-QuantLabManifest.ps1') -Root $P[$k] -Output $manifest
        } | Out-Null
    }
    $tasks = @(Get-QlFact 'QuantLabTaskNames' { @(Get-ScheduledTask -TaskPath '\QuantLab\' -ErrorAction SilentlyContinue | ForEach-Object { $_.TaskName }) })
    foreach ($tn in $tasks) {
        $n = $tn
        Invoke-QlStep -Id 'D03' -Name "registrasi tugas \QuantLab\$n dihapus" -Test { -not [bool](Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName $n -ErrorAction SilentlyContinue) } -Change {
            Unregister-ScheduledTask -TaskPath '\QuantLab\' -TaskName $n -Confirm:$false
            Add-QlHistory -Event 'task-unregistered' -Data @{ task = $n }
        } | Out-Null
    }
    Write-QlLine ''
    Write-QlLine 'Checklist manual owner sesudah skrip (urut, jangan dilompati; lihat docs/ROLLBACK_DECOMMISSION.md):'
    Write-QlLine '  M1 Salin Evidence (dan Data bila diizinkan lisensi/mandat) lewat kanal yang disetujui; manifest dibawa terpisah.'
    Write-QlLine '  M2 Di mesin tujuan: Test-QuantLabManifest.ps1 -ExpectedManifestSha256 <hash> harus RESTORE_MANIFEST_VERIFIED.'
    Write-QlLine '  M3 Cabut grant OAuth VPS (Google Account > Security > Third-party access); hapus klien OAuth khusus VPS bila ada.'
    Write-QlLine '  M4 Hapus akun dari terminal MT5 VPS (Navigator > Accounts > Delete); ganti password demo bila pernah disimpan.'
    Write-QlLine '  M5 Hapus instans, volume dan snapshot di konsol penyedia; pastikan tagihan berhenti (cek tagihan bulan berikutnya).'
    Write-QlLine '  M6 Catat decommission di Master Log lewat PR terpisah oleh sesi yang berwenang.'
}

exit (Complete-QlRun -Title "Remove/$Mode")
