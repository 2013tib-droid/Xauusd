# Host sintetis khusus Linux. Kebijakan bertahan antarproses di direktori tes.
param($Deploy, $Config, $Step)
if (-not $IsLinux) { throw 'Host uji harus Linux' }
$env:TEMP = "$PWD"
function global:Get-LocalUser($Name) {
    if ($Name -ne 'quantlab') { throw "User tak terduga $Name" }
    @{ Name = $Name; SID = [pscustomobject]@{ Value = 'S-1-5-21-1-2-3-1001' } }
}
function global:Tolak-Grup {
    Add-Content ./mutasi.log "grup $args"
    throw 'Perubahan grup dilarang'
}
foreach ($cmd in 'Add-LocalGroupMember','Remove-LocalGroupMember','Set-LocalGroup','net','net.exe') {
    Set-Alias -Scope Global -Name $cmd -Value Tolak-Grup
}
function global:secedit {
    $i = [array]::IndexOf($args, '/cfg')
    if ($i -lt 0) { throw 'Parameter /cfg hilang' }
    $file = $args[$i+1]
    if ($args -contains '/export') {
        Copy-Item ./policy.inf $file -Force
    } elseif ($args -contains '/configure') {
        # Catat semua penetapan, termasuk hak lain yang ditulis ulang tanpa beda nilai.
        $entries = @(Get-Content $file | Where-Object { $_ -match '^\s*Se\w+\s*=' })
        Add-Content ./mutasi.log $entries
        $policy = @(Get-Content ./policy.inf)
        foreach ($entry in $entries) {
            $key = ($entry -split '=',2)[0].Trim()
            $policy = @($policy -notmatch "^\s*$key\s*=") + $entry
        }
        Set-Content ./policy.inf $policy -Encoding Unicode
        (Get-QlContext).Facts.ServiceUserHasBatchLogonRight = [bool](
            $policy -match '^\s*SeBatchLogonRight\s*=.*\*S-1-5-21-1-2-3-1001\s*(,|$)')
    } else { throw "Perintah secedit tak terduga $args" }
    $global:LASTEXITCODE = 0
}
Set-Alias -Scope Global -Name secedit.exe -Value secedit
function global:New-ScheduledTaskAction { @{} }
function global:New-ScheduledTaskTrigger { @{} }
function global:New-ScheduledTaskSettingsSet { @{} }
function global:New-ScheduledTaskPrincipal($UserId,$LogonType) {
    @{ User = $UserId; Logon = $LogonType }
}
function global:Register-ScheduledTask($TaskName,$Principal) {
    Add-Content ./mutasi.log "$TaskName $($Principal.Logon)"
    if ($Principal.Logon -eq 'S4U' -and -not (Get-QlContext).Facts.ServiceUserHasBatchLogonRight) {
        throw 'Access is denied (SeBatchLogonRight)'
    }
}
& $Deploy -ConfigPath $Config -Only $Step -Apply
exit $LASTEXITCODE
