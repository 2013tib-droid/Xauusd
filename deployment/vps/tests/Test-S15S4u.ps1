# Uji terisolasi tanpa Task Scheduler, kredensial nyata, jaringan atau Apply.
$ErrorActionPreference = 'Stop'
$path = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts/Deploy-QuantLabVps.ps1'
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$null, [ref]$parseErrors)
if ($parseErrors) { throw "$parseErrors" }
$fn = $ast.Find({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Register-QlS4uTask'
}, $true)
. ([scriptblock]::Create($fn.Extent.Text))

function Export-ScheduledTask($InputObject) { return $InputObject }
function New-Object($ComObject) {
    if ($ComObject -ne 'Schedule.Service') { throw 'Unexpected service' }
    $mock = [pscustomobject]@{}
    $mock | Add-Member ScriptMethod Connect {}
    $mock | Add-Member ScriptMethod GetFolder {
        if ($args[0] -ne '\') { throw 'Unexpected folder' }
        return $this
    }
    $mock | Add-Member ScriptMethod RegisterTask {
        $script:calls++
        if ($args.Count -ne 7 -or $args[0] -ne "\QuantLab\$task" -or $args[1] -ne $xml -or
            $args[2] -ne 6 -or $args[3] -ne 'HOST\quantlab' -or $args[4] -ne $probe -or
            $args[5] -ne 2 -or $null -ne $args[6]) { throw 'Bad COM arguments' }
        if ($reject) { throw [UnauthorizedAccessException]::new($probe) }
    }
    return $mock
}
function Read-Host([switch]$AsSecureString, $Prompt) {
    if (-not $AsSecureString) { throw 'Unsafe prompt' }
    $script:prompts++
    $script:inputSecret = [securestring]::new()
    if (-not $empty) { foreach ($c in $probe.ToCharArray()) { $script:inputSecret.AppendChar($c) } }
    return $script:inputSecret
}
$probe = [guid]::NewGuid().ToString()
$xml = '<Task xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task"><Principals><Principal><LogonType>S4U</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals></Task>'
$calls = $prompts = 0
$reject = $empty = $false
foreach ($task in 'Health','LogRotate') {
    Register-QlS4uTask $task $xml 'HOST\quantlab'
}
$task = 'Health'
$reject = $true
try { Register-QlS4uTask $task $xml 'HOST\quantlab'; throw 'Expected failure' }
catch { if ($_.Exception.Message -ne 'S15_S4U_REGISTRATION_FAILED 0x80070005') { throw 'Error handling failed' } }
$empty = $true
try { Register-QlS4uTask $task $xml 'HOST\quantlab'; throw 'Expected cancellation' }
catch { if ($_.Exception.Message -ne 'S15_PASSWORD_REQUIRED') { throw } }
foreach ($bad in $xml.Replace('S4U','Password'), $xml.Replace('LeastPrivilege','HighestAvailable')) {
    try { Register-QlS4uTask $task $bad 'HOST\quantlab'; throw 'Expected refusal' }
    catch { if ($_.Exception.Message -ne 'S15_EXPECTED_S4U_LIMITED') { throw } }
}
if ($calls -ne 3 -or $prompts -ne 4) { throw 'Unexpected retry or prompt' }
'PASS DEPLOY-S15-02'
