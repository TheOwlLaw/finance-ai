param([Parameter(Mandatory)][string]$PythonExecutable)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$guard = [Threading.Mutex]::new($false, 'Local\FinanceAiPublicNewsTiming')
$locked = $false
try {
    $locked = $guard.WaitOne(0)
    if (!$locked) { throw 'News startup already in progress' }
    $existing = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+finance_ai\.news_only\s+research_runs/news-only\s+--watch' }
    if ($existing) { Write-Output 'News collector already running'; return }
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = (Resolve-Path -LiteralPath $PythonExecutable).Path
    $start.WorkingDirectory = $root
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
    $start.Environment.Clear()
    foreach ($key in 'SystemRoot','WINDIR','TEMP','TMP','PATH') {
        $start.Environment[$key] = [Environment]::GetEnvironmentVariable($key)
    }
    $start.Environment['PYTHONPATH'] = Join-Path $root 'src'
    $start.Environment['PYTHONNOUSERSITE'] = '1'
    foreach ($value in '-m','finance_ai.news_only','research_runs/news-only','--watch') {
        $start.ArgumentList.Add($value)
    }
    $child = [Diagnostics.Process]::Start($start)
    if ($child.WaitForExit(2000)) { throw 'News collector exited during startup' }
    Write-Output "News collector started with process ID $($child.Id)"
} finally {
    if ($locked) { $guard.ReleaseMutex() }
    $guard.Dispose()
}
