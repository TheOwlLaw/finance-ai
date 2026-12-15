param(
    [string]$PythonExecutable = (Join-Path $env:USERPROFILE '.codex\runtimes\finance-ai-dashboard\Scripts\python.exe'),
    [ValidateRange(1024,65535)][int]$Port = 8501,
    [string]$ProjectRoot
)
$ErrorActionPreference = 'Stop'
$financeProject = if ($ProjectRoot) { (Resolve-Path -LiteralPath $ProjectRoot).Path } else { (Resolve-Path (Join-Path $PSScriptRoot '..')).Path }
if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    throw 'Dashboard Python was not found. Pass -PythonExecutable for a local environment with Streamlit 1.57 or newer.'
}
$financeLogs = Join-Path $financeProject 'logs'
New-Item -ItemType Directory -Path $financeLogs -Force | Out-Null
$financeRecordPath = Join-Path $financeLogs 'dashboard-session.json'
$financeListeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
if ($financeListeners.Count -gt 0) {
    if (Test-Path -LiteralPath $financeRecordPath) {
        $financePrevious = Get-Content -LiteralPath $financeRecordPath -Raw | ConvertFrom-Json
        $financeOwners = @($financeListeners | ForEach-Object { Get-CimInstance Win32_Process -Filter ('ProcessId = ' + [int]$_.OwningProcess) })
        $financeMatches = @($financeOwners | Where-Object {
            ($_.ProcessId -eq $financePrevious.process_id -or $_.ParentProcessId -eq $financePrevious.process_id) -and
            $_.CommandLine -match 'streamlit.*run.*dashboard[.]py'
        })
        if ($financePrevious.project -eq $financeProject -and $financePrevious.port -eq $Port -and $financeMatches.Count -gt 0) {
            $financePrevious | ConvertTo-Json
            return
        }
    }
    throw "Port $Port is already in use. Choose a different -Port; no process was stopped."
}
$financeRun = [guid]::NewGuid().ToString('N').Substring(0,8)
$financeStdout = Join-Path $financeLogs ('dashboard-' + $financeRun + '.log')
$financeStderr = Join-Path $financeLogs ('dashboard-' + $financeRun + '.err.log')
$financeProcess = Start-Process -FilePath $PythonExecutable -ArgumentList @(
    '-m','streamlit','run','dashboard.py','--server.address','127.0.0.1','--server.port',"$Port",
    '--server.headless','true','--browser.gatherUsageStats','false'
) -WorkingDirectory $financeProject -WindowStyle Hidden -RedirectStandardOutput $financeStdout -RedirectStandardError $financeStderr -PassThru
$financeRecord = [ordered]@{
    process_id = $financeProcess.Id
    started_at_utc = [DateTime]::UtcNow.ToString('o')
    project = $financeProject
    port = $Port
    url = "http://127.0.0.1:$Port"
    python = $PythonExecutable
    stdout = $financeStdout
    stderr = $financeStderr
}
$financeRecord | ConvertTo-Json | Set-Content -LiteralPath $financeRecordPath -Encoding utf8
$financeRecord | ConvertTo-Json
