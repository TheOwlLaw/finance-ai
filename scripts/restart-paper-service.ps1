param(
    [string]$PythonExecutable = (Join-Path $env:USERPROFILE '.codex\runtimes\finance-ai-dashboard\Scripts\python.exe')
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
if ($financeParent) {
    if ($financeParent.CommandLine -notmatch 'finance_ai[.]cli.*serve') { throw 'The saved PID no longer identifies the paper service.' }
    $financeStartDifference = [math]::Abs((([datetime]$financeParent.CreationDate).ToUniversalTime() - ([datetime]$financeOld.started_at_utc).ToUniversalTime()).TotalSeconds)
    if ($financeStartDifference -gt 3) { throw 'The saved PID was reused; restart refused.' }
    $financeChildren = @(Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $financeParent.ProcessId -and $_.CommandLine -match 'finance_ai[.]cli.*serve' })
    foreach ($financeChild in $financeChildren) { Stop-Process -Id $financeChild.ProcessId -ErrorAction SilentlyContinue }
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
