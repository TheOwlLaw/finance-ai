$ErrorActionPreference = 'Stop'
$check = Join-Path $PSScriptRoot '../scripts/get-paper-progress.ps1'
$file = [IO.Path]::GetTempFileName()
try {
    $record = @{stdout=$file;stderr=$file;started_at_utc=[datetime]::UtcNow}
    if ((& $check $record).freshness -ne 'starting') { throw 'startup' }
    Set-Content $file '{"paper":{"status":"frozen"},"prospective_trial":{"status":"global_execution_blocked"}}'
    $stamp = (Get-Item $file).LastWriteTimeUtc
    $recent = & $check $record $stamp.AddSeconds(299)
    if ($recent.freshness -ne 'recent' -or $recent.paper -ne 'frozen') { throw 'recent freeze' }
    if ((& $check $record $stamp.AddSeconds(300)).freshness -ne 'stale') { throw 'stale' }
    if ((& $check $record $stamp.AddSeconds(-1)).freshness -ne 'unknown') { throw 'clock' }
    Set-Content $file '{'
    if ((& $check $record).freshness -ne 'unknown') { throw 'partial' }
    Write-Output '5 checks passed'
} finally { Remove-Item -LiteralPath $file }
