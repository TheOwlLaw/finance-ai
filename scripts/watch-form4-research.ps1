param(
    [Parameter(Mandatory)][string]$PythonExecutable,
    [switch]$InspectOnly,
    [switch]$Once
)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'start-research-watchers.ps1'
$logs = Join-Path (Split-Path -Parent $PSScriptRoot) 'logs'
$modules = [ordered]@{
    'form4' = 'finance_ai.form4_intake'
    'form4-screen' = 'finance_ai.form4_screen'
    'form4-daily' = 'finance_ai.form4_daily'
}
$guard = [Threading.Mutex]::new($false, 'LocalFinanceAIForm4Recovery')
$owned = $false
try {
    if (!$InspectOnly) {
        try { $owned = $guard.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $owned = $true }
        if (!$owned) { throw 'Form 4 recovery already running.' }
        New-Item -ItemType Directory -Path $logs -Force | Out-Null
    }
    do {
        $status = [ordered]@{checked=[datetime]::UtcNow.ToString('o')}
        foreach ($name in $modules.Keys) {
            try {
                $message = & $launcher -PythonExecutable $PythonExecutable -Only @($name) -InspectOnly:$InspectOnly
                if ($message -isnot [string] -or !$message.StartsWith($modules[$name] + ' ')) {
                    throw 'Unexpected launcher output.'
                }
                $status[$name] = $message
            } catch {
                $status[$name] = 'check failed ' + $_.Exception.GetType().Name
            }
        }
        $record = $status | ConvertTo-Json -Compress
        if ($InspectOnly -or $Once) { Write-Output $record }
        if (!$InspectOnly) {
            $record | Set-Content -LiteralPath (Join-Path $logs 'form4-recovery.json') -Encoding UTF8
        }
        if ($InspectOnly -or $Once) { break }
        Start-Sleep -Seconds 300
    } while ($true)
} finally {
    if ($owned) { $guard.ReleaseMutex() }
    $guard.Dispose()
}
