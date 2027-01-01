param(
    [string]$PythonExecutable = (Join-Path $env:USERPROFILE '.codex\runtimes\finance-ai-dashboard\Scripts\python.exe'),
    [int]$ExpectedWorker,
    [switch]$WatchdogHandoff
)
$ErrorActionPreference = 'Stop'
$financeProject = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not (Test-Path -LiteralPath $PythonExecutable)) { throw 'A working local Python environment is required.' }
Set-Location -LiteralPath $financeProject
$env:PYTHONPATH = Join-Path $financeProject 'src'
$financeProbe = & $PythonExecutable -c "import json; from finance_ai.config import Settings; from finance_ai.providers.alpaca_paper import AlpacaPaperBroker; s=Settings.from_env(); b=AlpacaPaperBroker(s.alpaca_api_key,s.alpaca_secret_key); print(json.dumps({'market_open':b.clock()['is_open'],'orders':len(b.open_orders()),'positions':len(b.positions())}))" | ConvertFrom-Json
if (-not $financeProbe -or $financeProbe.market_open -or $financeProbe.orders -ne 0 -or $financeProbe.positions -ne 0) {
    throw 'This upgrade helper requires a verified closed market, no open orders, and no positions. The existing service was not stopped.'
}
$financeBackup = & $PythonExecutable -c "import json; from pathlib import Path; from finance_ai.config import Settings; from finance_ai.operations import backup_database; from finance_ai.timeutils import utc_now; s=Settings.from_env(); print(json.dumps(backup_database(s.database_path,Path('backups'),utc_now())))" | ConvertFrom-Json
if ($financeBackup.integrity -ne 'ok') { throw 'A verified ledger backup is required before restarting.' }
$financeLogs = Join-Path $financeProject 'logs'
New-Item -ItemType Directory -Path $financeLogs -Force | Out-Null
$financeRecordPath = Join-Path $financeLogs 'goal-paper-session.json'
$financeOld = Get-Content -LiteralPath $financeRecordPath -Raw | ConvertFrom-Json
$financeParent = Get-CimInstance Win32_Process -Filter ('ProcessId = '+[int]$financeOld.process_id)
if ($WatchdogHandoff) {
    if (!$financeParent -or !$ExpectedWorker -or $financeOld.process_id -ne $ExpectedWorker -or
        $financeOld.project -ne $financeProject) { throw 'Worker identity changed before handoff.' }
    $deadline = [DateTime]::UtcNow.AddMinutes(6)
    do {
        $stage = Get-Content -LiteralPath $financeOld.stderr -Tail 1 | ConvertFrom-Json
        $age = ([datetime]::UtcNow - ([datetime]$stage.observed_at).ToUniversalTime()).TotalSeconds
        if ($stage.runtime_stage -eq 'cycle_complete' -and $age -ge 0 -and $age -lt 10) { break }
        if ([datetime]::UtcNow -ge $deadline) { throw 'No recent completed cycle. Leaving worker running.' }
        Start-Sleep -Seconds 2
    } while ($true)
    $health = Get-Content -LiteralPath (Join-Path $financeLogs 'local-watchdog-status.json') -Raw | ConvertFrom-Json
    $watch = Get-CimInstance Win32_Process -Filter ('ProcessId = '+[int]$health.watchdog_pid)
    $elapsed = ([datetime]::UtcNow - ([datetime]$health.checked_at).ToUniversalTime()).TotalSeconds
    if (!$watch -or $watch.CommandLine -notmatch 'ensure-local-services[.]ps1.*-Watch' -or
        $elapsed -lt 0 -or $elapsed -gt 120 -or $ExpectedWorker -notin $health.services.process_id) {
        throw 'No verified active watchdog for this worker.'
    }
    $financeParent = Get-CimInstance Win32_Process -Filter ('ProcessId = '+$ExpectedWorker)
    if (!$financeParent) { throw 'Worker disappeared before handoff.' }
    Copy-Item -LiteralPath $financeRecordPath -Destination (Join-Path $financeLogs ('goal-paper-session-previous-'+[guid]::NewGuid()+'.json'))
}
if ($financeParent) {
    if ($financeParent.CommandLine -notmatch 'finance_ai[.]cli.*serve') { throw 'The saved PID no longer identifies the paper service.' }
    $financeStartDifference = [math]::Abs((([datetime]$financeParent.CreationDate).ToUniversalTime() - ([datetime]$financeOld.started_at_utc).ToUniversalTime()).TotalSeconds)
    if ($financeStartDifference -gt 3) { throw 'The saved PID was reused; restart refused.' }
    $financeChildren = @(Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $financeParent.ProcessId -and $_.CommandLine -match 'finance_ai[.]cli.*serve' })
    if ($WatchdogHandoff) {
        $financeProbe = & $PythonExecutable -c "import json; from finance_ai.config import Settings; from finance_ai.providers.alpaca_paper import AlpacaPaperBroker; s=Settings.from_env(); b=AlpacaPaperBroker(s.alpaca_api_key,s.alpaca_secret_key); print(json.dumps({'market_open':b.clock()['is_open'],'orders':len(b.open_orders()),'positions':len(b.positions())}))" | ConvertFrom-Json
        if (!$financeProbe -or $financeProbe.market_open -ne $false -or $financeProbe.orders -ne 0 -or $financeProbe.positions -ne 0) {
            throw 'Account conditions changed. Leaving worker running.'
        }
        $last = Get-Content -LiteralPath $financeOld.stderr -Tail 1 | ConvertFrom-Json
        if ($last.runtime_stage -ne 'cycle_complete' -or $last.observed_at -ne $stage.observed_at -or
            ([datetime]::UtcNow - ([datetime]$last.observed_at).ToUniversalTime()).TotalSeconds -gt 25) {
            throw 'Worker no longer at a verified idle boundary.'
        }
    }
    if ($WatchdogHandoff -and $financeChildren.Count -ne 1) { throw 'Expected exactly one worker child.' }
    foreach ($financeChild in $financeChildren) { Stop-Process -Id $financeChild.ProcessId -ErrorAction SilentlyContinue }
    if ($WatchdogHandoff) {
        # The Python launcher exits with its child. Only the existing watchdog may replace it.
        $until = [datetime]::UtcNow.AddMinutes(6)
        while ([datetime]::UtcNow -lt $until) {
            Start-Sleep -Seconds 5
            $next = Get-Content -LiteralPath $financeRecordPath -Raw | ConvertFrom-Json
            if ($next.process_id -eq $ExpectedWorker) { continue }
            $result = Get-Content -LiteralPath $next.stdout -Tail 1 | ConvertFrom-Json
            if ($result.paper.status -and $result.prospective_trial.status) {
                Write-Output "Replacement $($next.process_id) paper=$($result.paper.status) trial=$($result.prospective_trial.status)"
                return
            }
        }
        throw 'No confirmed replacement cycle. Inspect watchdog status before any further action.'
    }
    Stop-Process -Id $financeParent.ProcessId -ErrorAction SilentlyContinue
}
$financeRemaining = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'finance_ai[.]cli.*serve' })
if ($financeRemaining.Count -ne 0) { throw 'Another paper service is present. A duplicate was not launched.' }
$financeRun = [guid]::NewGuid().ToString('N').Substring(0,8)
Copy-Item -LiteralPath $financeRecordPath -Destination (Join-Path $financeLogs ('goal-paper-session-previous-'+$financeRun+'.json'))
$financeStdout = Join-Path $financeLogs ('goal-paper-'+$financeRun+'.log')
$financeStderr = Join-Path $financeLogs ('goal-paper-'+$financeRun+'.err.log')
$financeProcess = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','finance_ai.cli','serve') -WorkingDirectory $financeProject -WindowStyle Hidden -RedirectStandardOutput $financeStdout -RedirectStandardError $financeStderr -PassThru
$financeRecord = [ordered]@{
    process_id=$financeProcess.Id
    started_at_utc=[DateTime]::UtcNow.ToString('o')
    project=$financeProject
    stdout=$financeStdout
    stderr=$financeStderr
    python=$PythonExecutable
    mode='paper-events-and-prospective-trial'
    backup=$financeBackup
}
$financeRecord | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $financeRecordPath -Encoding utf8
$financeRecord | ConvertTo-Json -Depth 5
