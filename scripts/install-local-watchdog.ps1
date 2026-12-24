param(
    [string]$PythonExecutable = (Join-Path $env:USERPROFILE '.codex\runtimes\finance-ai-dashboard\Scripts\python.exe')
)
$ErrorActionPreference = 'Stop'
$financeRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$financeShell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$financeIdentity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$financeHasher = [Security.Cryptography.SHA256]::Create()
try { $financeHash = ([BitConverter]::ToString($financeHasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($financeRoot)))).Replace('-','').Substring(0,12) }
finally { $financeHasher.Dispose() }
$financeName = 'FinanceAI-LocalServices-'+$financeHash
if (-not (Test-Path -LiteralPath $PythonExecutable)) { throw 'The configured Python executable does not exist.' }
$financeLocalScripts = Join-Path $env:LOCALAPPDATA ('FinanceAI\services\'+$financeHash)
New-Item -ItemType Directory -Path $financeLocalScripts -Force | Out-Null
foreach ($financeFile in @('ensure-local-services.ps1','start-dashboard.ps1','get-paper-progress.ps1','forecast-recovery.ps1')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $financeFile) -Destination (Join-Path $financeLocalScripts $financeFile) -Force
}
$financeScript = Join-Path $financeLocalScripts 'ensure-local-services.ps1'
$financeArguments = '-NoProfile -NonInteractive -WindowStyle Hidden -File "'+$financeScript+'" -PythonExecutable "'+$PythonExecutable+'" -Watch -ProjectRoot "'+$financeRoot+'"'
$financeLegacyArguments = '-NoProfile -NonInteractive -WindowStyle Hidden -File "'+(Join-Path $PSScriptRoot 'ensure-local-services.ps1')+'" -PythonExecutable "'+$PythonExecutable+'" -Watch'
$financeAction = New-ScheduledTaskAction -Execute $financeShell -Argument $financeArguments -WorkingDirectory $financeRoot
$financeTrigger = New-ScheduledTaskTrigger -AtLogOn -User $financeIdentity
$financePrincipal = New-ScheduledTaskPrincipal -UserId $financeIdentity -LogonType Interactive -RunLevel Limited
$financeSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$financeOldTask = Get-ScheduledTask -TaskName $financeName -ErrorAction SilentlyContinue
if ($financeOldTask -and $financeOldTask.Actions.Arguments -notin @($financeArguments,$financeLegacyArguments)) {
    throw 'The task name already has different actions; it was not replaced.'
}
if ($financeOldTask -and $financeOldTask.State -eq 'Running') { Stop-ScheduledTask -TaskName $financeName }
Register-ScheduledTask -TaskName $financeName -Action $financeAction -Trigger $financeTrigger -Principal $financePrincipal -Settings $financeSettings -Description 'Maintain the already-configured Finance AI paper worker, SEC research collector, and loopback dashboard while logged in. Does not arm trading or change risk limits.' -Force | Out-Null
Start-ScheduledTask -TaskName $financeName
@{task_name=$financeName; user=$financeIdentity; trigger='user logon'; paper_configuration_changed=$false} | ConvertTo-Json
