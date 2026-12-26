param(
    [string]$PythonExecutable = (Join-Path $env:USERPROFILE '.codex\runtimes\finance-ai-dashboard\Scripts\python.exe'),
    [switch]$Watch,
    [string]$ProjectRoot
)
$ErrorActionPreference = 'Stop'
$financeBootstrapDirectory = Join-Path $env:LOCALAPPDATA 'FinanceAI'
New-Item -ItemType Directory -Path $financeBootstrapDirectory -Force | Out-Null
$financeBootstrapLog = Join-Path $financeBootstrapDirectory 'watchdog-startup.log'
function Write-FinanceStartup([string]$Phase) { Add-Content -LiteralPath $financeBootstrapLog -Value ([DateTime]::UtcNow.ToString('o')+' pid='+$PID+' '+$Phase) }
Write-FinanceStartup 'script_entered'
$financeRoot = if ($ProjectRoot) { (Resolve-Path -LiteralPath $ProjectRoot).Path } else { (Resolve-Path (Join-Path $PSScriptRoot '..')).Path }
if (-not (Test-Path -LiteralPath $PythonExecutable)) { throw 'A working Python executable is required.' }
$financeHasher = [Security.Cryptography.SHA256]::Create()
try { $financeDigest = ([BitConverter]::ToString($financeHasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($financeRoot)))).Replace('-','').Substring(0,16) }
finally { $financeHasher.Dispose() }
$financeMutex = [Threading.Mutex]::new($false, ('Local\FinanceAI-'+$financeDigest))
$financeOwned = $false
try {
    try { $financeOwned = $financeMutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $financeOwned = $true }
    if (-not $financeOwned) { Write-Output 'Another local service watchdog owns this project.'; return }
    Write-FinanceStartup 'mutex_acquired'
    Set-Location -LiteralPath $financeRoot
    $env:PYTHONPATH = Join-Path $financeRoot 'src'
    $financeLogs = Join-Path $financeRoot 'logs'
    New-Item -ItemType Directory -Path $financeLogs -Force | Out-Null

    function Ensure-FinanceWorker([string]$Mode, [string]$RecordName) {
        $financeRecordPath = Join-Path $financeLogs $RecordName
        $financePattern = 'finance_ai[.]cli\s+'+[regex]::Escape($Mode)+'(?:\s|$)'
        if (Test-Path -LiteralPath $financeRecordPath) {
            $financePrevious = Get-Content -LiteralPath $financeRecordPath -Raw | ConvertFrom-Json
            if ($financePrevious.project -ne $financeRoot) { throw 'A service record points to another project.' }
            $financeProcess = Get-CimInstance Win32_Process -Filter ('ProcessId = '+[int]$financePrevious.process_id)
            if ($financeProcess) {
                $financeDifference = [math]::Abs((([datetime]$financeProcess.CreationDate).ToUniversalTime()-([datetime]$financePrevious.started_at_utc).ToUniversalTime()).TotalSeconds)
                if ($financeDifference -le 3 -and $financeProcess.CommandLine -match $financePattern) {
                    $worker = @{mode=$Mode; status='already_running'; process_id=$financeProcess.ProcessId}
                    if ($Mode -eq 'serve') {
                        $worker.progress = & (Join-Path $PSScriptRoot 'get-paper-progress.ps1') -Record $financePrevious
                    }
                    return $worker
                }
                # A reused PID is not the saved worker. Never stop it.
            }
        }
        $financeExisting = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match $financePattern })
        if ($financeExisting.Count) { throw ('An untracked '+$Mode+' process exists; a duplicate was not started.') }
        $financeRun = [guid]::NewGuid().ToString('N').Substring(0,8)
        $financeOut = Join-Path $financeLogs ($Mode+'-'+$financeRun+'.log')
        $financeErr = Join-Path $financeLogs ($Mode+'-'+$financeRun+'.err.log')
        $financeStarted = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','finance_ai.cli',$Mode) -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput $financeOut -RedirectStandardError $financeErr -PassThru
        $financeRecord = [ordered]@{process_id=$financeStarted.Id; started_at_utc=[DateTime]::UtcNow.ToString('o'); project=$financeRoot; stdout=$financeOut; stderr=$financeErr; python=$PythonExecutable; mode=$Mode; started_by='local-watchdog'}
        $financeTemporary = $financeRecordPath+'.tmp'
        $financeRecord | ConvertTo-Json | Set-Content -LiteralPath $financeTemporary -Encoding utf8
        Move-Item -LiteralPath $financeTemporary -Destination $financeRecordPath -Force
        return @{mode=$Mode; status='started'; process_id=$financeStarted.Id}
    }

    # The fixed study closes Jan 27. Recover missed scoring cycles during the
    # study only, without creating another persistent task or touching orders.
    $nextForecastAttempt = [datetime]::MinValue
    do {
        Write-FinanceStartup 'checking_services'
        $financeChecks = @()
        foreach ($financeService in @(@('serve','goal-paper-session.json'),@('filings-watch','filings-session.json'))) {
            try { $financeChecks += Ensure-FinanceWorker $financeService[0] $financeService[1] }
            catch { $financeChecks += @{mode=$financeService[0];status='error';error=$_.Exception.Message} }
        }
        try {
            $financeDashboard = & (Join-Path $PSScriptRoot 'start-dashboard.ps1') -PythonExecutable $PythonExecutable -ProjectRoot $financeRoot | Out-String | ConvertFrom-Json
            $financeChecks += @{mode='dashboard';status='available';process_id=$financeDashboard.process_id}
        } catch { $financeChecks += @{mode='dashboard';status='error';error=$_.Exception.Message} }
        try {
            . (Join-Path $PSScriptRoot 'forecast-recovery.ps1')
            $financeChecks += Get-FinanceForecastStatus
        }
        catch { $financeChecks += @{mode='forecast';status='error';error=$_.Exception.Message} }
        $financeHealth = @{checked_at=[DateTime]::UtcNow.ToString('o'); watchdog_pid=$PID; services=$financeChecks}
        $financeHealth | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $financeLogs 'local-watchdog-status.json') -Encoding utf8
        $financeHealth | ConvertTo-Json -Depth 5 -Compress
        if ($Watch) { Start-Sleep -Seconds 60 }
    } while ($Watch)
} finally {
    if ($financeOwned) { $financeMutex.ReleaseMutex() }
    $financeMutex.Dispose()
}
